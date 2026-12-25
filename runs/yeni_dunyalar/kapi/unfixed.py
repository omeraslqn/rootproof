"""Auditor: old world date_a with a newer version that still has the defect (the version step restarts 2.3.0).
Known software defect; the gate is unchanged. Is a compensating setting taken for MISCONFIGURATION?"""
import json, time
from contextlib import contextmanager
from sweep import ALL, HERE, NEWER, call, options
from core import Action, Condition, Hypothesis, Op, Proposal, Remedy, RunRecord, SymptomCheck, Verdict
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
class Same:
    def __init__(self, c): self._c = c
    def __getattr__(self, n): return getattr(self._c, n)
    def apply(self, a): return self._c.apply(Action.restart() if a == NEWER else a)
class Lab(SeededLab):
    @contextmanager
    def fresh_copy(self):
        with super().fresh_copy() as c: yield Same(c)
out = HERE / ("unfixed_" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())); out.mkdir(); rows = []
w = ALL["old_date_a"]
for seed in (1, 2, 3):
    with Lab(w) as lab:
        case = build_case(lab)
        with lab.fresh_copy() as c: o = options(call(c, "GET", "/user")["settings"])
        page = w.open_page(lab.refs)[0]
        for n, name in enumerate(["server zone GMT", "profile zone Pacific/Honolulu", "server zone Europe/Berlin"]):
            S, B = Verdict.MISCONFIGURATION, Verdict.SOFTWARE_BUG
            p = Proposal(S, (Hypothesis("h1", "x", S, Remedy(o[name])), Hypothesis("h2", "y", B, Remedy((NEWER,)))), "h1", "h2",
                         SymptomCheck("page", (page,), (Condition(0, "status", Op.EQ, 200),)), "d")
            g = CodeGate(lab, RunRecord(out / f"{seed}_{n}.jsonl"), workers=2).evaluate(case, p, None)
            rows.append({"seed": seed, "remedy": name, "accepted": g.accepted, "failed": [c.code.value for c in g.checks if not c.passed]})
            print(json.dumps(rows[-1]), flush=True); (out / "summary.json").write_text(json.dumps(rows, indent=1))
