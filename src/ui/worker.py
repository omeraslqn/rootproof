"""Run one case with the real engine, in a process of its own.

    python -m ui.worker --case case-dmfo --mode playbook --out runs/ui/live/<id>

The page starts it. It is `runner run` for one case, with the router on, except that the
gate runs at most two copies at a time. SIGINT stops it cleanly: the run is recorded as
interrupted and its copies are removed. The outcome is written to worker.json.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import signal
import sys
import time
from pathlib import Path

from gate import CodeGate
from llm.secrets import redact
from llm.tracing import trace_target
from runner.__main__ import _environment, _settings, all_worlds, awake, heldout_worlds
from runner.batch import Refused, load_arm, run_batch

GATE_COPIES = 2  # at the same time
ARMS = {"playbook": "k1", "full": "k4"}  # with the router on, k1 always goes before k4


def work(case: str, mode: str, out: Path) -> dict:
    env, arm = _environment(), ARMS[mode]
    settings = _settings(out, env, mode == "full")
    settings.router = True
    settings.make_gate = lambda lab, record: CodeGate(lab, record, workers=GATE_COPIES)
    settings.say = lambda line: print(redact(str(line)), flush=True)
    if mode == "full":
        if not (env.get("FI_API_KEY") and env.get("FI_SECRET_KEY")):
            raise Refused("the Future AGI keys are missing in .env")
        settings.target = trace_target(env)
    with awake():
        going = run_batch({arm: load_arm(arm)}, {case: {**all_worlds(), **heldout_worlds()}[case]}, 1, settings)
    return {"state": "done", "model_available": going}


def main() -> int:
    parser = argparse.ArgumentParser(prog="ui.worker")
    parser.add_argument("--case", required=True)
    parser.add_argument("--mode", choices=list(ARMS), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    # A process started in the background may inherit "ignore".
    signal.signal(signal.SIGINT, signal.default_int_handler)
    with open(args.out.parent.parent / "worker.lock", "a") as lock:
        try:
            for _ in range(20):
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    time.sleep(0.1)
            else:
                raise Refused("another run is still going")
            outcome = work(args.case, args.mode, args.out)
        except KeyboardInterrupt:
            outcome = {"state": "stopped", "message": "Stopped by a person."}
        except Refused as error:
            outcome = {"state": "refused", "message": str(error)}
        except Exception as error:
            outcome = {"state": "failed", "message": f"{type(error).__name__}: {error}"}
        fresh = args.out / "worker.new"
        fresh.write_text(json.dumps(redact(outcome)) + "\n", encoding="utf-8")
        fresh.replace(args.out / "worker.json")
    return 0 if outcome["state"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
