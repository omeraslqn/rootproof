"""What an arm would be told, for each held-out world: the case, answers to reads that go wrong,
and the reply to the rejected proposal of the truth file. No arm and no model. Scans all of it."""
import json
import re
import tempfile
from pathlib import Path

from measure import ALL, HERE, TRUTH
from core import RunRecord
from core.record import to_json
from gate import CodeGate
from scorer.truth import fake_proposal
from core import Budget
from toolbox import ArmToolbox, prepare
from toolbox.leakscan import notes, scan

docs, rows = notes(), []
for cid, world in ALL.items():
    lab, case = prepare(world)
    with lab, tempfile.TemporaryDirectory() as tmp, RunRecord(Path(tmp) / "e") as e, RunRecord(Path(tmp) / "r") as r:
        tools = ArmToolbox(lab=lab, case=case, gate=CodeGate(lab, None, workers=3), budget=Budget(3, 2),
                           events=e, raw=r, form_repairs=0)
        reads = [tools.call("read_state", {"path": p}) for p in (
            "/tasks/999", "/filters/99", "/projects/99/views/1/tasks", "/tasks/1", "/user", "/projects/2/views")]
        bare = ArmToolbox(lab=lab, case=case, gate=CodeGate(lab, None, workers=3), budget=Budget(0, 2),
                          events=e, raw=r, investigates=False)
        told = bare.propose_verdict(fake_proposal(TRUTH[cid]))
    leaks = scan(reads, case=case, docs=docs) + scan(told, case=case, case_text=False, docs=docs)
    text = json.dumps(to_json([case, reads, told]))
    leaks += re.findall(r"FACTS|heldout|SPARE|month-end-overflow|root_cause|sham|\bfake\b", text)
    rows.append({"case": cid, "leaks": leaks, "told": to_json(told), "reads": to_json(reads)})
    print(cid, "leaks:", leaks, json.dumps(to_json(told))[:260], flush=True)
(HERE / "arm_view.json").write_text(json.dumps(rows, indent=1))
