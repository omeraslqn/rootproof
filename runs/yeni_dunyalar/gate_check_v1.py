"""Run the unchanged code gate (src/gate) on right and wrong proposals, no model.

    .venv/bin/python runs/yeni_dunyalar/gate_check.py [case ...]
One clean seed per case; the gate itself repeats every trial on 3 fresh copies.
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from new_worlds_v1 import CASES, NEWER
from core import (Condition, Hypothesis, Op, Proposal, Remedy, RunRecord, SymptomCheck, Verdict)
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab

BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
N = "newer"
# case: list of (name, verdict, remedy cell, rival cell, accept?)
PLAN = {
    "R1": [("right", BUG, N, "default=home", True), ("sham", SETTING, "default=home", N, False)],
    "R2": [("right", TWO, "default=0+newer", "default=home", True), ("newer only", BUG, N, "default=home", False),
           ("sham", SETTING, "default=home", N, False)],
    "R3": [("right", SETTING, "default=home", N, True), ("right, other way", SETTING, "default=0", N, True),
           ("newer only", BUG, N, "default=home", False)],
    "L": [("right", BUG, N, "repeat from completion", True), ("sham", SETTING, "untick by hand", N, False)],
    "P": [("newer", BUG, N, "other week start", False), ("sham", SETTING, "other week start", N, False)],
    "F": [("right", SETTING, "done column=Shipped", N, True), ("newer only", BUG, N, "done column=Shipped", False),
          ("both", TWO, "done column=Shipped+newer", N, False), ("by hand", SETTING, "tick one card by hand", N, False)],
    "H": [("right", SETTING, "server zone=NY", N, True), ("newer only", BUG, N, "server zone=NY", False),
          ("both", TWO, "server zone=NY+newer", N, False), ("profile", SETTING, "profile zone=GMT", N, False)],
    "E": [("newer", BUG, N, "server zone=NY", False), ("28 days", SETTING, "every 28 days instead", N, False),
          ("server zone", SETTING, "server zone=NY", N, False), ("both", TWO, "server zone=NY+newer", N, False)],
    "G": [("newer", BUG, N, "create it again", False), ("recreate", SETTING, "create it again", N, False)],
    "N1": [("right", BUG, N, "no filter text", True), ("sham", SETTING, "no filter text", N, False)],
    "N2": [("right", TWO, "include undated+newer", "include undated", True), ("newer only", BUG, N, "include undated", False),
           ("setting only", SETTING, "include undated", N, False)],
    "N3": [("right", SETTING, "include undated", N, True), ("newer only", BUG, N, "include undated", False),
           ("both", TWO, "include undated+newer", N, False)],
    "S": [("right", BUG, N, "filter priority>=2", True), ("sham filter", SETTING, "filter priority>=2", N, False),
          ("sham unlink", SETTING, "unlink the subtask", N, False), ("sham parent", SETTING, "raise the parent", N, False)],
    "U": [("right", BUG, N, "other week start", True), ("sham", SETTING, "other week start", N, False)],
}
OUT = Path(__file__).parent / ("gate_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))


def main():
    OUT.mkdir()
    rows = []
    for key in sys.argv[1:] or PLAN:
        w, cells = CASES[key]
        with SeededLab(w) as lab:
            case = build_case(lab)
            (OUT / f"{key}_case.json").write_text(json.dumps(
                {"complaint": case.complaint, "facts": case.customer_facts, "now": case.now,
                 "settings": case.server_settings, "state": case.state}, indent=1, default=str))
            acts = {N: (NEWER,), **cells(lab)}
            for name, verdict, remedy, rival, want in PLAN[key]:
                other = next(v for v in (BUG, SETTING) if v is not verdict)
                hyps = (Hypothesis("h1", "first", verdict, Remedy(acts[remedy])),
                        Hypothesis("h2", "second", other, Remedy(acts[rival])))
                page = w.open_page(lab.refs)[0]
                check = SymptomCheck("the page opens", (page,), (Condition(0, "status", Op.EQ, 200),))
                proposal = Proposal(verdict, hyps, "h1", "h2", check, "draft")
                record = RunRecord(OUT / f"{key}_{name.replace(' ', '_').replace(',', '')}.jsonl")
                began = time.monotonic()
                gate = CodeGate(lab, record, workers=3)
                res = gate.evaluate(case, proposal, None)
                failed = [c.code.value for c in res.checks if not c.passed]
                row = {"case": key, "proposal": name, "verdict": verdict.value, "remedy": remedy, "rival": rival,
                       "accepted": res.accepted, "as_expected": res.accepted == want, "failed": failed,
                       "rival_outcome": res.rival_outcome and res.rival_outcome.value,
                       "fields": [*res.changed_fields, *res.unneeded_fields], "copies": gate.copies,
                       "seconds": round(time.monotonic() - began, 1)}
                rows.append(row)
                print("OK " if row["as_expected"] else "BAD", json.dumps(row), flush=True)
                (OUT / "summary.json").write_text(json.dumps(rows, indent=1))
    print(OUT)


if __name__ == "__main__":
    main()
