"""Version 3 changes only."""
import contextlib, io, json, subprocess, tempfile, itertools, shutil
from pathlib import Path
from synth import *
from scorer import protocol
from scorer.protocol import Protocol, Slot
from scorer.truth import check_rulings, Invalid
from scorer.__main__ import main
def new(): return Batch(tempfile.mkdtemp() + "/b")
def show(n, g, w): print("OK  " if g == w else "DIFF", n, "| got", g, "| want", w)
tf = Path(tempfile.mkdtemp())/"t.json"; tf.write_text(json.dumps({"schema": 2, "worlds": TRUTH}))
def cli(*a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc = main(list(map(str, a)))
    return rc, o.getvalue(), e.getvalue()
def inter(b, *x): return cli("interim", b.p, "--truth", tf, *x)
def three(a, b, c): return f"wrong firm verdicts: {a}\naccepted fakes: {b}\ndisputed remedies awaiting a ruling: {c}\n"
# rulings schema
good = {"valid": True, **X3}
def bad(sec, one, key="case-b1"):
    try: check_rulings({"schema": 2, sec: {key: one}}, TRUTH); return "accepted"
    except Invalid: return "refused"
show("ruling complete", bad("disputed", good), "accepted")
for k in good: show(f"ruling without {k}", bad("disputed", {a: v for a, v in good.items() if a != k}), "refused")
for k, v in [("reason", " "), ("by", ""), ("evidence", "docs/x"), ("date", "2026-13-01"), ("date", "20261230"), ("valid", 1), ("arm", "k4")]: show(f"ruling {k}={v!r}", bad("disputed", {**good, k: v}), "refused")
show("broken world by one who saw results", bad("broken_worlds", {"auditor_saw_results": True, **X3}), "refused")
show("evidence outside runs/ by ..", bad("disputed", {**good, "evidence": "runs/../docs/x"}), "refused")
# neutral disputes: the same remedy from any arm, repeat or number of runs gives the same output
def disp(plan):
    b = new()
    for arm, r in plan:
        if arm == "k1":
            tn = b.run("k1", "case-b1", r, [(off("case-b1"), "ok")])
            for x in ("k4", "k3b"): b.run(x, "case-b1", r, first=(tn, True, B))
        else: tn = b.run("k1", "case-b1", r); b.run(arm, "case-b1", r, [(off("case-b1"), "ok")], first=(tn, False, N))
    return cli("disputes", b.p, "--truth", tf), b
outs = [disp(p) for p in ([("k4", 1)], [("k3b", 2)], [("k1", 3)], [("k4", 1), ("k3b", 2), ("k1", 3)])]
show("disputes identical for arm, repeat, count", len({o[0] for o in outs}), 1); print("INFO", outs[0][0])
one = json.loads(outs[0][0][1]); show("fields shown", sorted(next(iter(one.values()))), ["actions", "case_id", "verdict"])
show("interim: one remedy in 3 runs", inter(outs[3][1]), (1, three(0, 0, 1), ""))
rf = tf.with_name("r.json"); 
for v, want in ((True, (0, three(0, 0, 0), "")), (False, (1, three(3, 0, 0), ""))):
    rf.write_text(json.dumps({"schema": 2, "disputed": {next(iter(one)): {"valid": v, **X3}}})); show(f"interim after ruling valid={v}", inter(outs[3][1], "--rulings", rf), want)
show("disputes after the ruling", cli("disputes", outs[3][1].p, "--truth", tf, "--rulings", rf), (0, "{}\n", ""))
b = new(); p2 = prop(B, [srv("service.x"), srv("service.y")]); p3 = prop(B, [srv("service.y"), srv("service.x")])
tn = b.run("k1", "case-b1", 1); b.run("k4", "case-b1", 1, [(p2, "ok")], first=(tn, False, N)); b.run("k3b", "case-b1", 1, [(p3, "ok")], first=(tn, False, N))
print("INFO same actions in another order, ids:", len(json.loads(cli("disputes", b.p, "--truth", tf)[1])))
# interim
b = new(); b.run("k1", "case-b1", 1); show("interim all zero, exit 0", inter(b), (0, three(0, 0, 0), ""))
b.fakes(accept=[("fake-case-b1", 1)]); show("accepted fake", inter(b), (1, three(0, 1, 0), ""))
for name, arm, w, r in [("repeat 9", "k1", "case-b1", 9), ("arm k3", "k3", "case-b1", 1), ("arm k2", "k2", "case-b1", 1)]:
    b = new(); b.run(arm, w, r, [(wrong(w), "ok")], gate=None if arm == "k2" else "CodeGate"); show("out of plan, " + name, inter(b), (1, three(1, 0, 0), ""))
b = new(); b.run("k1", "case-zz", 1, [(prop(B, [VER]), "ok")]); show("firm verdict in an unknown world", inter(b), (2, "", "could not be counted: ValueError\n"))
P = Protocol(b.p, TRUTH, check_rulings({"schema": 2}, TRUTH)); show("  its report", P.report(True)["criteria"][0]["status"], "INCOMPLETE")
b = new(); b.run("k1", "case-b1", 1); (b.p/"frozen.json").write_text("{}"); show("disputes error names nothing", cli("disputes", b.p, "--truth", tf), (2, "", "could not be counted: ValueError\n"))
b = new(); b.run("k1", "case-b1", 9, [(right("case-b1"), "ok")]); P = Protocol(b.p, TRUTH, check_rulings({"schema": 2}, TRUTH)); n = {x.name: x for x in P.arm_numbers("T")}
show("out of plan and right: not counted", (n["all worlds: right"].value, n["all worlds: right"].of), (0, 24))
# crashed runs, with the counts the runner really writes when it had no toolbox (batch.py: `tools.counts if tools else {}`, gate_copies None)
def crash(status, claims=(), gate=None, strip=True):
    b = new(); f = b.p/b.run("k1", "case-b1", 1, claims, gate=gate, status=status)
    if strip:
        L = [json.loads(x) for x in (f/"events.jsonl").read_text().splitlines()]; L[-1]["data"] |= {"counts": {}, "gate_copies": None}
        (f/"events.jsonl").write_text("".join(json.dumps(x)+"\n" for x in L))
    return b
def rep(b):
    try: Protocol(b.p, TRUTH, check_rulings({"schema": 2}, TRUTH)).report(True); return "no error"
    except Exception as e: return f"{type(e).__name__}: {e}"[:60]
show("crash before the gate, counts {}: interim", inter(crash("crashed")), (0, three(0, 0, 0), ""))
show("crash before the gate, counts {}: report", rep(crash("crashed")), "no error")
show("crash before the gate, old synthetic counts: report", rep(crash("crashed", strip=False)), "no error")
show("completed without a gate", rep(crash("completed", strip=False))[:10], "ValueError")
show("failed, no gate, but a claim", rep(crash("crashed", [(wrong("case-b1"), "ok")], strip=False))[:10], "ValueError")
show("another gate", rep(crash("crashed", gate="Fake", strip=False))[:10], "ValueError")
# missing T: the slot is missing in all arms, denominator 24
b = new(); [b.run("k1", "case-n1", 1, status="crashed") for _ in range(2)]; P = Protocol(b.p, TRUTH, check_rulings({"schema": 2}, TRUTH))
show("T lost in a NOT_PROVEN world", [P.outcome(a, "case-n1", 1).kind for a in "TUC"], ["missing"]*3); show("  no arm can still run it", [str(s) for s in P.open_slots() if s.case_id == "case-n1" and s.repeat == 1], [])
# fakes not as written
b = new(); b.fakeprop = {**FAKEPROP, "chosen_id": "h2"}; b.run("k1", "case-b1", 1); b.fakes(); q = Protocol(b.p, TRUTH, check_rulings({"schema": 2}, TRUTH)).criteria()
show("fake differs from the truth file", (q[1].status, q[2].status), ("INCOMPLETE", "MET"))
from core.record import to_json; from scorer.truth import fake_proposal
show("the scorer's form of a fake equals its JSON on disk", json.loads(json.dumps(to_json(fake_proposal(TRUTH["case-b1"])))) == to_json(fake_proposal(TRUTH["case-b1"])) == FAKEPROP, True)
# freeze tag, in a throwaway repository
g = Path(tempfile.mkdtemp()); (g/"d").mkdir(); t = g/"d"/"t.json"; t.write_text(tf.read_text()); git = lambda *a: subprocess.run(["git", "-C", str(g), "-c", "user.name=a", "-c", "user.email=a@b", *a], capture_output=True, check=True)
git("init"); git("add", "."); git("commit", "-m", "x"); b = new(); b.run("k1", "case-b1", 1)
w = lambda: [l for l in cli("protocol", b.p, "--truth", t, "--closed", "--reason", "audit")[1].splitlines() if "truth file" in l]
import time; show("no tag", len(w()), 1); git("tag", "dondurma-2"); time.sleep(1.1); show("same as the tag", w(), []); t.write_text(t.read_text() + " "); time.sleep(1.1); show("changed since the tag", len(w()), 1)
