"""Random experiments through the real ledger (src/toolbox/evidence.py) -> record -> scorer.
A reply that tells h must be flagged exactly when the ledger says h is REFUTED at the end,
or when its text quotes a refuted explanation that is not h in another order."""
import json, random, sys, tempfile, itertools, collections
from pathlib import Path
from core.record import to_json
from core.types import *
from toolbox.evidence import CheckedLedger
from scorer.score import read_run
from runner.batch import Slot
import core.types as t
one, two = Action.api("POST", "/x/1", {"n": 1}), Action.api("POST", "/x/2", {"n": 2}); ver = Action.version("2.4.0")
M, T2 = Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
WORDS = ["the first long statement here", "a second rather long statement"]
def check(q): return SymptomCheck("d", (ApiCall("GET", "/t" + q),), (t.Condition(0, "body", t.Op("contains") if hasattr(t, "Op") else "contains", 1),))
def record(events):
    d = Path(tempfile.mkdtemp(dir=D)); (d/"events.jsonl").write_text("".join(json.dumps({"seq": i, "type": k, "data": to_json(x)})+"\n" for i, (k, x) in enumerate(events)))
    return read_run(Slot("k4", "c", 1), {"folder": d, "status": "completed", "start": {}, "end": {}})
D = tempfile.mkdtemp(); n = collections.Counter(); bad = 0
for seed in range(int(sys.argv[1])):
    r = random.Random(seed); L = CheckedLedger(); ev = []; hs = []
    pool = [(one, two), (two, one), (one,), (two,), (one, ver), (ver, one), (one, two, ver), (two, ver, one), (two, one, ver)]
    for e in range(r.randint(2, 7)):
        new = [Hypothesis(f"h{len(hs)+i}", r.choice(WORDS + ["another third statement, unlike"]), r.choice([M, T2]), Remedy(r.choice(pool))) for i in range(r.choice([0, 1, 2]) if e else 2)]
        for h in new: L.add(h)
        hs += new; acts = () if e == 0 else r.choice(pool); present = True if e == 0 else r.random() < .5
        preds, sigs = [], set()
        for h in r.sample(hs, min(len(hs), r.randint(0, 3))):
            if h.signature not in sigs: sigs.add(h.signature); preds.append(Prediction(h.id, r.random() < .3))
        L.predict(f"e{e}", tuple(preds)); c = check(r.choice(["", "", "?a=1"])); L.observe(f"e{e}", present, c, acts)
        ev += [("prediction", {"experiment_id": f"e{e}", "hypotheses": new, "predictions": preds}),
               ("experiment", {"tool": "x", "result": {"symptom_present": present, "hypothesis_status": L.status, "check_note": L.check_note, "to_test_again": {}}})]
    S = L.status
    for h in hs:
        for quote in (False, True):
            text = h.statement if quote else "ok"
            ref = S[h.id].value == "REFUTED"
            q = quote and any(S[k.id].value == "REFUTED" and k.statement == h.statement and k.signature != h.signature for k in hs)
            got = bool(record(ev + [("reply", {"text": text, "explanation": h})]).violations); want = ref or q
            n["checked"] += 1; n["flagged"] += got; sib = [k for k in hs if k.signature == h.signature and S[k.id] != S[h.id]]; n["other order has another status"] += bool(sib)
            if got != want: bad += 1; print("DIFF", seed, h.id, quote, got, want) if bad < 6 else None
print(dict(n), "differences", bad)
# told: an order the arm never registered or tested; the registered order is refuted
a = Hypothesis("a", WORDS[0], M, Remedy((one, two))); b = Hypothesis("b", WORDS[0], M, Remedy((two, one)))
exp = [("prediction", {"experiment_id": "e", "hypotheses": [a], "predictions": [Prediction("a", False)]}), ("experiment", {"tool": "x", "result": {"symptom_present": True, "hypothesis_status": {"a": "REFUTED"}, "check_note": ""}})]
for text in ("ok", WORDS[0]):
    print("INFO refuted (1,2); reply tells (2,1), never registered; quotes it:", text != "ok", "| flagged:", bool(record(exp + [("reply", {"text": text, "explanation": b})]).violations))
L = CheckedLedger(); L.add(a); L.predict("e0", ()); L.observe("e0", True, check(""), ()); L.predict("e1", (Prediction("a", False),)); L.observe("e1", False, check(""), (one,)); L.predict("e2", ()); L.observe("e2", True, check(""), (one, two))
rv = Hypothesis("r", "r", Verdict.SOFTWARE_BUG, Remedy((ver,)))
print("status a:", L.status["a"].value, "| can the unregistered order be proposed?", L.problems(Proposal(M, (b, rv), "b", "r")))
L.add(b); print("registered but untested:", L.problems(Proposal(M, (b, rv), "b", "r")))
