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
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fi_instrumentation.fi_types import FiSpanKindValues

from core.api_reference import API_REFERENCE
from core.logic import Budget, BudgetExceeded
from core.record import RunRecord, to_json
from core.types import Case, Verdict
from llm.secrets import redact
from llm.tracing import TraceTarget, confirm_trace, start_tracing
from toolbox import ArmToolbox, RunAborted, SafeRecord, SeededLab, prepare, tool_definitions
from toolbox.leakscan import ROOT, notes, scan

from .llm import ArmLLM, CallCapReached
from .policy import PLAYBOOK, POLICIES, ROUTED, Policy
from .quota import DailyLimit, QuotaLedger, is_alive, this_process
from .reply import support_reply

SRC = ROOT / "src"
# Everything that decides what an arm sees and how it is judged.
ENGINE = ("core", "gate", "llm", "runner", "toolbox", "vikunja_env", "worlds")
# The run ended without a result, for a reason no arm can cause. Only these may be
# repeated. Whatever the arm or its model did wrong ends as completed, NOT_PROVEN.
INFRASTRUCTURE = ("quota", "llm_error", "llm_refused", "environment_fault", "gate_measurement",
                  "crashed", "interrupted")
# Stops of the whole batch. They are made up for without asking and use up no repeat.
BATCH_STOPS = ("quota", "llm_refused")
MAX_ATTEMPTS = 2  # a failed run may be repeated once; both records are kept
RESERVE_MARGIN = 5  # requests held for repeated attempts, beside the arm's calls
MAX_DEAD_RUNS = 2  # so many model runs in a row without an answer stop the batch
PROJECT = "rootproof"


class _ArmFailed(Exception):
    """The arm's code raised something."""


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
            status = "running" if start and is_alive(start) else "crashed"
        found.setdefault(slot, []).append(
            {"folder": folder, "status": status, "start": start, "end": ended})
    for runs in found.values():
        runs.sort(key=lambda r: r["folder"].name.rsplit("_", 1)[-1])
    return found


def why_skip(runs: list[dict[str, Any]], retry_failed: bool) -> str | None:
    """None: run it now. Only a run that the infrastructure ended is repeated, on
    request and once; after a stop of the whole batch without asking."""
    states = [r["status"] for r in runs]
    if "completed" in states:
        return "completed"
    if "running" in states:
        return "running"
    if final := [s for s in states if s not in INFRASTRUCTURE]:
        return f"{final[0]}, which is final"
    if not states:
        return None
    failed = [s for s in states if s not in BATCH_STOPS]
    if len(failed) >= MAX_ATTEMPTS:
        return f"failed {len(failed)} times: {', '.join(states)}"
    if states[-1] not in BATCH_STOPS and not retry_failed:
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
    all_arms: Mapping[str, Arm] = field(default_factory=dict)  # frozen with the first run
    router: bool = False  # the playbook goes first, for the arms in ROUTED
    labels: Mapping[Slot, str] = field(default_factory=dict)  # see `blind_labels`
    probe_calls: int | None = None  # a probe of the machinery: K4 with this cap, never scored


def _frozen(arm: Arm, policy: Policy, settings: Settings) -> dict[str, Any]:
    return {
        "prompt_sha256": _sha({"prompts": arm.prompts, "tools": tool_definitions(),
                               "api_reference": API_REFERENCE}),
        "arm_sha256": arm.source_sha256,
        "engine_sha256": engine_sha256(),
        "policy": asdict(policy),
        "model": dict(settings.model) if policy.llm_calls and settings.model else None,
    }


def _freeze_batch(arm: Arm, settings: Settings) -> None:
    """The first run fixes the code and prompts of all arms, also of those whose
    turn comes later. Call it under the batch lock."""
    path, probe = settings.out / "frozen.json", settings.probe_calls is not None
    now = {name: _frozen(a, POLICIES[name], settings)
           for name, a in {**settings.all_arms, arm.name: arm}.items()}
    before = json.loads(path.read_text(encoding="utf-8")) if path.exists() else \
        {"probe": probe, "router": settings.router, "arms": {}}
    if before["probe"] != probe:
        raise Refused(MIXED)
    if before.get("router", False) != settings.router:
        raise Refused("this batch began with the router "
                      f"{'on' if before.get('router') else 'off'}; choose another --out")
    for name in now.keys() & before["arms"].keys():
        if changed := [k for k, v in to_json(now[name]).items() if before["arms"][name][k] != v]:
            raise Refused(f"{name}: {', '.join(changed)} changed since this batch began; "
                          "a batch must stay frozen, so start a new one")
    if new := now.keys() - before["arms"].keys():
        arms = {**before["arms"], **{name: now[name] for name in new}}
        fresh = path.with_suffix(".new")
        fresh.write_text(json.dumps(to_json(
            {"probe": probe, "router": settings.router, "arms": arms}), indent=1) + "\n",
                         encoding="utf-8")
        fresh.replace(path)


