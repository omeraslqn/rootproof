"""Auditor: corrected COPIES of two probes. No world was changed.

E2: one more monthly task, made inside the probe, must keep its day of the month (healthy control).
H2: a monthly task half an hour after midnight must keep its day and hour (goal).
"""
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src")); sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
import pinned_worlds  # new_worlds.py as committed and audited on 24 Dec; the live file is being edited
sys.modules["new_worlds"] = pinned_worlds
from new_worlds import CASES, NY, finish, task, guarded  # noqa: E402

def _extra(app, refs, first, want):
    def go():
        i = task(app, refs["project"], "Extra monthly", repeat_mode=1,
                 due_date=datetime.fromisoformat(first).replace(tzinfo=NY).isoformat())
        t = finish(app, i)
        got = datetime.fromisoformat(t["due_date"].replace("Z", "+00:00"))
        return {"ok": got == datetime.fromisoformat(want).replace(tzinfo=NY) and not t["done"], "got": t["due_date"]}
    return guarded(go, {"ok": False})

def _with(key, field, first, want):
    w, cells = CASES[key]
    def probe(app, refs):
        p = w.probe(app, refs); x = _extra(app, refs, first, want)
        return replace(p, **{field: getattr(p, field) and x["ok"]}, details={**p.details, "extra": x})
    return replace(w, probe=probe), cells

FIXED = {"E2": _with("E", "healthy_ok", "2027-04-30T14:00:00", "2027-05-30T14:00:00"),
         "H2": _with("H", "goal_achieved", "2027-03-01T00:30:00", "2027-04-01T00:30:00")}
