"""Command line of the runner. From the repository root:

    PYTHONPATH=src .venv/bin/python -m runner plan   --out runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m runner run    --out runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m runner quota  [--console-count 14]
    PYTHONPATH=src .venv/bin/python -m runner traces --out runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m runner probe  --out runs/stage4/main

`probe` asks the model for one tool call, to see that it accepts the tool schemas.

`run` continues a batch: finished runs are skipped. Exit status: 0 done,
75 stopped by the quota (run the same command later), 1 refused or incomplete.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import dotenv_values

from llm import LLMError, QuotaExceeded
from llm.client import DEFAULT_REASONING_EFFORT, GEMINI_MODEL
from llm.secrets import add_secrets
from llm.tracing import trace_target
from toolbox import tool_definitions
from toolbox.leakscan import ROOT
from toolbox.parsing import read_arguments

from .batch import Refused, Settings, attempts, check_trace, load_arm, run_batch, slots, worst_case
from .llm import MAX_ATTEMPTS, CountingClient
from .policy import POLICIES
from .quota import DAILY_STOP, DailyLimit, QuotaLedger, quota_day

LEDGER = ROOT / "runs" / "stage3" / "quota" / f"{GEMINI_MODEL}.jsonl"

PROBE = ("This is a test of the tool format. Call try_actions once: one API action, POST /labels "
         "with the body {\"title\": \"sample\"}, no hypotheses, no predictions, no reads.")


def all_worlds() -> dict:
    from worlds.index_date_adapter import WORLDS as index_date
    from worlds.limit_worlds import WORLDS as limit

    return {w.case_id: w for w in (*limit.values(), *index_date.values())}


def _environment() -> dict:
    env = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    add_secrets(*(env.get(k) for k in ("GEMINI_API_KEY", "FI_API_KEY", "FI_SECRET_KEY")))
    return env


def _run(args, worlds) -> int:
    from gate import CodeGate

    env, arms = _environment(), {name: load_arm(name) for name in args.arms}
    settings = Settings(args.out, lambda lab, record: CodeGate(lab, record, workers=3))
    if any(POLICIES[a].llm_calls for a in arms):
        if not env.get("GEMINI_API_KEY"):
            raise Refused("GEMINI_API_KEY is missing in .env")
        if env.get("FI_API_KEY") and env.get("FI_SECRET_KEY"):
            settings.target = trace_target(env)
        elif not args.no_trace_server:
            raise Refused("Future AGI keys are missing in .env; --no-trace-server keeps only "
                          "local span files, which do not count as Future AGI traces")
        settings.ledger = QuotaLedger(LEDGER)
        settings.model = {"provider": "gemini", "name": GEMINI_MODEL,
                          "reasoning_effort": DEFAULT_REASONING_EFFORT}
        settings.make_client = lambda run, cap, log_path: CountingClient(
            "gemini", api_key=env["GEMINI_API_KEY"], log_path=log_path,
            ledger=settings.ledger, run=run, cap=cap)
    quota_left = run_batch(arms, worlds, args.repeats, settings, args.retry_failed)
    known = attempts(args.out)
    undone = [s for s in slots(arms, worlds, args.repeats)
              if not any(r["status"] == "completed" for r in known.get(s, []))]
    print(f"{len(undone)} runs without a result" + "".join(f"\n  {s}" for s in undone))
    return 75 if not quota_left else 1 if undone else 0


def _probe(args) -> int:
    """One model call with all tool schemas, about no case at all."""
    key = _environment().get("GEMINI_API_KEY")
    if not key:
        raise Refused("GEMINI_API_KEY is missing in .env")
    args.out.mkdir(parents=True, exist_ok=True)
    client = CountingClient("gemini", api_key=key, log_path=args.out / "schema_probe.jsonl",
                            ledger=QuotaLedger(LEDGER), run=f"{args.out.name}/schema_probe", cap=1)
    try:
        reply = client.chat([{"role": "user", "content": PROBE}], tool_definitions(),
                            tool_choice="auto")
    except (LLMError, DailyLimit) as error:
        print(f"probe failed after {client.calls} requests: {error}", file=sys.stderr)
        return 75 if isinstance(error, (QuotaExceeded, DailyLimit)) else 1
    print(f"tool schemas accepted ({client.calls} requests)")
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
        print(f"{arm}: {row['runs']} runs to do, at most {row['requests']} model requests")
    total = sum(row["requests"] for row in plan.values())
    ledger = QuotaLedger(LEDGER)
    used, held = ledger.used_today(), ledger.reserved()
    print(f"total: at most {total} model requests without retries, {total * MAX_ATTEMPTS} "
          "if the server fails every time it can; nothing was started")
    print(f"a run starts only if {MAX_ATTEMPTS} attempts for each of its calls still fit today")
    print(f"today: {used} used, {held} held; the count must stay below {DAILY_STOP}, so the "
          f"whole plan {'fits' if used + held + total < DAILY_STOP else 'does NOT fit'} today without retries")
    return 0


def _quota(args) -> int:
    import time

    ledger = QuotaLedger(LEDGER)
    if args.console_count is not None:
        ledger.set_console_count(args.console_count, args.source)
    print(f"quota day {quota_day(time.time())} (starts 11:00 Turkish time): "
          f"{ledger.used_today()} used, {ledger.reserved()} held, stop at {DAILY_STOP}")
    return 0


def _traces(args) -> int:
    target, missing = trace_target(_environment()), 0
    for runs in attempts(args.out).values():
        for run in runs:
            if run["end"] and run["end"]["trace"]["spans"]:
                found = check_trace(run["folder"], target)
                missing += not found
                print(f"{run['folder'].name}: {'found' if found else 'NOT found'} on {target.name}")
    return 1 if missing else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="runner", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "plan", "traces", "probe"):
        sub = commands.add_parser(name)
        sub.add_argument("--out", type=Path, required=True)
        if name in ("run", "plan"):
            sub.add_argument("--arms", nargs="+", default=["k1", "k2", "k3", "k4"],
                             choices=list(POLICIES))
            sub.add_argument("--cases", nargs="+", help="case ids; default: all")
            sub.add_argument("--repeats", type=int, default=3)
            sub.add_argument("--retry-failed", action="store_true")
            sub.add_argument("--no-trace-server", action="store_true")
    quota = commands.add_parser("quota")
    quota.add_argument("--console-count", type=int, help="requests today per the web console")
    quota.add_argument("--source", default="read from the console by hand")
    args = parser.parse_args(argv)
    try:
        if args.command == "quota":
            return _quota(args)
        if args.command == "traces":
            return _traces(args)
        if args.command == "probe":
            return _probe(args)
        worlds = all_worlds()
        if args.cases:
            worlds = {c: worlds[c] for c in args.cases}
        return (_run if args.command == "run" else _plan)(args, worlds)
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
