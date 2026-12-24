"""Auditor: unchanged CodeGate on the remedies the preparer did not try."""
import json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.dont_write_bytecode = True
from rivals import EXTRA
from new_worlds import CASES, NEWER
from core import Condition, Hypothesis, Op, Proposal, Remedy, RunRecord, SymptomCheck, Verdict
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
B, S = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION
out = HERE / ("rivalgate_" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())); out.mkdir()
rows = []
for item in sys.argv[1:]:
    key, name = item.split(":", 1); w, _ = CASES[key]
    with SeededLab(w) as lab:
        case = build_case(lab); acts = EXTRA[key](lab)[name]
        page = w.open_page(lab.refs)[0]
        chk = SymptomCheck("page", (page,), (Condition(0, "status", Op.EQ, 200),))
        p = Proposal(S, (Hypothesis("h1", "x", S, Remedy(acts)), Hypothesis("h2", "y", B, Remedy((NEWER,)))), "h1", "h2", chk, "d")
        g = CodeGate(lab, RunRecord(out / f"{key}_{name.replace('/', '_').replace(' ', '_')}.jsonl"), workers=3).evaluate(case, p, None)
        rows.append({"case": key, "remedy": name, "accepted": g.accepted, "failed": [c.code.value for c in g.checks if not c.passed]})
        print(json.dumps(rows[-1]), flush=True)
        (out / "summary.json").write_text(json.dumps(rows, indent=1))
