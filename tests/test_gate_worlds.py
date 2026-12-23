"""The decisive proposals on real copies of all five worlds, one round.

The full matrix is `scripts/verify_gate.py`; this runs its repeated part: the
correct proposals, both shams, the junk remedy and the partial body.
"""

import copy as copying
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

from core import ApiResponse, CheckCode
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from verify_gate import MAKERS, WORLDS, build, run_world  # noqa: E402


@pytest.mark.parametrize("key", list(WORLDS))
def test_decisions_on_real_copies(key, tmp_path):
    rows = run_world(key, 2, tmp_path)  # from round 2 on only the repeated part
    assert rows and [r for r in rows if r["unexpected"]] == []
    assert any(r["accepted"] for r in rows)


class FlakyLab:
    """Real copies whose server "fails" while the probe runs: the first
    `failures` of them that were `wanted`."""

    def __init__(self, lab, wanted, failures):
        self.world, self.refs, self._lab = lab.world, lab.refs, lab
        self.wanted, self.failures = wanted, failures

    @contextmanager
    def fresh_copy(self):
        lab = copying.copy(self._lab)
        lab.world = self.world  # the gate may have shifted the clock
        with lab.fresh_copy() as copy:
            yield FlakyCopy(self, copy)


class FlakyCopy:
    def __init__(self, lab, copy):
        self._lab, self._copy, self._applied, self._fails = lab, copy, [], False

    def apply(self, action):
        self._applied.append(action)
        return self._copy.apply(action)

    def request(self, method, path, body=None):
        if method != "GET" and not self._fails and self._lab.failures > 0:
            if self._lab.wanted(self._applied):
                self._lab.failures -= 1
                self._fails = True
        return ApiResponse(500, {"message": "Internal Server Error"}) if self._fails else (
            self._copy.request(method, path, body))


@pytest.mark.parametrize("key,trial_name", [
    ("W1", "correct: 2.4.0"), ("W2", "correct: move both cards"),
    ("W3", "correct: identifier + 2.4.0"), ("W4", "correct: 2.4.0"),
    ("W5", "correct: profile New York")])
def test_failed_measurements_on_real_copies(key, trial_name):
    """One failure is repeated away; a lasting one stops the verdict, at the
    untouched copy, at each control and at the remedy."""
    with SeededLab(WORLDS[key]) as lab:
        case = build_case(lab)
        trial = next(t for t in MAKERS[key](lab) if t.name == trial_name)
        proposal, _ = build(trial, lab)
        remedy = list(trial.remedy)
        for wanted in ([], ["RESTART"], ["VERSION"], remedy):
            def matches(applied, wanted=wanted):
                return applied == wanted or [a.kind.value for a in applied] == wanted

            once = CodeGate(FlakyLab(lab, matches, 1)).evaluate(case, proposal, None)
            assert once.accepted, (wanted, once.checks)
            always = CodeGate(FlakyLab(lab, matches, 99)).evaluate(case, proposal, None)
            assert [c.code for c in always.checks] == [CheckCode.MEASUREMENT], wanted
