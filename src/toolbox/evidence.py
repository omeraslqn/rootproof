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
* "Absent" shows that a check can notice a cure only if it is more than an echo: an
  action wrote a value and the check reads that same value back (see `echoed`).
  Until such a check has said absent for another reason, a result against a
  hypothesis is inconclusive. It stays OPEN, not REFUTED, and still cannot be
  proposed. An echo also clears no miss of a check that has shown more than that.
* The steps of a remedy may depend on their order. A trial of the same steps in
  another order says nothing about it: neither a miss nor a cure.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import unquote

from core.logic import CheckError, HypothesisLedger, symptom_present
from core.record import to_json
from core.types import (
    Action, ApiResponse, Hypothesis, HypothesisStatus, Proposal, SymptomCheck, Tag,
)

NEVER_PRESENT = (
    "This check did not find the symptom on the untouched copy, so no result measured with it "
    "counts. Correct the check.")
NEVER_ABSENT = (
    "So far this check has only said that the symptom is present. Its results change no "
    "hypothesis until it has said absent in some experiment; then the earlier ones count too. If "
    "a change should have worked, compare check_responses and data_changes with your conditions: "
    "the check may be unable to notice a cure.")
ONLY_ECHO = (
    "So far this check has said absent only where an action had itself written the value that the "
    "check reads. That does not show whether the check follows what the customer sees, so a "
    "result against a hypothesis is inconclusive: the hypothesis stays OPEN.")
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
    echo: bool = False  # absent only because an action wrote the value read


@dataclass(frozen=True)
class _Test:
    """One prediction with its result. `own`: implied by the remedy, not written."""

    run: _Run
    expected: bool
    own: bool = False

    @property
    def matched(self) -> bool:
        return self.run.present == self.expected


def decided_part(check: SymptomCheck, responses: Sequence[ApiResponse]) -> SymptomCheck | None:
    """For a check that cannot be evaluated completely after a change: the conditions
    that can, if one of them is false. "Present" needs all of them, so the symptom is
    then absent, whatever the others would say. A cure may remove the very field that
    another condition reads, such as an error message. None if nothing is decided, or
    if an answer is a refusal: that is not taken for a cure."""
    if not all(200 <= r.status < 300 for r in responses):
        return None
    readable, absent = [], False
    for condition in check.present_when:
        try:
            absent |= not symptom_present(replace(check, present_when=(condition,)), responses)
            readable.append(condition)
        except CheckError:
            pass
    return replace(check, present_when=tuple(readable)) if absent else None


def echoed(check: SymptomCheck, responses: Sequence[ApiResponse], actions: Sequence[Action],
           changes: Sequence[Mapping[str, Any]]) -> bool:
    """Whether a check that said absent only reads back what the actions wrote: with
    the old values in the place of the written ones it would say present. `changes`:
    the user data that the actions changed, as in "data_changes"."""
    wrote = {(k, _text(v)) for a in actions if a.call for k, v in _leaves("", a.call.body)}
    old: dict[tuple[str, str], list[Any]] = {}
    for change in changes:
        name = change["field"].split(".")[-1]
        before = dict(_leaves(name, change["before"]))
        for key, value in _leaves(name, change["after"]):
            if (key, _text(value)) in wrote:
                old.setdefault((key, _text(value)), []).append(before.get(key))

    def put_back(value: Any, turn: int, key: str = "") -> Any:
        if isinstance(value, Mapping):
            return {k: put_back(v, turn, k) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [put_back(v, turn, key) for v in value]
        found = old.get((key, _text(value)))
        return found[turn % len(found)] if found else value

    for turn in range(max(map(len, old.values()), default=0)):
        try:
            if symptom_present(check, [ApiResponse(r.status, put_back(r.body, turn))
                                       for r in responses]):
                return True
        except CheckError:
            pass
    return False


def _leaves(key: str, value: Any) -> Iterator[tuple[str, Any]]:
    """Every single value with the name of its field."""
    if isinstance(value, Mapping):
        for name, item in value.items():
            yield from _leaves(name, item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _leaves(key, item)
    else:
        yield key, value


def _said(present: bool) -> str:
    return "present" if present else "absent"


def _text(value: Any) -> str:
    return json.dumps(value, sort_keys=True)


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
        self._proven: set[str] = set()  # checks where that was no echo
        self._current: str | None = None
        self._current_form = ""

    def observe(self, experiment_id: str, present: bool | None,
                check: SymptomCheck | None = None, actions: Sequence[Action] = (),
                echo: bool = False) -> None:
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
            if not echo:
                self._proven.add(key)
        elif not done:
            self._found_by.add(self._current_form)
            self._finds.add(key)
        self._runs.append(_Run(experiment_id, key, done, present, {
            self.hypotheses[p.hypothesis_id].signature: p.expects_symptom for p in predictions}, echo))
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
        if self._current not in self._proven:
            return ONLY_ECHO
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

    @property
    def refuted_by(self) -> dict[str, str]:
        """Refuted hypothesis id -> the first result that did it, from the arm's own record."""
        return {i: self._against(h)[0] for i, h in self.hypotheses.items()
                if self._judge(h) is HypothesisStatus.REFUTED}

    def _against(self, hypothesis: Hypothesis) -> list[str]:
        """Every missed prediction under the check in use. It belongs to the verdict
        and the remedy, so it is listed for each id that shares them."""
        return list(dict.fromkeys(
            f"{t.run.experiment}: expected {_said(t.expected)}, was {_said(t.run.present)}"
            for t in self._tests(hypothesis)
            if t.run.check == self._current and not t.matched))

    def _judge(self, hypothesis: Hypothesis) -> HypothesisStatus:
        if self._missing:
            return HypothesisStatus.OPEN
        tests = [t for t in self._tests(hypothesis) if t.run.check == self._current]
        if not all(t.matched for t in tests):
            return (HypothesisStatus.REFUTED if self._current in self._proven
                    else HypothesisStatus.OPEN)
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
                and new.expected == old.expected and new.matched
                and not (new.run.echo and old.run.check in self._proven) for new in mine[i + 1:]))))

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
                found.append(f"chosen hypothesis was refuted ({'; '.join(self._against(hypothesis))}). "
                             "With this check, a new id with the same verdict and the same "
                             "steps in the same order is refuted too")
            elif self._judge(hypothesis) is HypothesisStatus.OPEN:
                if self._missing and any(run.predicted for run in self._runs):
                    found.append(f"chosen hypothesis has no result that counts. {self._missing}")
                elif self._current not in self._proven and any(
                        t.run.check == self._current and not t.matched
                        for t in self._tests(hypothesis)):
                    found.append(f"chosen hypothesis has an inconclusive result against it. {ONLY_ECHO}")
                elif again := self._outstanding(hypothesis):
                    found.append("chosen hypothesis failed with another check and must be tested "
                                 f"again with the present one: repeat {', '.join(again)}")
                else:
                    found.append("chosen hypothesis was never tested with the present check")
            elif not self._cured(hypothesis):
                found.append("the present check has not said absent after exactly the remedy of the "
                             "chosen hypothesis: test the complete remedy, with nothing else")
        return tuple(found)
