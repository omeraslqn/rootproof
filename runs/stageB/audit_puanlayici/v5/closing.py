"""The closing rule through the real commands. Batches: synthetic ones, and one by the real runner."""
import contextlib, io, json, os, shutil, sys, tempfile
from pathlib import Path
from synth import *
from scorer.__main__ import main as scorer
from runner.__main__ import main as runner, all_worlds
from runner import run_batch
from runner.batch import Settings, load_arm, Refused, attempts
def call(f, *a):
    o, e = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc = f(list(map(str, a)))
    except SystemExit as x: rc = f"exit {x.code}"
    except Exception as x: rc = f"RAISED {type(x).__name__}: {str(x)[:90]}"
    return rc, o.getvalue(), e.getvalue()
def show(n, g, w): print("OK  " if g == w else "DIFF", n, "| got", g, "| want", w)
d = Path(tempfile.mkdtemp()); tf = d/"t.json"; tf.write_text(json.dumps({"schema": 2, "worlds": TRUTH})); X = ("--truth", tf)
def make(full=True):
    b = Batch(tempfile.mkdtemp() + "/b")
    for w in TRUTH:
        for r in (1, 2, 3):
            if not full and (w, r) == ("case-m2", 3): continue
            tn = b.run("k1", w, r)
            for arm in ("k4", "k3b"): b.run(arm, w, r, [(right(w), "ok")] if arm == "k4" and TRUTH[w]["verdict"] != N else [], first=(tn, False, N))
    b.fakes(); return b
mark = lambda b: (b.p/"closed.json").exists()
# what each command shows on an open, incomplete batch
b = make(False)
for c in (("interim",), ("disputes",), ("protocol",), ("score",)):
    rc, o, e = call(scorer, c[0], b.p, *(() if c[0] == "score" else X)); print("INFO", c[0], rc, repr(o[:160]), repr(e[:160])); show(f"{c[0]} on an open batch: no marker, no scores", (mark(b), (b.p/"scores").exists()), (False, False))
for bad in (("--closed",), ("--reason", "x"), ("--closed", "--reason", " ")): show(f"protocol {bad}", (call(scorer, "protocol", b.p, *X, *bad)[0], mark(b)), ("exit 2", False))
# the marker cannot be written -> nothing is shown
os.chmod(b.p, 0o555); rc, o, e = call(scorer, "protocol", b.p, *X, "--closed", "--reason", "x"); os.chmod(b.p, 0o755); show("folder not writable: nothing shown", (str(rc)[:22], o, mark(b)), ("RAISED PermissionError", "", False))
# the marker stands before the first count
import scorer.protocol as SP
orig, seen = SP.Protocol._table, []
def spy(self, w): seen.append((self.batch/"closed.json").exists()); return orig(self, w)
SP.Protocol._table = spy; rc, o, e = call(scorer, "protocol", b.p, *X, "--closed", "--reason", "out of time"); SP.Protocol._table = orig
show("marker before the first count", (rc, seen[0], json.loads((b.p/"closed.json").read_text())["reason"]), (0, True, "out of time"))
print("INFO claims:"); print("\n".join("   " + l[:420] for l in o.splitlines() if "claim " in l or "root causes" in l and "rest" in l or "Closed at" in l))
for c in ("interim", "disputes"): show(f"{c} after the closing", call(scorer, c, b.p, *X)[0], 0)
show("score after the closing", call(scorer, "score", b.p)[0], 2)
first = (b.p/"closed.json").read_text(); call(scorer, "protocol", b.p, *X, "--closed", "--reason", "other"); show("first closing stands", (b.p/"closed.json").read_text(), first)
tn = b.run("k1", "case-m2", 3); [b.run(a, "case-m2", 3, first=(tn, False, N)) for a in ("k4", "k3b")]
rc, o, e = call(scorer, "protocol", b.p, *X); show("slot filled by hand afterwards", (str(rc)[:17], o), ("RAISED ValueError", ""))
# real runner
A = {n: load_arm(n) for n in ("k1", "k3b", "k4")}; W1 = {"case-rbyo": all_worlds()["case-rbyo"]}; out = d/"real"
T5 = {("case-rbyo" if c == "case-b2" else c): w for c, w in TRUTH.items()}; tr = d/"r.json"; tr.write_text(json.dumps({"schema": 2, "worlds": T5}))
def broken(lab, rec): raise RuntimeError("no gate")
def go(o, retry=False, reps=1, arms=("k1",)):
    say = []
    try: run_batch({a: A[a] for a in arms}, W1, reps, Settings(out=o, make_gate=broken, make_client=lambda *a: None, router=True, all_arms=A, say=say.append), retry); return "ran", len(list(o.glob("k*")))
    except Refused: return "Refused", len(list(o.glob("k*")))
show("open batch runs", go(out), ("ran", 1)); early = d/"early"; shutil.copytree(out, early)
show("close the real batch", call(scorer, "protocol", out, "--truth", tr, "--closed", "--reason", "x")[0], 0)
for n, k in (("run", {}), ("retry", {"retry": True}), ("fill r2, r3", {"reps": 3}), ("model arms", {"arms": ("k1", "k3b", "k4")})): show("closed: " + n, go(out, **k), ("Refused", 1))
late = d/"late"; shutil.copytree(out, late); show("copy of the closed batch", go(late, retry=True, reps=3), ("Refused", 1))
moved = d/"moved"; out.rename(moved); show("closed batch renamed", go(moved, retry=True), ("Refused", 1)); moved.rename(out)
for c in (("plan",), ("probe-k4",)): rc, o, e = call(runner, *c, "--out", out); show(f"runner {c[0]} on a closed batch", (rc, "refused" in e), (1, True))
rc, o, e = call(runner, "run", "--out", out, "--arms", "k1", "--cases", "case-rbyo"); show("runner run command on a closed batch", (rc, "was closed at" in e), (1, True))
print("NOTE copy made before the closing, then run on:", go(early, retry=True, reps=2))
peek = d/"peek"; b = make(False); shutil.copytree(b.p, peek); rc, o, e = call(scorer, "protocol", peek, *X, "--closed", "--reason", "peek"); print("NOTE totals read from a copy:", rc, "| marker in the original:", mark(b))
(out/"closed.json").write_text(""); print("NOTE half-written marker:", end=" ")
try: print(go(out))
except Exception as x: print("runner raises", type(x).__name__, "runs:", len(list(out.glob("k*"))))
