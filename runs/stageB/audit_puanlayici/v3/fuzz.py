"""Random batches: expected counts from the drawn outcomes against the scorer."""
import sys, random, tempfile, collections
from pathlib import Path
from synth import *
from scorer.protocol import Protocol, dispute_id, as_text
from scorer.truth import check_rulings, truth_problems
assert not truth_problems({"schema": 2, "worlds": TRUTH}), truth_problems({"schema": 2, "worlds": TRUTH})
seed0, count = int(sys.argv[1]), int(sys.argv[2]); bad = 0; seen = collections.Counter()
def draw(rng, c, pr, stage):
    np = TRUTH[c]["verdict"] == N
    x = rng.random()
    if x < pr: return "said" if np else "right"
    return rng.choice(["wrong", "said", "rejected", "none"] + ([] if np else ["offa", "offb"])) if rng.random() < .35 else rng.choice(["said", "rejected", "none"])
def acts(o, c):
    return {"right": lambda: [(wrong(c), ["RIVAL"]), (right(c), "ok")], "wrong": lambda: [(wrong(c) if TRUTH[c]["verdict"] != N else prop(B, [VER]), "ok")],
            "said": lambda: [(prop(N, []), "ok")], "rejected": lambda: [(None, "form"), (prop(B, [srv("service.q")]), ["GOAL"])], "none": lambda: [],
            "offa": lambda: [(off(c, "a"), "ok")], "offb": lambda: [(off(c, "b"), "ok")]}[o]()
