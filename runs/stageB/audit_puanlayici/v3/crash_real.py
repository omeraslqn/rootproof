"""A real runner record of a run that ends before it has a gate, then the scorer on it."""
import json, tempfile
from pathlib import Path
from synth import TRUTH, W, B
from runner import run_batch, dummy_arm, Arm
from runner.batch import Settings, load_arm
from runner.__main__ import all_worlds
from scorer.protocol import Protocol
out = Path(tempfile.mkdtemp())/"b"
def no_gate(lab, record): raise RuntimeError("cannot build the gate")
k1 = load_arm("k1"); w = {"case-rbyo": all_worlds()["case-rbyo"]}
try: run_batch({"k1": k1}, w, 1, Settings(out=out, make_gate=no_gate, router=True, all_arms={"k1": k1}), False)
except BaseException as e: print("runner:", type(e).__name__, e)
f = next(out.glob("k1_*")); end = json.loads((f/"events.jsonl").read_text().splitlines()[-1])["data"]
print("end:", {k: end[k] for k in ("status", "reason", "counts", "gate_copies")})
P = Protocol(out, {**TRUTH, "case-rbyo": W(B)}, {"disputed": {}, "broken_worlds": {}, "pilot_bodies_complete": {}}); print("interim", P.interim())
try: P.report(True); print("report: ok")
except Exception as e: print("report:", type(e).__name__, e)
