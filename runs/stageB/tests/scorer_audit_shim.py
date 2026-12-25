"""Run one of the auditor's scripts, unchanged, with its version 2 rulings completed to
the version 3 schema. Usage: scorer_audit_shim.py edges.py [arguments]"""
import runpy
import sys
from pathlib import Path

AUDIT = Path(__file__).resolve().parents[1] / "audit_puanlayici"
sys.dont_write_bytecode = True
sys.path[:0] = [str(AUDIT), str(AUDIT.parents[2] / "src")]
import scorer.truth as truth  # noqa: E402

real, extra = truth.check_rulings, {"reason": "x", "date": "2026-12-30", "by": "x"}


def completed(data, worlds):
    full = lambda one: {**extra, **one, "evidence": "runs/x"}  # noqa: E731
    data = {**data, **{s: {k: full(v) for k, v in data[s].items()}
                       for s in ("disputed", "broken_worlds") if s in data}}
    if data.get("pilot_bodies_complete"):
        data["pilot_bodies_complete"] = full(data["pilot_bodies_complete"])
    return real(data, worlds)


truth.check_rulings = completed
sys.argv = sys.argv[1:]
runpy.run_path(str(AUDIT / sys.argv[0]), run_name="__main__")
