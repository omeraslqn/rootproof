"""Run arm x case x repeat, one folder per run, and continue a stopped batch.

An arm is a module `arms.<name>` with
    PROMPTS: dict[str, str]          every fixed text the model gets ({} if none)
    run(case, tools, llm) -> None    ends by calling tools.propose_verdict
`llm` is an `ArmLLM`, or None for an arm without model calls. An arm that
returns without an accepted proposal ends as NOT_PROVEN.
"""

from __future__ import annotations

import fcntl
import hashlib
import importlib
import json
import os
import subprocess
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fi_instrumentation.fi_types import FiSpanKindValues

from core.api_reference import API_REFERENCE
from core.logic import Budget, BudgetExceeded
from core.record import RunRecord, to_json
from core.types import Case, Verdict
from llm import LLMError
from llm.secrets import redact
from llm.tracing import TraceTarget, confirm_trace, start_tracing
from toolbox import ArmToolbox, RunAborted, SafeRecord, SeededLab, prepare, tool_definitions
from toolbox.leakscan import ROOT, notes, scan

from .llm import MAX_ATTEMPTS as MAX_ATTEMPTS_PER_CALL
from .llm import ArmLLM, CallCapReached
from .policy import POLICIES, Policy
from .quota import DailyLimit, QuotaLedger, _alive
from .reply import support_reply

SRC = ROOT / "src"
# Everything that decides what an arm sees and how it is judged.
ENGINE = ("core", "gate", "llm", "runner", "toolbox", "vikunja_env", "worlds")
# The run ended without a result, and not because of the arm.
INFRASTRUCTURE = ("quota", "llm_error", "environment_fault", "gate_measurement", "crashed",
                  "interrupted")
MAX_ATTEMPTS = 2  # a failed run may be repeated once; both records are kept
PROJECT = "eksik-sart"


class Refused(Exception):
    """Nothing was started; the message says why."""


@dataclass(frozen=True)
class Arm:
    name: str
    run: Callable[[Case, Any, Any], None]
    prompts: Mapping[str, str]
    source_sha256: str


@dataclass(frozen=True)
class Slot:
    arm: str
    case_id: str
    repeat: int

    def __str__(self) -> str:
        return f"{self.arm}_{self.case_id}_r{self.repeat}"


