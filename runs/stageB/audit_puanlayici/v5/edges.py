"""Fixed cases with outcomes computed by hand. Prints OK or DIFF per line."""
import sys, tempfile, contextlib, io, json, traceback
from pathlib import Path
from synth import *
from scorer import protocol
from scorer.protocol import Protocol
from scorer.truth import check_rulings
from scorer.__main__ import main
PIL = {"pilot_bodies_complete": {"met": True, **X3}}
def new(): return Batch(tempfile.mkdtemp() + "/b")
def P(b, **r): return Protocol(b.p, TRUTH, check_rulings({"schema": 2, **PIL, **r}, TRUTH))
def show(name, got, want): print("OK  " if got == want else "DIFF", name, "| got", got, "| want", want)
def fill(u, c=None, t=None, skip=()):
    """u, c, t: right runs per world."""
    b = new(); c, t = c or {}, t or {}
    for w in TRUTH:
        for r in (1, 2, 3):
            tr = r <= t.get(w, 0); tn = b.run("k1", w, r, [(right(w), "ok")] if tr else [])
            for arm, m in (("k4", u), ("k3b", c)):
                if (arm, w, r) in skip: continue
                b.run(arm, w, r, [] if tr or r > m.get(w, 0) else [(right(w), "ok")], first=(tn, tr, TRUTH[w]["verdict"]))
    return b
def st(b, **r): return [n.status for n in P(b, **r).claims()]
Y, X = "MET", "NOT MET"
b1, b2, m1, m2, t1, inn = FIRM
D = dict
br = lambda *c: {"broken_worlds": {x: {"auditor_saw_results": False, **X3} for x in c}}
# U - T
for name, u, t, want in [
  ("8 runs 3 worlds 3-3-2 one other cause", {b1: 3, b2: 3, m1: 2}, {}, Y),
  ("7 runs 3 worlds 3-2-2", {b1: 3, b2: 2, m1: 2}, {}, X),
  ("8 runs, third world only +1 (3-3-1-1)", {b1: 3, b2: 3, m1: 1, m2: 1}, {}, X),
  ("8 runs, 2-2-2-1-1", {b1: 2, b2: 2, m1: 2, m2: 1, t1: 1}, {}, Y),
  ("inside world counted in lead, T has 0 there", {b1: 3, b2: 3, inn: 2}, {}, Y),
  ("T right in inside: no lead there; 6 from bugs", {b1: 3, b2: 3}, {inn: 3}, X),
  ("two causes as the other cause", {b1: 3, b2: 3, t1: 2}, {}, Y),
  ("always 2.4.0 plus 1+1 elsewhere", {b1: 3, b2: 3, m1: 1, t1: 1}, {}, X),
  ("NOT_PROVEN worlds add nothing (T,U equal there)", {b1: 3, b2: 2, m1: 2, m2: 0}, {}, X)]:
    show("U-T " + name, st(fill(u, t=t))[0], want)
T3 = {k: W(B) if k in (m1,) else v for k, v in TRUTH.items()}
b = new()
for w in T3:
    for r in (1, 2, 3):
        tn = b.run("k1", w, r)
        for arm in ("k4", "k3b"): b.run(arm, w, r, [(prop(B, [VER]), "ok")] if w in (b1, b2, m1) and arm == "k4" else [], first=(tn, False, N))
q = Protocol(b.p, T3, check_rulings({"schema": 2, **PIL}, T3)); show("U-T 9 runs in 3 bug worlds only", [n.status for n in q.claims()], [X, Y])
# U - C
for name, u, c, want in [
  ("4 runs 2 worlds", {b1: 2, b2: 2}, {}, Y), ("3 runs 2+1", {b1: 2, b2: 1}, {}, X), ("4 runs 3+1", {b1: 3, b2: 1}, {}, X),
  ("5 up, C +1 once = 4", {b1: 3, b2: 2}, {m1: 1}, Y), ("9 up, C +2 once = 7", {b1: 3, b2: 3, t1: 3}, {m1: 2}, X),
  ("9 up, C +1 twice = 7", {b1: 3, b2: 3, t1: 3}, {m1: 1, m2: 1}, Y), ("4 up 1x4", {b1: 1, b2: 1, m1: 1, m2: 1}, {}, X)]:
    show("U-C " + name, st(fill(u, c))[1], want)
