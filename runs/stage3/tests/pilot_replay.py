"""Replay the pilot's K4 read and experiment calls on the present toolbox. No model."""
import json, tempfile
from pathlib import Path
from core import Budget, RunRecord
from runner.__main__ import all_worlds
from toolbox import ArmToolbox, prepare
for run in json.loads(Path("tests/arm_support/pilot_calls.json").read_text())["runs"]:
    lab, case = prepare(all_worlds()[run["case_id"]]); d = Path(tempfile.mkdtemp())
    t = ArmToolbox(lab=lab, case=case, gate=None, budget=Budget(10, 2), events=RunRecord(d/"e"), raw=RunRecord(d/"r"))
    print("==", run["run"])
    for name, a in run["calls"]:
        o = t.call(name, a)
        print(name, o["status"] if name == "read_state" else (o["symptom_present"], "charged" if o["charged"] else "free", o["error"]))
    print(t.counts); lab.close()
