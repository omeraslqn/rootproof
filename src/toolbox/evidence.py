"""Hypothesis status that belongs to the check it was measured with.

`core.HypothesisLedger` keeps one status per explanation, whatever check was in
use. A check that cannot notice a cure then refutes the right explanation for
good. Here every result is kept with its check and its actions:

* A check counts once it has said "present" on the untouched copy and "absent" in
  some experiment. Until then its results are kept but change no status; from then
  on the earlier ones count too. For this, checks that differ only in the query of a
  request are one form: a page may send another query once a setting is corrected.
  Only "present" is shared that way. "Absent" has to come from the check itself, so
  a blind check stays blind when the same conditions fail on another query.
* Status follows from the results of the check in use. One missed prediction means
  REFUTED for as long as that check is used, also under a new id or new wording.
* A miss measured with another check is no longer a refutation, but it is not
  forgotten: the same experiment has to be repeated with the check in use, which
  costs an experiment. Until then the explanation is OPEN and cannot be proposed.
  That also holds when an arm returns to a check it used before. Only a check that
  itself finds the symptom on the untouched copy can clear such a miss.
* The repeat clears a miss only if the arm made the same prediction again and it
  came true. Predicting the failure it has already seen clears nothing.
* Every explanation implies that its own complete remedy removes the symptom. That
  holds whatever the arm predicted, and also for an explanation registered later: if
  the symptom stayed, that is a miss like any other. And nothing can be proposed until
  the check in use has said absent after exactly its remedy.
* The steps of a remedy may depend on their order. A trial of the same steps in
  another order says nothing about it: neither a miss nor a cure.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import unquote

from core.logic import HypothesisLedger
from core.record import to_json
from core.types import Action, Hypothesis, HypothesisStatus, Proposal, SymptomCheck, Tag

NEVER_PRESENT = (
    "This check did not find the symptom on the untouched copy, so no result measured with it "
    "counts. Correct the check.")
NEVER_ABSENT = (
    "So far this check has only said that the symptom is present. Its results change no "
    "hypothesis until it has said absent in some experiment; then the earlier ones count too. If "
    "a change should have worked, compare check_responses and data_changes with your conditions: "
    "the check may be unable to notice a cure.")
CANNOT_CLEAR = (
    "This check does not find the symptom on the untouched copy. It cannot clear a result that "
    "another check gave against a hypothesis.")


@dataclass(frozen=True)
class _Run:
    experiment: str
    check: str
    actions: tuple[str, ...]
    present: bool
    predicted: dict[Any, bool]  # signature -> whether the arm expected the symptom


@dataclass(frozen=True)
class _Test:
    """One prediction with its result. `own`: implied by the remedy, not written."""

    run: _Run
    expected: bool
    own: bool = False

    @property
    def matched(self) -> bool:
        return self.run.present == self.expected


def _form(check: SymptomCheck) -> str:
    """The check without the queries of its requests."""
    return check_key(replace(check, steps=tuple(
        replace(s, path=s.path.split("?")[0]) for s in check.steps)))


def check_key(check: SymptomCheck) -> str:
    """What a check measures. Its description and the order of its conditions do
    not matter, so rewording those does not make another check."""
    steps = [(s.method, unquote(s.path), s.body) for s in check.steps]
    tests = sorted({json.dumps(to_json(c), sort_keys=True) for c in check.present_when})
    return json.dumps([steps, tests], sort_keys=True)


def _in_order(actions: Sequence[Action]) -> tuple[str, ...]:
    """The steps as they are run: the version change comes last."""
    return tuple(a.signature for a in sorted(actions, key=lambda a: a.tag is Tag.VERSION))


class CheckedLedger(HypothesisLedger):
    def __init__(self) -> None:
        super().__init__()
        self._runs: list[_Run] = []
        self._found_by: set[str] = set()  # forms that said present on the untouched copy
        self._finds: set[str] = set()  # checks that did
        self._absent: set[str] = set()  # checks that said absent in some experiment
        self._current: str | None = None
        self._current_form = ""

    def observe(self, experiment_id: str, present: bool | None,
                check: SymptomCheck | None = None, actions: Sequence[Action] = ()) -> None:
        """Compare with the result. None (no measurement) changes nothing."""
        if experiment_id in self._closed:
            raise ValueError("this experiment already has a result")
        self._closed.add(experiment_id)
        predictions = self._pending.pop(experiment_id, ())
        if present is None:
            return
        if check is None:
            raise ValueError("a result needs the check it was measured with")
        self._current = key = check_key(check)
        self._current_form = _form(check)
        done = _in_order(actions)
        if not present:
            self._absent.add(key)
        elif not done:
            self._found_by.add(self._current_form)
            self._finds.add(key)
        self._runs.append(_Run(experiment_id, key, done, present, {
            self.hypotheses[p.hypothesis_id].signature: p.expects_symptom for p in predictions}))
        self._status = {h.signature: self._judge(h) for h in self.hypotheses.values()}

    @property
    def status(self) -> dict[str, HypothesisStatus]:
        return {i: self._judge(h) for i, h in self.hypotheses.items()}

    @property
    def check_note(self) -> str:
        """What is missing in the check in use, or nothing."""
        if self._current is None:
            return ""
        if missing := self._missing:
            return missing
        return "" if self._current in self._finds else CANNOT_CLEAR

    @property
    def _missing(self) -> str:
        """Why the results of the check in use do not count, or nothing."""
        if self._current_form not in self._found_by:
            return NEVER_PRESENT
        return "" if self._current in self._absent else NEVER_ABSENT

    @property
    def to_test_again(self) -> dict[str, list[str]]:
        """Hypothesis id -> experiments to repeat with the check in use."""
        found = {i: self._outstanding(h) for i, h in self.hypotheses.items()}
        return {i: names for i, names in found.items() if names}

    def _judge(self, hypothesis: Hypothesis) -> HypothesisStatus:
        if self._missing:
            return HypothesisStatus.OPEN
        tests = [t for t in self._tests(hypothesis) if t.run.check == self._current]
        if not all(t.matched for t in tests):
            return HypothesisStatus.REFUTED
        if all(t.own for t in tests) or self._outstanding(hypothesis):
            return HypothesisStatus.OPEN  # nothing it predicted has come true yet
        return HypothesisStatus.SUPPORTED

    def _tests(self, hypothesis: Hypothesis) -> list[_Test]:
        """What the arm predicted, and that its own remedy removes the symptom."""
        found, remedy = [], _in_order(hypothesis.remedy.actions)
        for run in self._runs:
            if sorted(run.actions) == sorted(remedy) and run.actions != remedy:
                continue  # the same steps in another order
            if hypothesis.signature in run.predicted:
                found.append(_Test(run, run.predicted[hypothesis.signature]))
            if run.actions == remedy:
                found.append(_Test(run, False, own=True))
        return found

    def _outstanding(self, hypothesis: Hypothesis) -> list[str]:
        """Experiments that went against it with another check, where the same
        prediction has not come true since with this one."""
        mine = self._tests(hypothesis)
        return list(dict.fromkeys(
            old.run.experiment for i, old in enumerate(mine)
            if not old.matched and old.run.check != self._current
            and not (self._current in self._finds and any(
                new.run.check == self._current and new.run.actions == old.run.actions
                and new.expected == old.expected and new.matched for new in mine[i + 1:]))))

    def _cured(self, hypothesis: Hypothesis) -> bool:
        return any(t.own and t.matched and t.run.check == self._current
                   for t in self._tests(hypothesis))

    def problems(self, proposal: Proposal) -> tuple[str, ...]:
        """Why the recorded evidence does not back a definite proposal. The chosen
        hypothesis needs the check in use; for the rival any test is enough."""
        if not proposal.verdict.definite:
            return ()
        found = []
        for role, hypothesis in (("chosen", proposal.chosen), ("rival", proposal.rival)):
            if hypothesis is None or self.hypotheses.get(hypothesis.id) != hypothesis:
                found.append(f"{role} hypothesis differs from the registered one")
            elif role == "rival":
                if not any(hypothesis.signature in run.predicted for run in self._runs):
                    found.append("rival hypothesis was never tested")
            elif self._judge(hypothesis) is HypothesisStatus.REFUTED:
                found.append("chosen hypothesis was refuted")
            elif self._judge(hypothesis) is HypothesisStatus.OPEN:
                if self._missing and any(run.predicted for run in self._runs):
                    found.append(f"chosen hypothesis has no result that counts. {self._missing}")
                elif again := self._outstanding(hypothesis):
                    found.append("chosen hypothesis failed with another check and must be tested "
                                 f"again with the present one: repeat {', '.join(again)}")
                else:
                    found.append("chosen hypothesis was never tested with the present check")
            elif not self._cured(hypothesis):
                found.append("the present check has not said absent after exactly the remedy of the "
                             "chosen hypothesis: test the complete remedy, with nothing else")
        return tuple(found)
