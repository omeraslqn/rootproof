"""Real runner records of runs that broke before the gate (k1, then k4 and k3b), through every command."""
import contextlib, io, json, tempfile
from pathlib import Path
from synth import TRUTH, W, B, N, X3
from runner import run_batch
from runner.batch import Settings, load_arm
from runner.__main__ import all_worlds
from scorer.__main__ import main
from scorer.fakes import run_fakes
from scorer.truth import check_rulings, Invalid
T = {("case-rbyo" if c == "case-b2" else c): w for c, w in TRUTH.items()}
d = Path(tempfile.mkdtemp()); out = d/"b"; tf = d/"t.json"; tf.write_text(json.dumps({"schema": 2, "worlds": T}))
def broken(lab, record): raise RuntimeError("cannot build the gate")
A = {n: load_arm(n) for n in ("k1", "k3b", "k4")}; w = {"case-rbyo": all_worlds()["case-rbyo"]}
S = lambda gate: Settings(out=out, make_gate=gate, make_client=lambda *a: None, router=True, all_arms=A)
def go(arms, gate, retry=False):
    try: run_batch({a: A[a] for a in arms}, w, 1, S(gate), retry)
    except BaseException as e: print("runner stopped:", type(e).__name__, e)
def cli(*a):
    o, e = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc = main(list(map(str, a)))
    except Exception as x: rc = f"RAISED {type(x).__name__}: {x}"
    return rc, o.getvalue(), e.getvalue()
def all_commands(tag):
    print("==", tag)
    for f in sorted(out.glob("k*")):
        end = json.loads((f/"events.jsonl").read_text().splitlines()[-1])["data"]; print("  record", f.name[:18], end.get("status"), end.get("counts"), end.get("llm"))
    for c in ("interim", "disputes"): print(" ", c, cli(c, out, "--truth", tf))
    rc, o, e = cli("protocol", out, "--truth", tf, "--closed", "--reason", "audit"); print("  protocol", rc, e)
    print("\n".join("    " + l for l in o.splitlines() if any(k in l for k in ("all runs with an end", "unknown", "before it had", "infrastructure ended"))))
go(["k1"], broken); all_commands("k1 broke before the gate")
class NoGate:  # a gate that never accepts, so the playbook hands over
    def __init__(s): pass
    def evaluate(s, *a):
        from core import GateResult, GateCheck, CheckCode
        return GateResult(a[1].verdict, (GateCheck(CheckCode.GOAL, False),))
NoGate.__name__ = "CodeGate"  # STAND-IN, only so that the scorer reads the batch
go(["k1"], lambda l, r: NoGate(), True); go(["k4", "k3b"], broken); all_commands("k1 repeated and handed over; k4 and k3b broke before the gate")
try: run_fakes(out, all_worlds(), broken)
except RuntimeError as e: print("fakes stopped:", e)
print("fake folders:", [(f.name[:14], (f/"events.jsonl").stat().st_size) for f in (out/"fakes").iterdir()]); all_commands("a fake try that broke before the gate")
for ev in ("runs/x", "runs/../docs/x", "runs/a/../../docs", "runs/", "runs//x", "docs/x", "/runs/x", "runs/./x", "runs/..", " runs/x", "runs"):
    try: check_rulings({"schema": 2, "disputed": {"i": {"valid": True, **X3, "evidence": ev}}}, T); g = "accepted"
    except Invalid: g = "refused"
    print("OK  " if g == ("accepted" if ev == "runs/x" else "refused") else "NOTE", "evidence", repr(ev), g)