MIXED = "probes and real runs must not share a folder; choose another --out"


def refuse_probe_in_batch(out: Path) -> None:
    path = out / "frozen.json"
    if (path.exists() and not json.loads(path.read_text(encoding="utf-8"))["probe"]) or any(
            not r["start"].get("probe") for runs in attempts(out).values() for r in runs):
        raise Refused(MIXED)


def _check_frozen(slot: Slot, frozen: dict[str, Any], known: dict) -> None:
    for other, runs in known.items():
        for run in runs:
            before = run["start"].get("frozen", {})
            names = frozen if other.arm == slot.arm else ("engine_sha256",)
            if changed := [n for n in names if before and before.get(n) != frozen[n]]:
                raise Refused(f"{', '.join(changed)} changed since {run['folder'].name}; "
                              "a batch must stay frozen, so start a new one")


# --- what a person may see before the batch is closed ------------------------------------
#
# With the router on, the console says how far the batch is and what broke, but nothing
# from which a result could be told: no verdict, no judgement of the gate, no hand-over,
# and so also not the time, calls or trace of a single run. All of it is in the raw
# records. Requests and traces are given for the whole batch only.

STATES = {"completed": "finished", "running": "running in another process",
          "quota": "quota stop", "llm_refused": "stop, the model service refuses requests",
          "llm_error": "model service error"}


def is_routed(out: Path) -> bool:
    """Whether the runner froze this batch with the router on."""
    path = out / "frozen.json"
    return path.exists() and bool(json.loads(path.read_text(encoding="utf-8")).get("router"))


def blind_labels(arms: Iterable[str], cases: Iterable[str], repeats: int) -> dict[Slot, str]:
    """Slot numbers in the order of the batch, the playbook's own runs included."""
    order = slots(dict.fromkeys((PLAYBOOK, *arms)), cases, repeats)
    return {slot: f"slot {n} of {len(order)}" for n, slot in enumerate(order, 1)}


def blind_state(status: str) -> str:
    """Which part broke would tell whether something was proposed, so it is not said."""
    return STATES.get(status, "infrastructure error" if status in INFRASTRUCTURE
                      else "internal error, final")


def blind_skip(runs: list[dict[str, Any]], retry_failed: bool) -> str:
    why = why_skip(runs, retry_failed)
    if any(r["status"] == "completed" for r in runs):
        return blind_state("completed")
    if not runs or why is None:
        return "run the same command again"
    more = "" if runs[-1]["status"] == "running" else \
        "; repeat it with --retry-failed" if "--retry-failed" in why else "; not repeated again"
    return blind_state(runs[-1]["status"]) + more


# Known limit: a copy of the batch folder made before the closing has no such file, so the
# marker stops mistakes, not someone who wants to go on in a copy.
CLOSED = "closed.json"


def closing(out: Path) -> dict[str, Any] | None:
    """When and why the batch was closed, or None if it is open. It is closed for good
    as soon as its results were counted; what was missing then stays missing."""
    path = out / CLOSED
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def refuse_closed(out: Path) -> None:
    if found := closing(out):
        raise Refused(f"{out} was closed at {found['closed_at']} ({found['reason']}): its results "
                      "were counted, so no run may be started, repeated or filled in here. "
                      "`runner traces` still works")


@contextmanager
def batch_lock(out: Path) -> Iterator[None]:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def playbook_decided(run: Mapping[str, Any]) -> bool:
    """Whether the gate accepted a definite verdict of this completed playbook run.
    Only the gate's record counts; the right answer is known to nobody here."""
    last = [e["data"] for e in read_events(run["folder"] / "events.jsonl")
            if e["type"] == "gate_feedback"][-1:]
    return bool(last) and last[0]["gated"] and last[0]["feedback"]["accepted"] \
        and Verdict(run["end"]["verdict"]).definite


