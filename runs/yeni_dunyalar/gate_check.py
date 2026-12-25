"""Run the unchanged code gate (src/gate) on right and wrong proposals, no model.

    .venv/bin/python runs/yeni_dunyalar/gate_check.py [case ...]
ROUNDS clean seeds per case; the gate itself repeats every trial on 3 fresh copies.
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from new_worlds import CASES, NEWER
from core import (Condition, Hypothesis, Op, Proposal, Remedy, RunRecord, SymptomCheck, Verdict)
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab

BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
N = "newer"
# case: list of (name, verdict, remedy cell, rival cell, accept?)
Z = "server zone="
PLAN = {
    "T": [("right", BUG, N, "include undated", True), ("sham undated", SETTING, "include undated", N, False),
          ("sham parent date", SETTING, "date the parent", N, False), ("sham unlink", SETTING, "unlink the subtask", N, False)],
    "I": [("right", BUG, N, "other prefix", True), ("sham prefix", SETTING, "other prefix", N, False),
          ("sham spacer", SETTING, "add a task numbered 100", N, False)],
    "E": [("newer", BUG, N, Z + "NY", False), ("28 days", SETTING, "every 28 days instead", N, False),
          *((z.split("/")[1], SETTING, Z + z, N, False) for z in (
              "Australia/Sydney", "Asia/Vladivostok", "Pacific/Auckland", "Pacific/Kiritimati")),
          ("Sydney and newer", TWO, Z + "Australia/Sydney+newer", N, False)],
    "H": [("right", SETTING, Z + "NY", N, True), ("Chicago", SETTING, Z + "America/Chicago", N, False),
          ("Halifax", SETTING, Z + "America/Halifax", N, False), ("newer only", BUG, N, Z + "NY", False)],
    "N3": [("right", SETTING, "include undated", N, True), ("titles", SETTING, "list the undated titles", N, False),
           ("one title", SETTING, "leave out one title", N, False), ("loosen", SETTING, "loosen the filter", N, False),
           ("newer only", BUG, N, "include undated", False)],
    "K": [("newer", BUG, N, "board includes undated", False), ("board", SETTING, "board includes undated", N, False),
          ("board and newer", TWO, "board includes undated+newer", N, False),
          ("open cards", SETTING, "Soon: open cards", N, False), ("not titled", SETTING, "Soon: open, not titled", N, False)],
    "D": [("newer", BUG, N, "default column=Done", False), ("by state", SETTING, "columns by state", N, False),
          ("default", SETTING, "default column=Done", N, False), ("move card", SETTING, "move the shown card", N, False)],
}
ROUNDS = 3
OUT = Path(__file__).parent / ("gate_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))


def main():
    OUT.mkdir()
    rows = []
    for number, key in [(n, k) for n in range(1, ROUNDS + 1) for k in sys.argv[1:] or PLAN]:
        w, cells = CASES[key]
        with SeededLab(w) as lab:
            case = build_case(lab)
            (OUT / f"{key}_{number}_case.json").write_text(json.dumps(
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
                record = RunRecord(OUT / f"{key}_{number}_{name.replace(' ', '_').replace(',', '')}.jsonl")
                began = time.monotonic()
                gate = CodeGate(lab, record, workers=2)
                res = gate.evaluate(case, proposal, None)
                failed = [c.code.value for c in res.checks if not c.passed]
                row = {"case": key, "round": number, "proposal": name, "verdict": verdict.value, "remedy": remedy, "rival": rival,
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