def _sha(data: Any) -> str:
    text = data if isinstance(data, str) else json.dumps(to_json(data), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _tree_sha(paths: Iterable[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def load_arm(name: str) -> Arm:
    if name not in POLICIES:
        raise Refused(f"unknown arm {name!r}; known: {', '.join(POLICIES)}")
    module = importlib.import_module("runner.dummy_arm" if name == "dummy" else f"arms.{name}")
    own = Path(module.__file__)
    files = [own] if name == "dummy" else own.parent.glob("*.py")  # arms may share helpers
    return Arm(name, module.run, dict(module.PROMPTS), _tree_sha(files))


def engine_sha256() -> str:
    return _tree_sha(p for part in ENGINE for p in (SRC / part).rglob("*")
                     if p.suffix in (".py", ".c"))


def _commit() -> dict[str, Any]:
    def git(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
        return done.stdout.strip()

    return {"commit": git("rev-parse", "HEAD"),
            "uncommitted_source": bool(git("status", "--porcelain", "--", "src"))}


# --- what already exists ----------------------------------------------------------

def read_events(path: Path) -> list[dict[str, Any]]:
    """Like core.read_record, but accepts a half-written last line."""
    events = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        try:
            events.append(json.loads(line))
        except ValueError:
            break
    return events


def attempts(out: Path) -> dict[Slot, list[dict[str, Any]]]:
    """Every run folder of a batch, oldest first, with its status."""
    found: dict[Slot, list[dict[str, Any]]] = {}
    for folder in sorted(p for p in out.glob("*_r*_*") if p.is_dir()):
        events = read_events(folder / "events.jsonl")
        parts = folder.name.rsplit("_", 3)
        slot = Slot(parts[0], parts[1], int(parts[2][1:]))
        start = events[0]["data"] if events else {}
        ended = events[-1]["data"] if events and events[-1]["type"] == "end" else None
        if ended:
            status = ended["status"]
        else:
            status = "running" if start and _alive(start["pid"]) else "crashed"
        found.setdefault(slot, []).append(
            {"folder": folder, "status": status, "start": start, "end": ended})
    for runs in found.values():
        runs.sort(key=lambda r: r["folder"].name.rsplit("_", 1)[-1])
    return found


def why_skip(runs: list[dict[str, Any]], retry_failed: bool) -> str | None:
    """None: run it now. A failed run is repeated only on request, except when
    the quota stopped it, and never more than once."""
    states = [r["status"] for r in runs]
    if "completed" in states:
        return "completed"
    if "running" in states:
        return "running"
    if not states:
        return None
    if len(states) >= MAX_ATTEMPTS:
        return f"failed {len(states)} times: {', '.join(states)}"
    if states[-1] != "quota" and not retry_failed:
        return f"{states[-1]}; repeat it with --retry-failed"
    return None


def own_action_failed(gate_events: Iterable[Mapping[str, Any]]) -> bool:
    """Whether the gate's last evaluation could not measure only because an API
    action of the proposal itself broke at the same step on both copies. That is
    the arm's failure; anything else that breaks is the environment's."""
    steps: dict[tuple, list[int | None]] = {}
    for event in gate_events:
        note = event["data"]
        if event["type"] == "gate_start":
            steps = {}
        elif event["type"] == "gate_copy" and note["measurement_failed"] \
                and not note["trial"].startswith("arm_check"):  # those decide nothing
            key = (note["trial"], note["repeat"], json.dumps(note["actions"]), note.get("clock"))
            steps.setdefault(key, []).append(_broken_step(note))
    lost = [found for found in steps.values() if len(found) > 1]
    return bool(lost) and all(None not in found and len(set(found)) == 1 for found in lost)


def _broken_step(note: Mapping[str, Any]) -> int | None:
    """The first API action that got a broken answer, or none at all."""
    if "responses" not in note:
        return None  # it broke before the first action
    actions, replies = note["actions"], note["responses"]
    for step, (action, reply) in enumerate(zip(actions, replies)):
        if action["kind"] == "API" and reply and (reply["status"] >= 500 or (
                reply["status"] < 300 and reply["body"] and isinstance(reply["body"], str))):
            return step
    step = len(replies)
    return step if step < len(actions) and actions[step]["kind"] == "API" else None


# --- one run ---------------------------------------------------------------------------

@dataclass
class Settings:
    """What a batch needs besides arms and worlds. `make_client(run, cap,
    log_path)` returns a CountingClient; `make_gate(lab, record)` a gate."""

    out: Path
    make_gate: Callable[[SeededLab, Any], Any]
    make_client: Callable[[str, int, Path], Any] | None = None
    ledger: QuotaLedger | None = None
    target: TraceTarget | None = None
    model: Mapping[str, Any] | None = None  # name, provider, effort; recorded and frozen
    say: Callable[[str], None] = print


def _frozen(arm: Arm, policy: Policy, settings: Settings) -> dict[str, Any]:
    return {
        "prompt_sha256": _sha({"prompts": arm.prompts, "tools": tool_definitions(),
                               "api_reference": API_REFERENCE}),
        "arm_sha256": arm.source_sha256,
        "engine_sha256": engine_sha256(),
        "policy": asdict(policy),
        "model": dict(settings.model) if policy.llm_calls and settings.model else None,
    }


def _check_frozen(slot: Slot, frozen: dict[str, Any], known: dict) -> None:
    for other, runs in known.items():
        for run in runs:
            before = run["start"].get("frozen", {})
            names = frozen if other.arm == slot.arm else ("engine_sha256",)
            if changed := [n for n in names if before and before.get(n) != frozen[n]]:
                raise Refused(f"{', '.join(changed)} changed since {run['folder'].name}; "
                              "a batch must stay frozen, so start a new one")


@contextmanager
def _batch_lock(out: Path) -> Iterator[None]:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def run_one(slot: Slot, arm: Arm, lab: SeededLab, case: Case, settings: Settings,
            retry_failed: bool = False) -> dict[str, Any] | None:
    """Run one slot and return its end record, or None if another process took it."""
    policy = POLICIES[arm.name]
    leaks = scan(case, case=case, docs=notes()) + scan(
        dict(arm.prompts), case_text=False, docs=notes())
    if leaks:
        raise Refused(f"leak scan of case and prompts: {sorted(set(leaks))[:5]}")
    if policy.llm_calls and settings.make_client is None:
        raise Refused("this arm needs a model client")
    frozen = _frozen(arm, policy, settings)
    with _batch_lock(settings.out):
        known = attempts(settings.out)
        if why_skip(known.get(slot, []), retry_failed):
            return None
        _check_frozen(slot, frozen, known)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        folder = settings.out / f"{slot}_{stamp}"
        run = f"{settings.out.name}/{folder.name}"
        if policy.llm_calls and settings.ledger:
            settings.ledger.reserve(run, policy.llm_calls * MAX_ATTEMPTS_PER_CALL)
        folder.mkdir()
        events_file = RunRecord(folder / "events.jsonl")
        events = SafeRecord(events_file)
        target = settings.target if policy.llm_calls else None
        events.append("start", {
            "arm": arm.name, "case_id": slot.case_id, "repeat": slot.repeat, "run": run,
            "attempt": len(known.get(slot, [])) + 1,
            "repeats": [{"run": r["folder"].name, "status": r["status"],
                         "reason": (r["end"] or {}).get("reason", "no end record")}
                        for r in known.get(slot, [])], "pid": os.getpid(), **_commit(),
            "frozen": frozen, "clock": case.now, "seed_sha256": lab.fingerprint,
            "case_sha256": _sha(case), "trace_target": target.name if target else "none"})
    try:
        return _execute(slot, arm, policy, lab, case, settings, folder, run, events, target)
    finally:
        events_file.close()
        if policy.llm_calls and settings.ledger:
            settings.ledger.release(run)


def _execute(slot: Slot, arm: Arm, policy: Policy, lab: SeededLab, case: Case,
             settings: Settings, folder: Path, run: str, events: SafeRecord,
             target: TraceTarget | None) -> dict[str, Any]:
    started = time.monotonic()
    status, reason, trace_id = "completed", "arm finished", None
    gate = llm = tools = None
    interrupt: BaseException | None = None
    with RunRecord(folder / "raw.jsonl") as raw, RunRecord(folder / "gate.jsonl") as gate_file:
        try:
            if policy.gated:
                gate = settings.make_gate(lab, SafeRecord(gate_file))
            tools = ArmToolbox(
                lab=lab, case=case, gate=gate, budget=Budget(policy.experiments, policy.proposals),
                events=events, raw=raw, investigates=policy.experiments > 0)
            events.append("gate_used", {"gate": type(gate).__name__ if gate else None})
            if policy.llm_calls:
                client = settings.make_client(run, policy.llm_calls, folder / "llm.jsonl")
                provider, tracer = start_tracing(PROJECT, target, folder / "spans.jsonl")
                try:
                    llm = ArmLLM(client, tracer, tools, events)
                    with tracer.start_as_current_span(f"run-{arm.name}",
                                                      fi_span_kind=FiSpanKindValues.AGENT) as span:
                        trace_id = f"{span.get_span_context().trace_id:032x}"
                        events.append("trace", {
                            "target": target.name if target else "none", "trace_id": trace_id})
                        arm.run(case, tools, llm)
                finally:
                    provider.force_flush()
                    provider.shutdown()
            else:
                arm.run(case, tools, None)
        except RunAborted as error:
            status, reason = error.reason, error.detail
        except CallCapReached as error:
            reason = str(error)
        except BudgetExceeded as error:
            reason = f"budget: {error}"
        except LLMError as error:
            status, reason = "llm_error", str(error)
        except KeyboardInterrupt as error:
            status, reason, interrupt = "interrupted", "stopped by the user", error
        except Exception as error:
            status, reason = "arm_error", f"{type(error).__name__}: {error}"
    accepted = tools.accepted if tools else None
    if accepted and accepted.verdict.definite:
        # It went out. What happened afterwards does not undo it.
        status = "completed"
    elif status == "completed":
        # An arm may have hidden why it got nowhere; the objects remember it.
        if stopped := tools.aborted or (llm and llm.stopped):
            status, reason = stopped.reason, stopped.detail
        elif tools.unjudged:
            status, reason = "gate_measurement", "the last claim was never judged"
        elif llm and llm.failed:
            status, reason = llm.failed
    own_failure = status == "gate_measurement" and own_action_failed(
        read_events(folder / "gate.jsonl"))
    if own_failure:  # a result like any other, so it is not repeated
        status, reason = "completed", "an action of the proposal itself fails every time"
    usage = llm.usage() if llm else {"cap": policy.llm_calls, "calls": 0}
    cap_reached = bool(llm) and (llm.cap_refused or (
        policy.llm_calls > 1 and usage["calls"] >= policy.llm_calls and not accepted))
    end = {
        "status": status, "reason": reason,
        "verdict": (accepted.verdict if accepted else Verdict.NOT_PROVEN).value
        if status == "completed" else None,
        "own_action_failed": own_failure,
        "quota_stopped": bool(llm and llm.stopped),
        "counts": tools.counts if tools else {}, "llm": {**usage, "cap_reached": cap_reached},
        "gate_copies": getattr(gate, "copies", None),
        "trace": {"target": target.name if target else "none", "trace_id": trace_id,
                  "spans": llm.span_names if llm else []},
        "seed_sha256_after": lab.current_fingerprint(),
        "leaks": _output_leaks(folder, case),
        "seconds": round(time.monotonic() - started, 2),
    }
    reply = None
    if status == "completed":  # otherwise nothing reached the customer
        result = tools.accepted_result if accepted else None
        reply = support_reply(case, accepted, result)
        events.append("reply", {
            "text": reply, "written_by": "code",
            "explanation": accepted.chosen if accepted and accepted.verdict.definite else None})
    events.append("end", end)
    end = redact(to_json(end))
    plain = to_json(accepted) or {}
    plain.pop("draft_reply", None)
    checks = tools.accepted_result.checks if accepted and tools.accepted_result else ()
    _write_new(folder / "replay.json", {
        "case_id": case.case_id, "installed_version": case.installed_version, "clock": case.now,
        "status": status, "verdict": end["verdict"], "proposal": plain or None,
        "expected": to_json(checks)})
    _write_new(folder / "result.json", {"run": run, **end, "reply": reply})
    if target and llm and llm.span_names:
        check_trace(folder, target)
    settings.say(f"{slot}: {status} {end['verdict'] or '-'} in {end['seconds']}s "
                 f"({usage['calls']} model calls) {folder}")
    if interrupt:
        raise interrupt
    return end


def _write_new(path: Path, value: Any) -> None:
    with open(path, "x", encoding="utf-8") as file:
        json.dump(redact(value), file, indent=1, ensure_ascii=False)


def _output_leaks(folder: Path, case: Case) -> list[str]:
    """Scan what the tools really returned. The arm's own words may show up in
    it, so a finding is reported for review and does not stop anything."""
    docs, found = notes(), set()
    for event in read_events(folder / "events.jsonl"):
        if event["type"] in ("read", "experiment"):
            shown = event["data"].get("response", event["data"].get("result"))
            if event["type"] == "experiment":  # an error may list the allowed verdicts
                shown = {**shown, "error": None}
                error = event["data"]["result"]["error"] or ""
                found |= set(scan(error, case=case, case_text=False, docs=docs))
            found |= set(scan(shown, case=case, docs=docs))
        elif event["type"] == "gate_feedback":
            found |= set(scan(event["data"]["feedback"], case_text=False, docs=docs))
    return sorted(found)


def check_trace(folder: Path, target: TraceTarget, timeout_s: float = 60) -> bool:
    """Read the run's trace back from Future AGI and append what was found."""
    trace = read_events(folder / "events.jsonl")[-1]["data"]["trace"]
    try:
        found = confirm_trace(trace["trace_id"], trace["spans"], target, timeout_s=timeout_s)
    except Exception as error:  # a missing trace must not turn a finished run into a failure
        found = {"confirmed": False, "target": target.name, "trace_id": trace["trace_id"],
                 "last_error": type(error).__name__}
    found.pop("server_response", None)
    found["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(folder / "trace_checks.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(redact(found)) + "\n")
    return found["confirmed"]


# --- the batch -----------------------------------------------------------------------------

def slots(arms: Iterable[str], cases: Iterable[str], repeats: int) -> list[Slot]:
    """Repeats outermost, so a batch cut short still covers every case and arm."""
    arms, cases = list(arms), list(cases)
    return [Slot(a, c, r) for r in range(1, repeats + 1) for c in cases for a in arms]


def run_batch(arms: Mapping[str, Arm], worlds: Mapping[str, Any], repeats: int,
              settings: Settings, retry_failed: bool = False) -> bool:
    """Run what is missing. Returns False if the quota left something undone;
    arms without model calls still run then."""
    labs: dict[str, tuple[SeededLab, Case]] = {}
    quota_left = True
    try:
        for slot in slots(arms, worlds, repeats):
            skip = why_skip(attempts(settings.out).get(slot, []), retry_failed)
            if skip:
                settings.say(f"{slot}: skipped, {skip}")
                continue
            if POLICIES[slot.arm].llm_calls and not quota_left:
                settings.say(f"{slot}: not started, quota")
                continue
            if slot.case_id not in labs:
                labs[slot.case_id] = prepare(worlds[slot.case_id], settings.say)
            try:
                end = run_one(slot, arms[slot.arm], *labs[slot.case_id], settings, retry_failed)
            except DailyLimit as error:
                settings.say(f"{slot}: not started, quota: {error}")
                quota_left = False
                continue
            if end and (end["status"] == "quota" or end["quota_stopped"]):
                quota_left = False
    finally:
        for lab, _ in labs.values():
            lab.close()
    return quota_left


def worst_case(arms: Iterable[str], cases: Iterable[str], repeats: int, out: Path,
               retry_failed: bool = False) -> dict[str, dict[str, int]]:
    """Planned runs and the most model calls they can make, per arm, without
    retries after server errors."""
    known, plan = attempts(out) if out.exists() else {}, {}
    for slot in slots(arms, cases, repeats):
        row = plan.setdefault(slot.arm, {"runs": 0, "requests": 0})
        if not why_skip(known.get(slot, []), retry_failed):
            row["runs"] += 1
            row["requests"] += POLICIES[slot.arm].llm_calls
    return plan