def run_one(slot: Slot, arm: Arm, lab: SeededLab, case: Case, settings: Settings,
            retry_failed: bool = False, playbook: Mapping[str, Any] | None = None,
            ) -> dict[str, Any] | None:
    """Run one slot and return its end record, or None if another process took it.

    playbook: the completed playbook run of the same case and repeat, if the router
    is on. If it decided, its outcome is recorded here and the arm does not start.
    Otherwise the arm starts as always, with its own budget and fresh copies. That
    it was a hand-over stands in the record only; the arm is not told.
    """
    decided = playbook is not None and playbook_decided(playbook)
    policy = POLICIES[arm.name]
    if settings.probe_calls:
        policy = replace(policy, llm_calls=settings.probe_calls)
    leaks = scan(case, case=case, docs=notes()) + scan(
        dict(arm.prompts), case_text=False, docs=notes())
    if leaks:
        raise Refused(f"leak scan of case and prompts: {sorted(set(leaks))[:5]}")
    if policy.llm_calls and settings.make_client is None and not decided:
        raise Refused("this arm needs a model client")
    frozen = _frozen(arm, policy, settings)
    with batch_lock(settings.out):
        refuse_closed(settings.out)
        known = attempts(settings.out)
        if why_skip(known.get(slot, []), retry_failed):
            return None
        if any(r["start"] and r["start"].get("probe", False) != (settings.probe_calls is not None)
               for runs in known.values() for r in runs):
            raise Refused(MIXED)
        _check_frozen(slot, frozen, known)
        _freeze_batch(arm, settings)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        folder = settings.out / f"{slot}_{stamp}"
        run = f"{settings.out.name}/{folder.name}"
        if policy.llm_calls and settings.ledger and not decided:
            settings.ledger.reserve(run, policy.llm_calls + RESERVE_MARGIN)
        folder.mkdir()
        events_file = RunRecord(folder / "events.jsonl")
        events = SafeRecord(events_file)
        target = settings.target if policy.llm_calls and not decided else None
        events.append("start", {
            "probe": settings.probe_calls is not None,
            "arm": arm.name, "case_id": slot.case_id, "repeat": slot.repeat, "run": run,
            "attempt": len(known.get(slot, [])) + 1,
            "repeats": [{"run": r["folder"].name, "status": r["status"],
                         "reason": (r["end"] or {}).get("reason", "no end record")}
                        for r in known.get(slot, [])], **this_process(), **_commit(),
            "frozen": frozen, "clock": case.now, "seed_sha256": lab.fingerprint,
            "case_sha256": _sha(case), "trace_target": target.name if target else "none",
            "route": {"playbook_run": playbook["folder"].name, "playbook_decided": decided}
            if playbook else None})
    if decided:
        try:
            return _playbook_outcome(slot, policy, lab, settings, folder, run, events, playbook)
        finally:
            events_file.close()
    try:
        end = _execute(slot, arm, policy, lab, case, settings, folder, run, events, target)
    finally:
        events_file.close()
        if policy.llm_calls and settings.ledger:
            settings.ledger.release(run)
    if target and end["trace"]["spans"]:  # the run is over; this changes nothing in it
        found = check_trace(folder, target)
        if not settings.labels:
            settings.say(trace_line(folder, found))
    return end


def _playbook_outcome(slot: Slot, policy: Policy, lab: SeededLab, settings: Settings,
                      folder: Path, run: str, events: SafeRecord,
                      playbook: Mapping[str, Any]) -> dict[str, Any]:
    """The end record of a slot that the playbook decided. All costs are zero here;
    they stand in the playbook's own run, which the routed arms share."""
    before = playbook["end"]
    end = {
        "status": "completed", "reason": "the gate accepted the playbook's verdict",
        "verdict": before["verdict"], "decided_by": "playbook",
        "playbook_run": playbook["folder"].name, "own_action_failed": False, "arm_failure": None,
        "quota_stopped": False, "counts": dict.fromkeys(before["counts"], 0),
        "llm": {"cap": policy.llm_calls, "model_calls": 0, "http_requests": 0, "calls": 0,
                "cap_reached": False},
        "gate_copies": 0, "trace": {"target": "none", "trace_id": None, "spans": [],
                                    "sending_s": 0.0},
        "seed_sha256_after": lab.current_fingerprint(), "leaks": [], "seconds": 0.0}
    reply = json.loads((playbook["folder"] / "result.json").read_text(encoding="utf-8"))["reply"]
    events.append("end", end)
    _write_new(folder / "result.json", {"run": run, **end, "reply": reply})
    settings.say(f"{settings.labels[slot]}: {blind_state('completed')}" if settings.labels else
                 f"{slot}: decided by the playbook, {end['verdict']} {folder}")
    return end


