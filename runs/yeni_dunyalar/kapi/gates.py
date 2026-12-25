"""Auditor: the unchanged CodeGate on clean cures of sweep.py and on the corrected probes.
    gates.py <seeds> key|VERDICT|option[|rival option] ...      option names as in sweep.py; workers=2 (at most 2 copies)."""
import json, sys, time
from sweep import ALL, HERE, NEWER, CASES, FIXED, call, options
from core import Condition, Hypothesis, Op, Proposal, Remedy, RunRecord, SymptomCheck, Verdict
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
out = HERE / ("gates_" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())); out.mkdir(); rows = []
B, S, T = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
V = {"BUG": B, "SETTING": S, "TWO": T}
plan = {}
for item in sys.argv[2:]:
    key, *rest = item.split("|"); plan.setdefault(key, []).append(rest)
for key, items in plan.items():
    for seed in range(1, int(sys.argv[1]) + 1):
        w = ALL[key]
        with SeededLab(w) as lab:
            case = build_case(lab)
            with lab.fresh_copy() as c: st = call(c, "GET", "/user")["settings"]
            o = {"newer": (NEWER,), **options(st), **({**CASES, **FIXED}[key][1](lab) if key in {**CASES, **FIXED} else {})}
            get = lambda n: o[n] if n in o else (*o[n.removesuffix(" + newer")], NEWER)
            gate = None
            for n, (verdict, name, *rival) in enumerate(items):
                v = V[verdict]; rv = S if v is B else B
                ra = get(rival[0]) if rival else ((NEWER,) if v is not B else get("week start"))
                page = w.open_page(lab.refs)[0]
                p = Proposal(v, (Hypothesis("h1", "x", v, Remedy(get(name))), Hypothesis("h2", "y", rv, Remedy(ra))), "h1", "h2",
                             SymptomCheck("page", (page,), (Condition(0, "status", Op.EQ, 200),)), "d")
                gate = CodeGate(lab, RunRecord(out / f"{key}_{seed}_{n}.jsonl"), workers=2)
                g = gate.evaluate(case, p, None)
                r = {"case": key, "seed": seed, "verdict": verdict, "remedy": name, "accepted": g.accepted,
                     "failed": [c.code.value for c in g.checks if not c.passed], "durability": g.durability and str(g.durability)}
                rows.append(r); print(json.dumps(r), flush=True); (out / "summary.json").write_text(json.dumps(rows, indent=1))
