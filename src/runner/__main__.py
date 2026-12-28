"""Command line of the runner. From the repository root:

    PYTHONPATH=src .venv/bin/python -m runner plan   --out runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m runner run    --out runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m runner quota  --status
    PYTHONPATH=src .venv/bin/python -m runner quota  --console-count 14
    PYTHONPATH=src .venv/bin/python -m runner traces --out runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m runner probe  --out runs/probe_schema

    PYTHONPATH=src .venv/bin/python -m runner probe-k4 --out runs/probe_k4

`traces` looks again for traces that were not confirmed right after their run.
`probe` asks the model for one tool call, to see that it accepts the tool schemas. With
--tool-choice required it shows whether a forced call leaves the request body empty.
`probe-k4` runs K4 with very few calls, to see its last turns. Neither is a result,
and neither may use the folder of a batch.

The console names verdicts only if no arm uses a model and the worlds are the known ones;
a comparison stays blind until its batch is closed.
With the router on (the default of `run`), k1 goes first for every case and repeat, once
for all arms. k3b and k4 start only if the gate accepted no definite verdict of it, and
they are not told. --router off starts them directly, for a pilot on known worlds.

`run` continues a batch: finished runs are skipped. Runs ended by a crash, a copy or
gate that broke down, or a model service that never answered are repeated once, with
--retry-failed. Mistakes of an arm or its model are results and are never repeated.
Exit status: 0 done,
75 stopped by the quota or by a
model service that does not answer (run the same command later), 1 refused or incomplete.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dotenv import dotenv_values

from llm import LLMError, QuotaExceeded
from llm.client import DEFAULT_REASONING_EFFORT, GEMINI_MODEL
from llm.secrets import add_secrets
from llm.tracing import trace_target
from toolbox import tool_definitions
from toolbox.leakscan import ROOT
from toolbox.parsing import read_arguments
from vikunja_env.env import missing

from .batch import (
    RESERVE_MARGIN, Refused, Settings, Slot, attempts, blind_labels, blind_skip, check_trace,
    is_routed, load_arm, read_events,
    refuse_probe_in_batch, run_batch, slots, trace_confirmed, trace_line, why_skip, worst_case,
)
from .llm import CountingClient
from .policy import PLAYBOOK, POLICIES, ROUTED
from .quota import DAILY_STOP, DailyLimit, QuotaLedger, quota_day

CAFFEINATE = "/usr/bin/caffeinate"
# Not in git: a clone starts at 0. The count up to 26 December 2026 is in runs/stage3/quota/.
LEDGER = ROOT / "state" / "quota" / f"{GEMINI_MODEL}.jsonl"

PROBE = ("This is a test of the tool format. Call try_actions once: one API action, POST /labels "
         "with the body {\"title\": \"sample\"}, no hypotheses, no predictions, no reads.")


def all_worlds() -> dict:
    from worlds.index_date_adapter import WORLDS as index_date
    from worlds.limit_worlds import WORLDS as limit

    return {w.case_id: w for w in (*limit.values(), *index_date.values())}


def heldout_worlds() -> dict:
    """The batch of the main run."""
    from worlds.heldout import WORLDS

    return dict(WORLDS)


def _environment() -> dict:
    env = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    add_secrets(*(env.get(k) for k in ("GEMINI_API_KEY", "FI_API_KEY", "FI_SECRET_KEY")))
    return env


def _settings(out: Path, env: dict, uses_model: bool) -> Settings:
    from gate import CodeGate

    if why := missing():
        raise Refused(why)
    settings = Settings(out, lambda lab, record: CodeGate(lab, record, workers=3))
    settings.model = {"provider": "gemini", "name": GEMINI_MODEL,
                      "reasoning_effort": DEFAULT_REASONING_EFFORT}
    settings.all_arms = {name: load_arm(name) for name in POLICIES if name != "dummy"}
    if uses_model:
        if not env.get("GEMINI_API_KEY"):
            raise Refused("GEMINI_API_KEY is missing in .env")
        settings.ledger = QuotaLedger(LEDGER)
        settings.make_client = lambda run, cap, log_path: CountingClient(
            "gemini", api_key=env["GEMINI_API_KEY"], log_path=log_path,
            ledger=settings.ledger, run=run, cap=cap)
    return settings


@contextmanager
def awake() -> Iterator[None]:
    """Keep the Mac from sleeping when idle. A closed lid still puts it to sleep."""
    if not Path(CAFFEINATE).exists():
        yield
        return
    # -w: ends with this process even if that is killed.
    keeper = subprocess.Popen([CAFFEINATE, "-i", "-s", "-w", str(os.getpid())])
    try:
        yield
    finally:
        keeper.terminate()
        keeper.wait()


def _run(args, worlds) -> int:
    arms = {name: load_arm(name) for name in args.arms}
    uses_model = any(POLICIES[a].llm_calls for a in arms)
    env = _environment() if uses_model else {}  # no keys are read without need
    settings = _settings(args.out, env, uses_model)
    settings.router = args.router == "on"
    if settings.make_client:
        if env.get("FI_API_KEY") and env.get("FI_SECRET_KEY"):
            settings.target = trace_target(env)
        elif not args.no_trace_server:
            raise Refused("Future AGI keys are missing in .env; --no-trace-server keeps only "
                          "local span files, which do not count as Future AGI traces")
    with awake():
        quota_left = run_batch(arms, worlds, args.repeats, settings, args.retry_failed)
    known = attempts(args.out)
    undone = [s for s in slots(arms, worlds, args.repeats)
              if not any(r["status"] == "completed" for r in known.get(s, []))]
    if settings.router:
        labels = blind_labels(arms, worlds, args.repeats)
        print(f"{len(undone)} runs without a result" + "".join(
            f"\n  {labels[s]}: {blind_skip(known.get(s, []), False)}" for s in undone))
        print(f"{len(_unconfirmed(known))} traces not confirmed; look again with `runner traces`")
        print(f"HTTP requests to the model today: {QuotaLedger(LEDGER).used_today()}")
        cases = {*worlds, *(s.case_id for s in known)}
        if not cases & heldout_worlds().keys() and not any(
                POLICIES[name].llm_calls for name in (*args.arms, *(s.arm for s in known))):
            _show_verdicts(known)  # nothing here is compared, so nothing has to stay hidden
        return 75 if not quota_left else 1 if undone else 0
    print(f"{len(undone)} runs without a result" + "".join(
        f"\n  {s}: {why_skip(known.get(s, []), False) or 'run the same command again'}"
        for s in undone))
    return 75 if not quota_left else 1 if undone else 0


def _show_verdicts(known) -> None:
    for slot, runs in known.items():
        for run in runs:
            if run["status"] == "completed":
                print(f"  {slot}: {run['end']['verdict']}, reply and details in {run['folder']}/result.json")


def _probe_k4(args) -> int:
    """K4 on one world with so few calls that its last turns, with one tool, are reached.
    A PROBE of the machinery: the outcome is not shown and never scored."""
    print("PROBE, not a result")
    refuse_probe_in_batch(args.out)
    settings = _settings(args.out, _environment(), True)
    settings.probe_calls = args.calls
    with awake():
        quota_left = run_batch({"k4": load_arm("k4")}, {args.case: all_worlds()[args.case]},
                               1, settings)
    runs = attempts(args.out).get(Slot("k4", args.case, 1), [])
    if not runs:
        return 75
    answered = 0
    for entry in read_events(runs[-1]["folder"] / "llm.jsonl"):
        last = len(entry["request"]["tools"]) == 1  # only propose_verdict is offered
        print(f"HTTP request {entry['call']}: tool_choice={entry['request'].get('tool_choice')}, "
              f"{len(entry['request']['tools'])} tools, HTTP {entry['status']}")
        answered += last and entry["status"] == 200
    print(f"last turns answered: {answered}")
    return 75 if not quota_left else 0 if answered and runs[-1]["status"] == "completed" else 1


def _probe(args) -> int:
    """One HTTP attempt with all tool schemas, about no case at all."""
    key = _environment().get("GEMINI_API_KEY")
    if not key:
        raise Refused("GEMINI_API_KEY is missing in .env")
    refuse_probe_in_batch(args.out)
    args.out.mkdir(parents=True, exist_ok=True)
    client = CountingClient("gemini", api_key=key, log_path=args.out / "schema_probe.jsonl",
                            ledger=QuotaLedger(LEDGER), run=f"{args.out.name}/schema_probe", cap=1, retry=False)
    try:
        reply = client.chat([{"role": "user", "content": PROBE}], tool_definitions(),
                            tool_choice=args.tool_choice)
    except (LLMError, DailyLimit) as error:
        print(f"probe failed after {client.calls} HTTP requests: {error}", file=sys.stderr)
        return 75 if isinstance(error, (QuotaExceeded, DailyLimit)) else 1
    print(f"tool schemas accepted ({client.calls} HTTP requests)")
    if not reply.tool_calls:
        print("but the model called no tool")
        return 1
    for call in reply.tool_calls:
        try:
            read_arguments(call.name, call.arguments)
            print(f"{call.name}: arguments fit the schema")
        except (ValueError, TypeError) as error:  # a mistake of the model, not of the schema
            print(f"{call.name}: arguments do not fit: {error}")
    return 0


def _plan(args, worlds) -> int:
    plan = worst_case(args.arms, worlds, args.repeats, args.out, args.retry_failed)
    for arm, row in plan.items():
        print(f"{arm}: {row['runs']} runs to do, at most {row['model_calls']} model calls")
    if args.router == "on" and set(args.arms) & set(ROUTED):
        print(f"router on: {PLAYBOOK} goes first; {', '.join(ROUTED)} need fewer calls if it decides")
    total = sum(row["model_calls"] for row in plan.values())
    ledger = QuotaLedger(LEDGER)
    used, held = ledger.used_today(), ledger.reserved()
    print(f"total: at most {total} model calls, each one HTTP request and one more for every "
          "failed attempt; "
          "nothing was started")
    print(f"a run starts only if its calls and {RESERVE_MARGIN} more HTTP requests still fit today")
    print(f"today: {used} used, {held} held; the count must stay below {DAILY_STOP}, so the "
          f"whole plan {'fits' if used + held + total < DAILY_STOP else 'does NOT fit'} today without retries")
    return 0


def _quota(args) -> int:
    import time

    ledger = QuotaLedger(LEDGER)
    if args.console_count is not None:
        ledger.set_console_count(args.console_count, args.source)
    used, held = ledger.used_today(), ledger.reserved()
    print(f"quota day {quota_day(time.time())} (11:00 to 11:00 Turkish time)\n"
          f"used:      {used}\nreserved:  {held}\n"
          f"remaining: {max(0, DAILY_STOP - 1 - used - held)} "
          f"(the count stays below {DAILY_STOP} of 500)")
    if pause := ledger.paused_for():
        print(f"the batch pauses for {pause:.0f} s more after failures of the model service")
    return 0


def _unconfirmed(known) -> list[dict]:
    return [r for runs in known.values() for r in runs
            if ((r["end"] or {}).get("trace") or {}).get("spans")
            and not trace_confirmed(r["folder"])]


def _traces(args) -> int:
    """Look again for the traces that were not confirmed. Runs nothing. In a batch with
    the router on no run is named, because only a hand-over leaves a trace."""
    target, missing, blind = trace_target(_environment()), 0, is_routed(args.out)
    problems = set()
    for run in _unconfirmed(attempts(args.out)):
        sent_to = run["end"]["trace"]["target"]
        if sent_to != target.name:
            problems.add(f"sent to {sent_to}, not to {target.name}")
            if not blind:
                print(f"{run['folder'].name}: sent to {sent_to}, not to {target.name}")
            missing += 1
            continue
        found = check_trace(run["folder"], target, timeout_s=15)
        missing += not found["confirmed"]
        if not found["confirmed"]:
            problems.add(str(found.get("last_error") or f"HTTP {found.get('last_status')}"))
        if not blind:
            print(trace_line(run["folder"], found))
    print(f"{missing} runs without a confirmed trace"
          + (f" ({', '.join(sorted(problems))})" if blind and problems else ""))
    return 1 if missing else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="runner", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "plan", "traces", "probe"):
        sub = commands.add_parser(name)
        sub.add_argument("--out", type=Path, required=True)
        if name == "probe":
            sub.add_argument("--tool-choice", choices=["auto", "required"], default="auto")
        if name in ("run", "plan"):
            sub.add_argument("--arms", nargs="+", default=["k1", "k2", "k3", "k4"],
                             choices=list(POLICIES))
            sub.add_argument("--worlds", choices=["known", "heldout"], default="known",
                             help="which set of worlds; heldout is the main run")
            sub.add_argument("--cases", nargs="+", help="case ids; default: the whole set")
            sub.add_argument("--repeats", type=int, default=3)
            sub.add_argument("--retry-failed", action="store_true")
            sub.add_argument("--no-trace-server", action="store_true")
            sub.add_argument("--router", choices=["on", "off"], default="on",
                             help="on: k1 goes first and decides whether k3b and k4 start")
    forced = commands.add_parser("probe-k4")
    forced.add_argument("--out", type=Path, required=True)
    forced.add_argument("--case", default="case-hzmo", choices=list(all_worlds()))
    forced.add_argument("--calls", type=int, default=5, choices=range(3, 11))
    quota = commands.add_parser("quota")
    quota.add_argument("--status", action="store_true", help="show the counts (also the default)")
    quota.add_argument("--console-count", type=int, help="requests today per the web console")
    quota.add_argument("--source", default="read from the console by hand")
    args = parser.parse_args(argv)
    try:
        if args.command == "quota":
            return _quota(args)
        if args.command == "traces":
            return _traces(args)
        if args.command == "probe-k4":
            return _probe_k4(args)
        if args.command == "probe":
            return _probe(args)
        worlds = heldout_worlds() if args.worlds == "heldout" else all_worlds()
        if args.cases:
            worlds = {c: worlds[c] for c in args.cases}
        return (_run if args.command == "run" else _plan)(args, worlds)
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