def _execute(slot: Slot, arm: Arm, policy: Policy, lab: SeededLab, case: Case,
             settings: Settings, folder: Path, run: str, events: SafeRecord,
             target: TraceTarget | None) -> dict[str, Any]:
    started = time.monotonic()
    status, reason, trace_id = "completed", "arm finished", None
    gate = llm = tools = None
    interrupt: BaseException | None = None
    arm_failure, arm_done, sending = None, False, 0.0

    def run_arm() -> None:
        try:
            arm.run(case, tools, llm)
        except BudgetExceeded:
            raise
        except Exception as error:
            raise _ArmFailed(f"{type(error).__name__}: {error}") from error

    with RunRecord(folder / "raw.jsonl") as raw, RunRecord(folder / "gate.jsonl") as gate_file:
        try:
            if policy.gated:
                gate = settings.make_gate(lab, SafeRecord(gate_file))
            tools = ArmToolbox(
                lab=lab, case=case, gate=gate, budget=Budget(policy.experiments, policy.proposals),
                events=events, raw=raw, investigates=policy.experiments > 0,
                form_repairs=policy.form_repairs)
            events.append("gate_used", {"gate": type(gate).__name__ if gate else None})
            if policy.llm_calls:
                client = settings.make_client(run, policy.llm_calls, folder / "llm.jsonl")
                provider, tracer = start_tracing(PROJECT, target, folder / "spans.jsonl")
                try:
                    llm = ArmLLM(client, tracer, tools, events)
                    with tracer.start_as_current_span(folder.name,
                                                      fi_span_kind=FiSpanKindValues.AGENT) as span:
                        span.set_attributes({
                            "run.arm": arm.name, "run.case_id": slot.case_id,
                            "run.repeat": slot.repeat, "run.batch": settings.out.name,
                            "run.target": target.name if target else "none"})
                        trace_id = f"{span.get_span_context().trace_id:032x}"
                        events.append("trace", {
                            "target": target.name if target else "none", "trace_id": trace_id})
                        run_arm()
                        arm_done = True
                finally:
                    before = time.monotonic()
                    provider.force_flush()
                    provider.shutdown()
                    sending = time.monotonic() - before
            else:
                run_arm()
        except RunAborted as error:
            status, reason = error.reason, error.detail
        except CallCapReached as error:
            reason = str(error)
        except BudgetExceeded as error:
            reason = f"budget: {error}"
        except _ArmFailed as error:  # final, unless the model service was the cause
            reason = arm_failure = str(error)
        except KeyboardInterrupt as error:
            status, reason, interrupt = "interrupted", "stopped by an interrupt signal", error
        except Exception as error:  # our own code, before or after the arm
            reason = f"runner: {type(error).__name__}: {error}"
            status = "completed" if arm_done else "crashed"
    accepted = tools.accepted if tools else None
    if accepted and accepted.verdict.definite:
        # It went out. What happened afterwards does not undo it.
        status = "completed"
    elif status == "completed":
        # An arm may have hidden why it got nowhere; the objects remember it.
        if stopped := tools.aborted or (llm and llm.stopped):
            status, reason = stopped.reason, stopped.detail
        elif llm and llm.failed:
            status, reason = llm.failed
            arm_failure = reason if status == "completed" else None
        elif tools.unjudged and not arm_failure:
            status, reason = "gate_measurement", "the last claim was never judged"
    own_failure = status == "gate_measurement" and own_action_failed(
        read_events(folder / "gate.jsonl"))
    if own_failure:  # a result like any other, so it is not repeated
        status, reason = "completed", "an action of the proposal itself fails every time"
    usage = llm.usage() if llm else {
        "cap": policy.llm_calls, "model_calls": 0, "http_requests": 0, "calls": 0}
    cap_reached = bool(llm) and (llm.cap_refused or (
        policy.llm_calls > 1 and usage["calls"] >= policy.llm_calls and not accepted))
    end = {
        "status": status, "reason": reason,
        "verdict": (accepted.verdict if accepted else Verdict.NOT_PROVEN).value
        if status == "completed" else None,
        "decided_by": "arm",
        "own_action_failed": own_failure,
        "arm_failure": arm_failure if status == "completed" and not (
            accepted and accepted.verdict.definite) else None,
        "quota_stopped": bool(llm and llm.stopped),
        "counts": tools.counts if tools else {}, "llm": {**usage, "cap_reached": cap_reached},
        "gate_copies": getattr(gate, "copies", None),
        "trace": {"target": target.name if target else "none", "trace_id": trace_id,
                  # The root span, then every model and tool span, repeated names included.
                  "spans": [folder.name, *llm.span_names] if llm else [],
                  "sending_s": round(sending, 2)},
        "seed_sha256_after": lab.current_fingerprint(),
        "leaks": _output_leaks(folder, case),
        "seconds": round(time.monotonic() - started - sending, 2),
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
    shown = "PROBE" if settings.probe_calls else end["verdict"] or "-"
    settings.say(f"{settings.labels[slot]}: {blind_state(status)}" if settings.labels else
                 f"{slot}: {status} {shown} in {end['seconds']}s "
                 f"({usage['model_calls']} model calls, {usage['http_requests']} HTTP requests) {folder}")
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


def check_trace(folder: Path, target: TraceTarget, timeout_s: float = 60,
                poll_s: float = 3) -> dict[str, Any]:
    """Read the run's trace back from Future AGI and append what was found. It is
    confirmed only if the root span and every model and tool span are there, by count."""
    trace = read_events(folder / "events.jsonl")[-1]["data"]["trace"]
    wanted, started = Counter(trace["spans"]), time.monotonic()
    while True:
        left = timeout_s - (time.monotonic() - started)
        try:
            found = confirm_trace(trace["trace_id"], list(wanted), target,
                                  timeout_s=max(0, left), poll_s=poll_s)
        except Exception as error:  # a missing trace must not turn a finished run into a failure
            found = {"confirmed": False, "target": target.name, "trace_id": trace["trace_id"],
                     "last_error": type(error).__name__}
        on_server = _spans_by_name(found.pop("server_response", None))
        missing = wanted - on_server
        # `confirm_trace` compares names only; spans with the same name may still arrive.
        waiting = found["confirmed"] and missing and left > poll_s
        if not waiting:
            break
        time.sleep(poll_s)
    if found["confirmed"] and missing:
        found |= {"confirmed": False, "last_error": "spans are missing on the server"}
    if found["confirmed"] or on_server:
        found["missing_spans"] = dict(missing)
    found |= {"spans_expected": wanted.total(),
              "waited_s": round(time.monotonic() - started, 2),
              "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with open(folder / "trace_checks.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(redact(found)) + "\n")
    return found


def _spans_by_name(body: Any) -> Counter[str]:
    """How many different spans of each name an answer holds, however deeply nested."""
    seen: dict[Any, str] = {}

    def walk(node: Any) -> None:
        for value in node.values() if isinstance(node, dict) else node:
            if isinstance(value, (dict, list)):
                walk(value)
        span = node.get("observation_span") if isinstance(node, dict) else None
        if isinstance(span, dict) and isinstance(span.get("name"), str):
            seen[span.get("id") or id(span)] = span["name"]

    walk(body or [])
    return Counter(seen.values())


def trace_line(folder: Path, found: Mapping[str, Any]) -> str:
    if found["confirmed"]:
        return f"{folder.name}: trace confirmed on {found['target']} Future AGI"
    why = found.get("last_error") or f"HTTP {found.get('last_status')}"
    return (f"{folder.name}: trace NOT CONFIRMED on {found['target']} Future AGI ({why}); "
            "the run counts, check again with `runner traces`")


def trace_confirmed(folder: Path) -> bool:
    return any(c["confirmed"] for c in read_events(folder / "trace_checks.jsonl"))


# --- the batch -----------------------------------------------------------------------------

def slots(arms: Iterable[str], cases: Iterable[str], repeats: int) -> list[Slot]:
    """Repeats outermost, so a batch cut short still covers every case and arm."""
    arms, cases = list(arms), list(cases)
    return [Slot(a, c, r) for r in range(1, repeats + 1) for c in cases for a in arms]


def run_batch(arms: Mapping[str, Arm], worlds: Mapping[str, Any], repeats: int,
              settings: Settings, retry_failed: bool = False) -> bool:
    """Run what is missing. Returns False if the quota or a model service that
    does not answer left something undone; arms without model calls still run then.
    With the router on, `settings.say` is told nothing about results.

    With the router on, a routed arm needs the completed playbook run of the same
    case and repeat. If there is none yet it is run first, once for all routed arms.
    A playbook run that the infrastructure ended is no hand-over: the routed arm
    waits until the playbook run was repeated."""
    refuse_closed(settings.out)
    labels = blind_labels(arms, worlds, repeats) if settings.router and not settings.probe_calls \
        else {}
    settings = replace(settings, labels=labels)
    labs: dict[str, tuple[SeededLab, Case]] = {}
    quota_left, dead = True, 0

    def lab_of(slot: Slot) -> tuple[SeededLab, Case]:
        if slot.case_id not in labs:
            labs[slot.case_id] = prepare(worlds[slot.case_id], settings.say)
        return labs[slot.case_id]

    try:
        for slot in slots(arms, worlds, repeats):
            known = attempts(settings.out).get(slot, [])
            skip = why_skip(known, retry_failed)
            if skip:
                settings.say(f"{labels[slot]}: skipped, {blind_skip(known, retry_failed)}"
                             if labels else f"{slot}: skipped, {skip}")
                continue
            playbook = None
            if settings.router and slot.arm in ROUTED:
                first = replace(slot, arm=PLAYBOOK)
                if not why_skip(attempts(settings.out).get(first, []), retry_failed):
                    run_one(first, {**settings.all_arms, **arms}[PLAYBOOK], *lab_of(slot),
                            settings, retry_failed)
                playbook = next((r for r in attempts(settings.out).get(first, [])
                                 if r["status"] == "completed"), None)
                if playbook is None:
                    settings.say(
                        f"{labels.get(slot, slot)}: not started, {labels.get(first, first)} has "
                        "no result yet")
                    continue
            if POLICIES[slot.arm].llm_calls and not quota_left:
                # Also if the playbook decided: going on with only those slots would show them.
                settings.say(f"{labels.get(slot, slot)}: not started, quota or model service")
                continue
            try:
                end = run_one(slot, arms[slot.arm], *lab_of(slot), settings, retry_failed, playbook)
            except DailyLimit as error:
                settings.say(f"{labels[slot]}: not started, quota stop" if labels else
                             f"{slot}: not started, quota: {error}")
                quota_left = False
                continue
            if end and end["llm"]["calls"]:
                dead = dead + 1 if end["status"] == "llm_error" else 0
                if dead >= MAX_DEAD_RUNS:
                    settings.say(f"{dead} runs in a row got no answer from the model; stopping")
                    quota_left = False
            if end and end["status"] == "llm_refused":
                settings.say(f"the model service refuses every request: {end['reason']}; stopping")
            if end and (end["status"] in BATCH_STOPS or end["quota_stopped"]):
                quota_left = False
    finally:
        for lab, _ in labs.values():
            lab.close()
    return quota_left


def worst_case(arms: Iterable[str], cases: Iterable[str], repeats: int, out: Path,
               retry_failed: bool = False) -> dict[str, dict[str, int]]:
    """Planned runs and the most model calls they can make, per arm. Every call is
    at least one HTTP request; repeats after server errors come on top."""
    refuse_closed(out)
    known, plan = attempts(out) if out.exists() else {}, {}
    for slot in slots(arms, cases, repeats):
        row = plan.setdefault(slot.arm, {"runs": 0, "model_calls": 0})
        if not why_skip(known.get(slot, []), retry_failed):
            row["runs"] += 1
            row["model_calls"] += POLICIES[slot.arm].llm_calls
    return plan