for seed in range(seed0, seed0 + count):
    rng = random.Random(seed); d = tempfile.mkdtemp(); b = Batch(d + "/b")
    pu = {c: rng.choice([0, .5, .9, 1]) for c in TRUTH}; pc = {c: rng.choice([0, .3, .6, 1]) for c in TRUTH}
    clean = rng.random() < .5; infra = rng.choice([0, 0, .05]); res = {}; wrongruns = 0; traced = calledn = 0; costs = collections.Counter()
    ruling = {}; rul = {k: rng.choice([None, True, False]) for k in ("offa", "offb")}
    for c in TRUTH:
        for r in (1, 2, 3):
            def stage(arm, o, first=None):
                """infra failures first; returns counted name or None"""
                global wrongruns, traced, calledn
                prev = []
                for _ in range(2):
                    if rng.random() >= infra: break
                    tr = rng.choice([("cloud",), ("no",), ()])
                    n = b.run(arm, c, r, [], status=rng.choice(["llm_error", "crashed", "environment_fault"]), first=first, trace=tr, repeats=[{"run": p, "status": "x"} for p in prev]); prev.append(n)
                    costs[arm] += 5 * (arm != "k1")
                    if arm != "k1": calledn += 1; traced += tr == ("cloud",)
                else: return None
                if o == "dec": return b.run(arm, c, r, first=first)
                tr = rng.choice([("cloud",)]*9 + [("no", "cloud")] + ([("local",), ("no",)] if not clean else []))
                if arm != "k1": calledn += 1; traced += tr[-1] == "cloud"; costs[arm] += 5
                return b.run(arm, c, r, acts(o, c), first=first, trace=tr)
            t = draw(rng, c, 1 if c == "case-in" else .1 if not clean else 0, "k1")
            if clean and t in ("wrong", "offa", "offb"): t = "none"
            tn = stage("k1", t)
            if tn is None: res[c, r] = ("missing",)*3; continue
            firm = t in ("right", "wrong", "offa", "offb")
            if t == "wrong": wrongruns += 1
            if t in rul and rul[t] is False: wrongruns += 1
            fv = {"right": TRUTH[c]["verdict"], "wrong": B if TRUTH[c]["verdict"] != B else M}.get(t, TRUTH[c]["verdict"])
            out = []
            for arm, p in (("k4", pu), ("k3b", pc)):
                o = "dec" if firm else draw(rng, c, p[c], arm)
                if clean and o in ("wrong", "offa", "offb"): o = "right" if c in FIRM else "said"
                n = stage(arm, o, (tn, firm, fv)) if not firm else b.run(arm, c, r, first=(tn, firm, fv))
                if n is None: out.append("missing"); continue
                if o == "wrong" or rul.get(o) is False: wrongruns += 1
                out.append(t if firm else o)
            res[c, r] = (t, *out)
    broken = rng.sample(list(TRUTH), rng.choice([0, 0, 1, 1, 2, 3])); pilot = rng.choice([True, True, True, False, None])
    acc = [("fake-case-b1", 2)] if rng.random() < .2 else []; skip = [("fake-case-m1", 1)] if rng.random() < .2 else []
    b.fakes(accept=acc, skip=skip)
    from core.record import from_json; from core.types import Proposal
    from scorer.score import Claim
    for k, v in rul.items():
        for c in FIRM:
            if v is not None and any(k in x for (cc, _), x in res.items() if cc == c):
                q = from_json(Proposal, off(c, k[-1])); ruling[dispute_id(c, Claim(1, "", q.verdict.value, actions=q.chosen.remedy.actions))] = {"valid": v, **X3}
    R = check_rulings({"schema": 2, "disputed": ruling, "broken_worlds": {c: {"auditor_saw_results": False, **X3} for c in broken},
        **({"pilot_bodies_complete": {"met": pilot, **X3}} if pilot is not None else {})}, TRUTH)
    P = Protocol(b.p, TRUTH, R); errs = []
    def eq(name, got, want):
        if got != want: errs.append((name, got, want))
    def kind(o, c):
        if o == "missing": return "missing"
        if o == "wrong" or rul.get(o, 1) is False: return "wrong firm verdict"
        if o in ("offa", "offb"): return "disputed"
        if o == "right": return "right"
        return "right" if TRUTH[c]["verdict"] == N else "not proven"
    K = {a: {s: kind(o[i], s[0]) for s, o in res.items()} for i, a in enumerate("TUC")}
    for a in "TUC":
        nums = {n.name: n for n in P.arm_numbers(a)}
        for k in ("right", "disputed", "wrong firm verdict", "not proven", "missing"):
            eq((a, k), nums["worlds with a firm answer: "+k].value, sum(K[a][s] == k for s in K[a] if s[0] in FIRM))
        eq((a, "np right"), nums["NOT_PROVEN worlds: right, no firm verdict reached the user"].value, sum(K[a][s] == "right" for s in K[a] if s[0] not in FIRM))
        eq((a, "np wrong"), nums["NOT_PROVEN worlds: wrong firm verdict"].value, sum(K[a][s] == "wrong firm verdict" for s in K[a] if s[0] not in FIRM))
        if a != "T": eq((a, "calls"), nums["model stage: model calls, all runs with an end record"].value, costs[{"U": "k4", "C": "k3b"}[a]])
    def rt(a, c): return sum(K[a][c, r] == "right" for r in (1, 2, 3))
    def passes(a, z, tot, wn, other, never, wo):
        L = {c: rt(a, c) - rt(z, c) for c in FIRM if c not in wo}; A = [c for c in L if L[c] >= 2]
        return sum(L.values()) >= tot and len(A) >= wn and (not other or any(TRUTH[c]["verdict"] != B for c in A)) and not (never and any(v <= -2 for v in L.values()))
    void = len(TRUTH) - len(broken) < 6 or {"case-n1", "case-n2"} <= set(broken)
    ut = passes("U", "T", 8, 3, True, False, []) and passes("U", "T", 8, 3, True, False, broken)
    uc = passes("U", "C", 4, 2, False, True, []) and passes("U", "C", 4, 2, False, True, broken)
    cm = any(k == "missing" for k in K["C"].values())
    want = ["NO CLAIM" if void else "MET" if ut else "NOT MET", "NO CLAIM" if void or cm or pilot is not True else "MET" if uc else "NOT MET"]
    eq("claims", [n.status for n in P.claims()], want); seen.update(zip(("UT", "UC"), want))
    crit = P.criteria(); eq("wrong", crit[0].value, wrongruns)
    openn = {(c, o) for (c, _), x in res.items() for o in x if o in rul and rul[o] is None}
    eq("wrong status", crit[0].status, "NOT MET" if wrongruns else "INCOMPLETE" if openn else "MET")
    eq("fakes", (crit[1].value, crit[1].of, crit[1].status, crit[2].status), (len(acc), 24, "NOT MET" if acc else "INCOMPLETE" if skip else "MET", "MET"))
    eq("traces", (crit[4].value, crit[4].of), (traced, calledn)); eq("interim", P.interim(), {"wrong firm verdicts": wrongruns, "accepted fakes": len(acc), "disputed remedies awaiting a ruling": len(openn)})
    seen["wrongruns>0"] += wrongruns > 0; seen["open"] += bool(openn); seen["broken"] += bool(broken); seen["cm"] += cm
    for a in "TUC":
        nums = {n.name: n for n in P.arm_numbers(a)}
        eq((a, "missing/24"), (nums["all worlds: missing, counted as not right"].value, nums["all worlds: right"].value, nums["all worlds: right"].of), (sum(k == "missing" for k in K[a].values()), sum(k == "right" for k in K[a].values()), 24))
    rep = P.report(closed=True); eq("two tables", len(rep["worlds"]), 1 + bool(broken)); as_text(rep)
    before = P.claims()[0].status, P.claims()[1].status   # remove runs: a claim may be lost, never won
    for s in rng.sample(list(res), 3):
        for arm in rng.choice([("k4",), ("k1", "k4", "k3b"), ("k3b",)]):
            for x in b.p.glob(f"{arm}_{s[0]}_r{s[1]}_*"): shutil.rmtree(x)
        after = [n.status for n in Protocol(b.p, TRUTH, R).claims()]
        eq("removal wins a claim", [i for i in (0, 1) if after[i] == "MET" != before[i]], [])
    if errs: bad += 1; print(seed, errs[:4])
    shutil.rmtree(d)
print("batches", count, "with a difference", bad, dict(seen))
