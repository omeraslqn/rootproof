"""K1 on the five known worlds with the present tools and the real gate, through the
router. The model stage is a stand-in that must never start. Reads no .env."""
from pathlib import Path

from gate import CodeGate
from runner import Arm, run_batch
from runner.__main__ import all_worlds
from runner.batch import Settings, load_arm

OLD = ("case-qvte", "case-hzmo", "case-wkdu", "case-rbyo", "case-nfgi")


def never(case, tools, llm):
    raise AssertionError("the model stage started")


out = Path("/Users/user/devpost/runs/stageB/audit_kollar/re3/k1_check")
arms = {"k1": load_arm("k1"), "k4": Arm("k4", never, {}, "stand-in")}
settings = Settings(out, lambda lab, record: CodeGate(lab, record, workers=3), all_arms=arms, router=True)
run_batch(arms, {c: all_worlds()[c] for c in OLD}, 1, settings)