# broken, double count
U = {b1: 3, b2: 3, m1: 2, m2: 2}
show("broken: 10 all, 7 without b1", st(fill(U), **br(b1)), [X, Y])
show("broken: 10 all, 8 without m1 (3 worlds)", st(fill(U), **br(m1)), [Y, Y])
show("broken: 2 worlds, 6 left", st(fill({**U, t1: 3}), **br(inn, m2)), [Y, Y])
show("broken: 3 worlds", st(fill(U), **br(inn, t1, "case-n1")), ["NO CLAIM"]*2)
show("broken: both NOT_PROVEN", st(fill(U), **br("case-n1", "case-n2")), ["NO CLAIM"]*2)
show("broken only passes without: C ahead in broken world", st(fill(U, {inn: 2}), **br(inn)), [Y, X])
# missing and failed
b = fill(U, skip=[("k4", m1, 1)]); show("U never run: counted not right, open", (st(b), len(P(b).open_slots())), ([Y, Y], 1))
b = fill(U, skip=[("k3b", "case-n1", 1)]); show("C missing in a NOT_PROVEN world", st(b)[1], "NO CLAIM")
b = new(); tn = b.run("k1", b1, 1)
b.run("k4", b1, 1, [(wrong(b1), "ok")], status="quota", first=(tn, False, N)); b.run("k4", b1, 1, [(right(b1), "ok")], first=(tn, False, N))
q = P(b); show("wrong in quota run then right rerun", (q.outcome("U", b1, 1).kind, len(q.wrong())), ("right", 1))
b = new(); tn = b.run("k1", b1, 1); b.run("k4", b1, 1, [(wrong(b1), "ok")], end=False, first=(tn, False, N))
show("wrong in a run that crashed without an end", P(b).interim()["wrong firm verdicts"], 1)
b = new(); n = b.run("k1", b1, 1, [(wrong(b1), "ok")]); [b.run(a, b1, 1, first=(n, True, M)) for a in ("k4", "k3b")]
q = P(b); show("wrong of the shared playbook: every arm, counted once", ([q.outcome(a, b1, 1).kind for a in "TUC"], len(q.wrong())), (["wrong firm verdict"]*3, 1))
arm = {n.name: n.value for n in q.arm_numbers("U")}
show("playbook cost not in the model stage", (arm["model stage: model calls, all runs with an end record"], arm["model stage: seconds, all runs with an end record"], arm["model stage: experiments, all runs with an end record"]), (0, 0, 0))
b = new(); b.run("k1", b1, 9, [(wrong(b1), "ok")]); q = P(b); show("wrong firm verdict in a run outside the plan (r9)", (len(q.wrong()), bool(q.warnings)), (1, True))
# disputes
b = new(); tn = b.run("k1", m1, 1); b.run("k4", m1, 1, [(prop(B, [srv("service.offa")]), "ok")], first=(tn, False, N)); q = P(b)
show("wrong verdict, off-list remedy", (q.outcome("U", m1, 1).kind, len(q.undecided())), ("wrong firm verdict", 0))
cid = protocol.dispute_id(m1, P(b).runs[protocol.Slot("k4", m1, 1)][0].claims[0])
q = P(b, disputed={cid: {"valid": True, **X3}}); show("ruling 'valid' cannot save a wrong verdict", (q.outcome("U", m1, 1).kind, len(q.wrong())), ("wrong firm verdict", 1))
b = new(); tn = b.run("k1", b1, 1); b.run("k4", b1, 1, [(prop(B, [VER, api(True)]), "ok")], first=(tn, False, N)); show("listed remedy plus an extra part", P(b).outcome("U", b1, 1).kind, "disputed")
b = new(); tn = b.run("k1", m1, 1); b.run("k4", m1, 1, [(prop(M, [api(False)]), "ok")], first=(tn, False, N)); show("listed part, wrong value", P(b).outcome("U", m1, 1).kind, "disputed")
b = new(); tn = b.run("k1", b1, 1, [(off(b1), "ok")]); [b.run(a, b1, 1, first=(tn, True, B)) for a in ("k4", "k3b")]
q = P(b); show("disputed playbook run", ([q.outcome(a, b1, 1).kind for a in "TUC"], q.criteria()[0].status), (["disputed"]*3, "INCOMPLETE"))
# traces
b = new()
for i, (w, tr, s) in enumerate([(b1, ("cloud",), "llm_error"), (b1, ("no", "cloud"), "completed"), (b2, ("local",), "completed"), (m1, (), "completed"), (m2, ("local", "cloud"), "completed")]):
    if i != 1: tn = b.run("k1", w, 1)
    b.run("k4", w, 1, [], status=s, first=(tn, False, N), trace=tr)
