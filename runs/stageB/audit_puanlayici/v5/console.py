"""Can the right totals be derived from what `runner run` prints, before any closing? Real runner, k1 and gate; old world."""
import contextlib, io, json, tempfile
from pathlib import Path
from synth import TRUTH, X3
from runner import run_batch
from runner.batch import Settings, load_arm
from runner.__main__ import all_worlds
from gate import CodeGate
from scorer.protocol import Protocol
from scorer.truth import check_rulings
A = {n: load_arm(n) for n in ("k1", "k3b", "k4")}; out = Path(tempfile.mkdtemp())/"b"; said = []
run_batch(A, {"case-rbyo": all_worlds()["case-rbyo"]}, 1, Settings(out=out, make_gate=lambda l, r: CodeGate(l, r, workers=3), make_client=lambda *a: None, router=True, all_arms=A, say=said.append))
T5 = {("case-rbyo" if c == "case-b2" else c): w for c, w in TRUTH.items()}; S = Protocol(out, T5, check_rulings({"schema": 2}, T5))
print("printed by the runner:"); [print("  ", s.replace(str(out), "OUT")) for s in said]
print("interim:", S.interim(), "| marker:", (out/"closed.json").exists())
guess = {a: sum(s.startswith(a + "_") and any(v in s for v in ("SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES")) for s in said) for a in A}
print("definite verdicts printed:", guess, "| right per arm by the scorer:", {a: S.right_by_world(a, ["case-rbyo"])["case-rbyo"] for a in "TCU"})
