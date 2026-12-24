"""Hypothesis status that belongs to the check it was measured with.

`core.HypothesisLedger` keeps one status per explanation, whatever check was in
use. A check that cannot notice a cure then refutes the right explanation for
good. Here every result is kept with its check and its actions:

* A check counts once it has said "present" on the untouched copy and "absent" in
  some experiment. Until then its results are kept but change no status; from then
  on the earlier ones count too. For this, checks that differ only in the query of a
  request are one form: a page may send another query once a setting is corrected, and
  the same conditions were then seen to say both.
* Status follows from the results of the check in use. One missed prediction means
  REFUTED for as long as that check is used, also under a new id or new wording.
* A miss measured with another check is no longer a refutation, but it is not
  forgotten: the same experiment has to be repeated with the check in use, which
  costs an experiment. Until then the explanation is OPEN and cannot be proposed.
  That also holds when an arm returns to a check it used before. Only a check that
  itself finds the symptom on the untouched copy can clear such a miss.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import unquote

from core.logic import HypothesisLedger
from core.record import to_json
from core.types import Action, HypothesisStatus, Proposal, SymptomCheck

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
class _Entry:
    experiment: str
    check: str
    actions: tuple[str, ...]
    signature: Any
    matched: bool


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


class CheckedLedger(HypothesisLedger):
    def __init__(self) -> None:
        super().__init__()
        self._entries: list[_Entry] = []
        self._said: dict[str, set[str]] = {}  # per form
        self._finds: set[str] = set()  # checks that said present on the untouched copy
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
        said = self._said.setdefault(self._current_form, set())
        done = tuple(a.signature for a in actions)
        if not present:
            said.add("absent")
        elif not done:
            said.add("present")
            self._finds.add(key)
        self._entries += [
            _Entry(experiment_id, key, done, self.hypotheses[p.hypothesis_id].signature,
                   p.expects_symptom == present) for p in predictions]
        self._status = {s: self._judge(s) for s in self._status}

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
        said = self._said.get(self._current_form, set())
        return NEVER_PRESENT if "present" not in said else "" if "absent" in said else NEVER_ABSENT

    @property
    def to_test_again(self) -> dict[str, list[str]]:
        """Hypothesis id -> experiments to repeat with the check in use."""
        found = {i: self._outstanding(h.signature) for i, h in self.hypotheses.items()}
        return {i: names for i, names in found.items() if names}

    def _judge(self, signature: Any) -> HypothesisStatus:
        if self._missing:
            return HypothesisStatus.OPEN
        results = [e.matched for e in self._entries
                   if e.signature == signature and e.check == self._current]
        if not all(results):
            return HypothesisStatus.REFUTED
        if not results or self._outstanding(signature):
            return HypothesisStatus.OPEN
        return HypothesisStatus.SUPPORTED

    def _outstanding(self, signature: Any) -> list[str]:
        """Experiments that went against it with another check and were not
        repeated since with this one."""
        mine = [e for e in self._entries if e.signature == signature]
        return [old.experiment for i, old in enumerate(mine)
                if not old.matched and old.check != self._current
                and not (self._current in self._finds and any(
                    new.check == self._current and new.actions == old.actions
                    for new in mine[i + 1:]))]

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
                if not any(e.signature == hypothesis.signature for e in self._entries):
                    found.append("rival hypothesis was never tested")
            elif self._status[hypothesis.signature] is HypothesisStatus.REFUTED:
                found.append("chosen hypothesis was refuted")
            elif self._status[hypothesis.signature] is HypothesisStatus.OPEN:
                if self._missing and self._entries:
                    found.append(f"chosen hypothesis has no result that counts. {self._missing}")
                elif again := self._outstanding(hypothesis.signature):
                    found.append("chosen hypothesis failed with another check and must be tested "
                                 f"again with the present one: repeat {', '.join(again)}")
                else:
                    found.append("chosen hypothesis was never tested with the present check")
        return tuple(found)