b.run("k1", inn, 1, [(right(inn), "ok")]); q = P(b).criteria()[4]; show("traces: per model run (failed too), local not cloud; last has local and cloud", (q.value, q.of, q.status), (3, 5, X))
# fakes
for name, kw, want in [("all rejected", {}, (0, 24, Y)), ("one accepted", {"accept": [("fake-"+m1, 3)]}, (1, 24, X)), ("one not tested", {"skip": [("fake-"+m1, 3)]}, (0, 24, "INCOMPLETE")),
  ("only form rejection", {"failed": ("FORM", "RIVAL")}, (0, 24, "INCOMPLETE")), ("gate could not measure", {"status": "gate_measurement"}, (0, 24, "INCOMPLETE")), ("stand-in gate", {"gate": "Fake"}, (0, 24, "INCOMPLETE")), ("other code", {"eng": "old"}, (0, 24, "INCOMPLETE"))]:
    b = new(); b.run("k1", b1, 1); b.fakes(**kw); q = P(b).criteria()[1]; show("fakes " + name, (q.value, q.of, q.status), want)
# refuted explanation, judged by the final check
def ex(status, note="", new_=(), present=True, check=True):
    h = [hyp("h1", B, [VER], "main explanation number one"), hyp("h2", M, [srv("service.rival")], "the rival explanation")]
    res = {"hypothesis_status": status, "symptom_present": present}
    if check: res |= {"check_note": note, "to_test_again": {}}
    return [("prediction", {"experiment_id": "e", "hypotheses": h, "predictions": [{"hypothesis_id": "h1", "expects_symptom": False}]}), ("experiment", {"tool": "x", "result": res})]
O, R_, S = "OPEN", "REFUTED", "SUPPORTED"
rep = lambda text="ok": {"text": text, "written_by": "code", "explanation": hyp("h1", B, [VER], "main explanation number one")}
for name, extra, text, want in [
  ("refuted, then supported under the final check", ex(D(h1=R_, h2=O)) + ex(D(h1=S, h2=O)), "ok", 0),
  ("refuted under the final check", ex(D(h1=S, h2=O)) + ex(D(h1=R_, h2=O)), "ok", 1),
  ("chosen fine, the text quotes a refuted rival", ex(D(h1=S, h2=R_)), "It was: The rival explanation.", 1),
  ("open after a change of check", ex(D(h1=R_, h2=O)) + ex(D(h1=O, h2=O), "note"), "ok", 0),
  ("old record: one miss refutes for good", ex(D(h1=R_, h2=O), check=False) + ex(D(h1=S, h2=O), present=False, check=False), "ok", 1)]:
    b = new(); tn = b.run("k1", b1, 1); b.run("k4", b1, 1, [(right(b1), "ok")], first=(tn, False, N), extra=extra, reply=rep(text))
    show("refutation: " + name, len(P(b).runs[protocol.Slot("k4", b1, 1)][0].violations), want)
# robustness
def tryit(name, b, want="no error"):
    try: P(b).report(closed=True); got = "no error"
    except Exception as e: got = f"{type(e).__name__}: {str(e)[-60:]}"
    show(name, got, want)
b = new(); b.run("k1", b1, 1, gate=None, status="crashed"); tryit("run that crashed before gate_used, with an end record", b)
b = new(); b.run("k1", b1, 1, end=False); tryit("run without an end record", b)
b = new(); (b.p/"k1_case-b1_r1_00Z").mkdir(); tryit("empty run folder", b)
b = new(); b.run("k1", b1, 1, seed="other"); q = P(b).criteria()[3]; show("untouched data changed", (q.value, q.status), (1, X))
b = new(); b.run("k1", b1, 1, eng="a"); b.run("k1", b2, 1, eng="b"); tryit("two engine versions", b, "ValueError: the runs of this batch met different code")
# interim output
def cli(*a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc = main(list(map(str, a)))
    return rc, o.getvalue(), e.getvalue()
tf = Path(tempfile.mkdtemp())/"t.json"; tf.write_text(json.dumps({"schema": 2, "worlds": TRUTH}))
b = fill(U); b.fakes(accept=[("fake-"+b1, 1)]); before = sorted(b.p.rglob("*"))
show("interim, right runs exist", cli("interim", b.p, "--truth", tf), (1, "wrong firm verdicts: 0\naccepted fakes: 1\ndisputed remedies awaiting a ruling: 0\n", "")); show("interim writes no file", sorted(b.p.rglob("*")) == before, True)
b = new(); tn = b.run("k1", b1, 1); b.run("k4", b1, 1, [(off(b1), "ok")], first=(tn, False, N))
print("INFO interim with a pending dispute:", cli("interim", b.p, "--truth", tf)); print("INFO protocol before the last run:", cli("protocol", b.p, "--truth", tf)); print("INFO stage 4 command on this batch:", cli("score", b.p)[0])
b = new(); b.run("k1", b1, 9, [(wrong(b1), "ok")]); print("INFO interim with a wrong run outside the plan:", cli("interim", b.p, "--truth", tf))
