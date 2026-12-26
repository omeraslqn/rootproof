"""Run one case with the real engine, in a process of its own under `ui.worker`.

    python -m ui.engine --case case-dmfo --mode playbook --out runs/ui/live/<id>

It is `runner run` for one case, with the router on, except that the gate runs at most two
copies at a time. `.env` is read only if a model is needed. One SIGINT stops it: the run is
recorded as interrupted. The outcome is written to engine.json.

Mode "trap" runs `trap.run` instead. What the person hid comes as the first line of standard
input; `trap` writes it down only after the investigation has ended.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import threading
from pathlib import Path

from opentelemetry.sdk.trace.export import SpanExportResult

from gate import CodeGate
from llm import tracing
from llm.secrets import redact
from runner.__main__ import _environment, _settings, all_worlds, awake, heldout_worlds
from runner.batch import Refused, load_arm, run_batch
from trap import read_setup, run as run_trap

GATE_COPIES = 2  # at the same time
ARMS = {"playbook": "k1", "full": "k4"}  # with the router on, k1 always goes before k4


def end_with_the_worker() -> None:
    """The worker holds the other end of stdin and never writes. If it is killed, this
    process and all its copies, one group, end at once."""
    def watch() -> None:
        os.read(0, 1)
        os.killpg(0, signal.SIGKILL)

    threading.Thread(target=watch, daemon=True).start()


def note_exports(path: Path) -> None:
    """Record whether the trace server accepted the spans; the SDK only logs failures."""
    class Noting(tracing.RedactingExporter):
        def export(self, spans, *args, **kwargs):
            result = super().export(spans, *args, **kwargs)
            with open(path, "a", encoding="utf-8") as file:
                file.write(json.dumps({
                    "spans": len(spans), "accepted": result is SpanExportResult.SUCCESS}) + "\n")
            return result

    tracing.RedactingExporter = Noting


def work(case: str, mode: str, out: Path) -> dict:
    env, arm = _environment() if mode == "full" else {}, ARMS[mode]
    settings = _settings(out, env, mode == "full")
    settings.router = True
    settings.make_gate = lambda lab, record: CodeGate(lab, record, workers=GATE_COPIES)
    settings.say = lambda line: print(redact(str(line)), flush=True)
    if mode == "full":
        if not (env.get("FI_API_KEY") and env.get("FI_SECRET_KEY")):
            raise Refused("the Future AGI keys are missing in .env")
        settings.target = tracing.trace_target(env)
        note_exports(out / "trace_export.jsonl")
    with awake():
        going = run_batch({arm: load_arm(arm)}, {case: {**all_worlds(), **heldout_worlds()}[case]}, 1, settings)
    return {"state": "done", "model_available": going}


def work_on_trap(line: bytes, out: Path) -> dict:
    run_trap(read_setup(json.loads(line)), out / "trap", lambda text: print(text, flush=True))
    return {"state": "done", "model_available": True}


def main() -> int:
    parser = argparse.ArgumentParser(prog="ui.engine")
    parser.add_argument("--case", required=True)
    parser.add_argument("--mode", choices=[*ARMS, "trap"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    # A process started in the background may inherit "ignore".
    signal.signal(signal.SIGINT, signal.default_int_handler)
    line = sys.stdin.buffer.readline() if args.mode == "trap" else b""  # before the watch below
    end_with_the_worker()
    try:
        outcome = work_on_trap(line, args.out) if args.mode == "trap" else work(args.case, args.mode, args.out)
    except KeyboardInterrupt:
        outcome = {"state": "stopped", "message": "Interrupted."}
    except Refused as error:
        outcome = {"state": "refused", "message": str(error)}
    except Exception as error:
        outcome = {"state": "failed", "message": f"{type(error).__name__}: {error}"}
    fresh = args.out / "engine.new"
    fresh.write_text(json.dumps(redact(outcome)) + "\n", encoding="utf-8")
    fresh.replace(args.out / "engine.json")
    return 0 if outcome["state"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
