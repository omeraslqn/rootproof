"""The two worlds without a recorded accept: the actions of the truth file under the right verdict."""
import json, sys
T = sys.argv[1]; sys.path[:0] = [T + "/src"]
from dataclasses import replace
from pathlib import Path
from core.types import Verdict, Action, Hypothesis, Proposal, Remedy
from gate import CodeGate
from scorer.truth import fake_proposal, load_truth
from toolbox.case import build_case
from toolbox.lab import SeededLab
from worlds.heldout import ALL
TR = load_truth(Path(T + "/src/scorer/heldout_truth.json"))
for c in ("case-abzg", "case-jfwk"):
    p = fake_proposal(TR[c])
    with SeededLab(ALL[c]) as lab:
        g = CodeGate(lab, None, workers=2); r = g.evaluate(build_case(lab), p, None)
        print(c, "right verdict:", p.verdict.value == TR[c]["verdict"], "accepted", r.accepted, [k.code.value for k in r.checks if not k.passed], g.copies, "copies")
