"""Decide a proposal from the gate's own measurements on fresh copies.

The gate uses only the proposed verdict, the two remedies, the ledger status
and what `World.dump`, `World.probe` and `World.recurs` measure. It never looks
at the case label, the complaint, the hypotheses' wording or the draft reply.
Rules: docs/TASARIM.md, section 5.
"""

from __future__ import annotations

import copy as copying
import hashlib
import json
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from email.utils import parsedate_to_datetime
from typing import Any

from core.compare import (
    ABSENT, content_changes, declares, diff, field_name, group_parts, is_derived, needed_actions,
    succeeded, unchanged, undeclared_changes, with_field,
)
from core.logic import CheckError, HypothesisLedger, symptom_present
from core.record import RunRecord, to_json
from core.types import (
    Action, ActionKind, ApiResponse, Case, CheckCode, Durability, GateCheck, GateResult,
    ProbeResult, Proposal, Remedy, RivalOutcome, SymptomCheck, Tag, Verdict,
)
from core.world import Copy, Lab

REPEATS = 3  # every repeat must agree; there is no majority vote
CLOCK_TOLERANCE_S = 600
ATTEMPTS = 2  # a failed measurement is repeated once on another fresh copy

Actions = tuple[Action, ...]
Dump = Mapping[str, Any]


@dataclass(frozen=True)
class _Observation:
    """One fresh copy. When an action failed, nothing else was measured: a
    failed action proves nothing and refutes nothing.

    `refused`: the actions succeeded, but then the application itself refused,
    twice, what the measurement needs (an archived project, for example). That
    is a result about the remedy, though never "the symptom is gone".
    """

    failed: frozenset[int]  # positions of the actions that did not succeed
    before: Dump | None = None
    configured: Dump | None = None  # after the config actions
    after: Dump | None = None  # after a version change or restart too
    probe: ProbeResult | None = None
    refused: str = ""
    responses: tuple[ApiResponse | None, ...] = ()  # one per action

    @property
    def valid(self) -> bool:
        return self.probe is not None

    @property
    def symptom(self) -> bool:
        return self.valid and self.probe.symptom_present

    @property
    def cured(self) -> bool:
        """The symptom is gone and the customer reaches the goal."""
        return self.valid and not self.probe.symptom_present and self.probe.goal_achieved

    def __str__(self) -> str:
        if self.failed:
            return f"failed actions {sorted(self.failed)}"
        if not self.valid:
            return f"refused: {self.refused}"
        p = self.probe
        return (f"symptom={p.symptom_present} goal={p.goal_achieved} "
                f"rule={p.rule_intact} healthy={p.healthy_ok}")


Trial = list[_Observation]


class MeasurementFailed(Exception):
    """A copy could not be measured, twice. Nothing may be concluded."""


class _Watched:
    """A copy that notices when the application stops answering properly, also
    if the code that measures it takes the answer for an observation."""

    def __init__(self, copy: Copy) -> None:
        self._copy = copy
        self.trouble = ""
        self.refusal = ""  # the latest answer, if it was a lasting kind of "no"
        self.date = ""

    def request(self, method: str, path: str, body: Any = None) -> Any:
        try:
            reply = self._copy.request(method, path, body)
        except Exception as error:
            self.trouble = self.trouble or f"{type(error).__name__}: {error}"
            raise
        self.trouble = self.trouble or _broken(reply)
        no = 400 <= reply.status < 500 and reply.status not in (401, 408, 429)
        self.refusal = f"{method} {path} -> HTTP {reply.status}" if no else ""
        headers = getattr(reply, "headers", None) or {}
        self.date = next((v for k, v in headers.items() if k.lower() == "date"), "")
        return reply

    def apply(self, action: Action) -> ApiResponse | None:
        reply = _plain(self._copy.apply(action))
        if action.call is not None:  # a setting that stops the server is an answer
            self.trouble = self.trouble or _broken(reply)
        return reply


def _broken(reply: Any) -> str:
    if reply is not None and reply.status >= 500:
        return f"HTTP {reply.status}"
    if reply is not None and reply.status < 300 and reply.body and isinstance(reply.body, str):
        return "the response is not JSON"
    return ""


class CodeGate:
    """Implements `core.world.Gate` for one lab. Untouched, restarted and
    upgraded copies are measured once and reused by a second proposal.

    workers: how many copies may run at the same time. `lab.fresh_copy` must
        then be safe to call from several threads.
    copies: how many copies the gate has started so far.
    """

    def __init__(self, lab: Lab, record: RunRecord | None = None, workers: int = 4) -> None:
        self.copies = 0
        self._lab = lab
        self._record = record
        self._workers = workers
        self._pool: ThreadPoolExecutor
        self._lock = threading.Lock()
        self._controls: dict[str, list[Future[_Observation]]] = {}
        self._trials: dict[str, list[Future[_Observation]]] = {}
        self._dumps: set[str] = set()

    def evaluate(
        self, case: Case, proposal: Proposal, ledger: HypothesisLedger | None
    ) -> GateResult:
        """If a copy cannot be measured, the result has the single failed check
        MEASUREMENT: neither the proposal nor any control was judged."""
        started, copies = time.monotonic(), self.copies
        self._log("gate_start", {
            "proposal": proposal, "hypothesis_status": ledger and ledger.status})
        self._trials = dict(self._controls)
        try:
            with ThreadPoolExecutor(self._workers) as self._pool:
                result = self._evaluate(case, proposal, ledger)
        except MeasurementFailed as error:
            self._controls = {}
            result = GateResult(
                proposal.verdict, (GateCheck(CheckCode.MEASUREMENT, False, str(error)),))
        self._log("gate_result", {
            "accepted": result.accepted, "result": result, "copies": self.copies - copies,
            "seconds": round(time.monotonic() - started, 2)})
        return result

    def _evaluate(
        self, case: Case, proposal: Proposal, ledger: HypothesisLedger | None
    ) -> GateResult:
        verdict = proposal.verdict
        if not verdict.definite:
            return GateResult(verdict, ())
        checks: list[GateCheck] = []

        def check(code: CheckCode, passed: bool, detail: Any = "") -> None:
            text = " | ".join(map(str, detail)) if isinstance(detail, list) else str(detail)
            checks.append(GateCheck(code, passed, text))

        gaps = proposal.problems(case)
        check(CheckCode.FORM, not gaps, list(gaps))
        if not gaps and ledger is not None:
            gaps = ledger.problems(proposal)
            check(CheckCode.HYPOTHESIS, not gaps, list(gaps))
        if gaps:
            return GateResult(verdict, tuple(checks))

        (other,) = (v for v in case.available_versions if v != case.installed_version)
        restart, newer = (Action.restart(),), (Action.version(other),)
        remedy, rival = (
            _ordered(h.remedy.actions) for h in (proposal.chosen, proposal.rival))
        for name, actions in (("baseline", ()), ("restart", restart), ("version", newer)):
            self._controls[_key(actions)] = self._start(name, actions, REPEATS)
        for name, actions in (("remedy", remedy), ("rival", rival)):
            self._start(name, actions, REPEATS)
        if proposal.symptom_check:
            self._compare_arm_check(proposal.symptom_check, remedy)

        # First everything an arm may be told: is the remedy enough, and clean?
        # None of it depends on the proposed verdict or on a verdict control.
        baseline = self._trial("baseline", ())
        check(CheckCode.SYMPTOM_BEFORE,
              all(o.symptom and o.probe.healthy_ok for o in baseline), baseline)
        rivals = self._trial("rival", rival)
        changes_server = _changes_server(rival, case)
        # A rival after which the application refuses to be measured proves nothing.
        check(CheckCode.RIVAL,
              all(o.valid and (changes_server or o.before != o.after) for o in rivals), rivals)
        treated = self._trial("remedy", remedy)
        check(CheckCode.ACTIONS, all(not o.failed for o in treated), treated)
        result = GateResult(verdict, tuple(checks))
        if any(o.failed for o in treated):
            return result  # nothing was measured that the other checks could use

        upgraded = self._trial("version", newer)
        outcome = self._rival_outcome(verdict, rival, rivals)
        result = replace(
            result, rival_outcome=outcome,
            migration_effect=diff(upgraded[0].configured, upgraded[0].after),
            remedy_changes=diff(treated[0].before, treated[0].after))
        check(CheckCode.GOAL, all(o.valid and o.probe.goal_achieved for o in treated), treated)
        if not all(o.valid for o in treated):
            damage = {k for o in treated for k in self._damage(o, remedy)}
            check(CheckCode.DATA, not damage, sorted(damage)[:20])
            return replace(result, checks=tuple(checks), changed_fields=_names(damage))
        check(CheckCode.SYMPTOM_AFTER, all(not o.symptom for o in treated), treated)

        works = all(o.cured for o in treated)
        later: Trial = []
        if works and (times := self._lab.world.other_clocks):
            at = {t: self._start("remedy", remedy, REPEATS, clock=t) for t in times}
            seen = [(t, f.result()) for t, futures in at.items() for f in futures]
            check(CheckCode.OTHER_TIMES,
                  all(o.cured and o.probe.healthy_ok for _, o in seen),
                  [f"{t}: {o}" for t, o in seen])
            later = [o for _, o in seen if o.valid]
        needed, extra = remedy, ()
        if works:
            needed = needed_actions(Remedy(remedy), self._failing, self._cures)
            extra = _without(remedy, needed)
        # Without its extra steps the remedy must be just as clean.
        core = self._trial("needed", needed)
        both = [(o, remedy) for o in treated + later] + [(o, needed) for o in core]
        rule_intact = all(o.probe.rule_intact for o, _ in both)
        check(CheckCode.HEALTHY, all(o.probe.healthy_ok for o in treated + core), treated)
        damage = {k for o, actions in both for k in self._damage(o, actions)}
        check(CheckCode.DATA, not damage, sorted(damage)[:20])

        useless, unneeded, replaceable = [], set(), [needed]
        if works:  # otherwise GOAL or SYMPTOM_AFTER has failed: nothing can be "needed"
            migrated = set.intersection(*(set(diff(o.configured, o.after)) for o in upgraded))
            for action in extra:
                swapped = self._swapped(remedy, needed, action)
                if swapped is None:
                    useless.append(action)
                    break  # one is enough to reject
                replaceable.append(swapped)
            if not useless:
                unneeded = self._unneeded_changes(remedy, replaceable, migrated) - damage
            check(CheckCode.MINIMAL, not useless and not unneeded,
                  [a.signature for a in useless] + sorted(unneeded))

        # From here on the controls that decide between verdicts. An arm only
        # hears VERDICT, and only if nothing above has failed.
        check(CheckCode.RULE, rule_intact, treated)
        restarted = self._trial("restart", restart)
        check(CheckCode.RESTART_ONLY, all(o.symptom for o in restarted), restarted)
        if verdict is Verdict.SOFTWARE_BUG:
            gone = all(o.valid and not o.symptom for o in upgraded)
            check(CheckCode.VERSION_ONLY, gone, upgraded)
        else:
            check(CheckCode.VERSION_ONLY, all(o.symptom for o in upgraded), upgraded)
        parts = group_parts(Remedy(needed), self._runs)
        self._log("gate_parts", {"needed": needed, "parts": parts})
        if verdict is Verdict.TWO_CAUSES:
            check(CheckCode.PARTS, len(parts) == 2, f"{len(parts)} parts")
            check(CheckCode.EACH_PART_ALONE,
                  all(self._every("part", part, lambda o: o.symptom) for part in parts))
            check(CheckCode.RIVAL_SUFFICIENT,
                  outcome is not None and self._rival_is_not_enough(rival, outcome),
                  outcome and outcome.value)
        else:
            only = Tag.VERSION if verdict is Verdict.SOFTWARE_BUG else Tag.CONFIG
            tags = [{a.tag for a in part} for part in parts]
            check(CheckCode.PARTS, tags == [{only}], f"{len(parts)} parts")

        if works and verdict is not Verdict.SOFTWARE_BUG:
            wrong = self._not_corrected(remedy, treated, case)
            # Steps that can replace each other: one such choice must be right in
            # every part. Where the whole remedy ends was judged above.
            choices = []
            for option in replaceable:
                option_parts = parts if option == needed else group_parts(
                    Remedy(option), self._runs)
                choices.append([k for part in option_parts for k in self._not_corrected(
                    part, self._trial("part", part), case)])
                if not choices[-1]:
                    break
            wrong += min(choices, key=len)
            check(CheckCode.FACTS, not wrong, wrong[:20])

        result = replace(result, checks=tuple(checks), spare_actions=extra,
                         changed_fields=_names(damage), unneeded_fields=_names(unneeded))
        if result.accepted and self._lab.world.recurs:
            result = self._with_durability(result, remedy, parts, newer)
        return result

    # --- rules ------------------------------------------------------------

    def _damage(self, o: _Observation, actions: Actions) -> set[str]:
        """Changed customer content, and settings changed without being named."""
        is_content = self._lab.world.is_content
        return {
            *content_changes(o.before, o.configured, is_content),
            *content_changes(o.before, o.after, is_content),
            *undeclared_changes(o.before, o.configured, actions, o.responses),
        }

    def _clean_cure(self, o: _Observation, actions: Actions) -> bool:
        return (o.cured and o.probe.rule_intact and o.probe.healthy_ok
                and not self._damage(o, actions))

    def _swapped(self, remedy: Actions, needed: Actions, extra: Action) -> Actions | None:
        """The needed steps with one of them replaced by `extra`, if that is a
        clean cure without any superfluous step. Then the extra step is just
        another way to do the same thing."""
        for i in range(len(needed)):
            rest = needed[:i] + needed[i + 1 :]
            left = _without(remedy, (*rest, extra))
            option = _without(remedy, left)
            if self._every("swapped", option, lambda o: self._clean_cure(o, option)):
                if needed_actions(Remedy(option), self._failing, self._cures) == option:
                    return option
        return None

    def _unneeded_changes(
        self, remedy: Actions, options: list[Actions], migrated: set[str]
    ) -> set[str]:
        """Changed fields that no trial shows to be needed. An API that wants
        whole objects back names every field, so being named in a request does
        not make a change necessary. Whatever cannot be traced counts as
        unneeded. `options` are the needed steps and their replacements."""
        traced: set[str] = set()
        unneeded: set[str] = set()
        for actions in options:
            changes = self._changes(actions, migrated)
            traced |= changes.keys()
            created = {k for k, change in changes.items() if change[0] is ABSENT}
            if created:
                unneeded |= created & self._beyond_bare_creation(actions)
            trials = {}
            for key in changes.keys() - created:
                trials[key] = with_field(actions, key, changes[key][0])
                self._start("without_change", trials[key], 1)
            unneeded |= {key for key, option in trials.items()
                         if not self._shown_needed(key, option, key in migrated)}
        return unneeded | (self._changes(remedy, migrated).keys() - traced)

    def _changes(self, actions: Actions, migrated: set[str]) -> dict[str, list[Any]]:
        """Every difference on any copy, except what views display and what the
        version change alone does as well."""
        found: dict[str, list[Any]] = {}
        moves = any(a.tag is Tag.VERSION for a in actions)
        for o in self._trial("needed", actions):
            late = {k: [o.before.get(k, ABSENT), change[1]]
                    for k, change in diff(o.configured, o.after).items()
                    if not (moves and k in migrated)}
            found = {**late, **diff(o.before, o.configured), **found}
        return {k: change for k, change in found.items() if not is_derived(k)}

    def _shown_needed(self, key: str, option: Actions, migrated: bool) -> bool:
        """With the field measurably back at its original value, and nothing
        else wrong, the remedy no longer works."""
        def fails(o: _Observation) -> bool:
            if not o.valid:
                return False
            ends = [o.configured] if migrated else [o.configured, o.after]
            back = all(unchanged(o.before, d, key) for d in ends)
            return back and not (o.cured and o.probe.rule_intact and o.probe.healthy_ok)

        return self._every("without_change", option, fails)

    def _beyond_bare_creation(self, actions: Actions) -> set[str]:
        """What differs once every request field that the remedy can do without
        is left out of the steps. A new object has no original value to go back
        to, so it is compared with the barest one that still works."""
        full = self._trial("needed", actions)
        if any(a.call and a.call.body and not _has_fields(a) for a in actions):
            return {k for o in full for k in o.after}  # a list cannot be taken apart
        bare = actions
        for i, action in enumerate(actions):
            for name in action.call.body if _has_fields(action) else ():
                body = {n: v for n, v in bare[i].call.body.items() if n != name}
                shorter = Action.api(action.call.method, action.call.path, body)
                option = (*bare[:i], shorter, *bare[i + 1 :])
                if self._every("bare_creation", option,
                               lambda o, a=option: self._clean_cure(o, a)):
                    bare = option
        if bare == actions:
            return set()
        least = self._trial("bare_creation", bare)
        # The moment of creation differs between any two copies.
        return {k for a in full for b in least for k in diff(a.after, b.after)
                if not k.endswith(".created")}

    def _not_corrected(self, actions: Actions, trial: Trial, case: Case) -> list[str]:
        """Why these steps do not correct a wrong setting. That the symptom goes
        away is not enough: a wrong value can make up for a fault elsewhere. So
        every changed setting must contradict a fact about the customer before,
        and agree with it afterwards. No fact, no correction."""
        config = [a for a in actions if a.tag is Tag.CONFIG]
        if not config:
            return []
        try:
            facts = self._lab.world.facts(self._lab.refs)
        except Exception as error:  # its text could name a fact, so it stops here
            return [f"the facts cannot be read: {type(error).__name__}"]

        def corrects(key: str, old: Any, new: Any) -> bool:
            try:
                return key in facts and not facts[key](old) and bool(facts[key](new))
            except Exception:  # a value the fact cannot judge agrees with nothing
                return False

        server = {a.name: a.value for a in config if a.kind is ActionKind.SERVER_SETTING}
        wrong: list[str] = []
        for o in trial:
            if o.configured is None:
                return ["not measured"]
            changes = diff(o.before, o.configured)
            stored = {k: c for k, c in changes.items() if not is_derived(k)}
            # A new object had no installed value, so it corrects nothing itself.
            judged = {k: corrects(k, *c) for k, c in stored.items() if c[0] is not ABSENT}
            for name, value in server.items():
                old = case.server_settings.get(name)
                if old != value:
                    judged[f"server.{name}"] = corrects(f"server.{name}", old, value)
            if any(a.call and not any(declares(a, k, c) for k, c in stored.items())
                   for a in config):  # a step that only shows in the listings
                judged |= self._listings_corrected(
                    {k: c for k, c in changes.items() if is_derived(k)}, facts, corrects)
            wrong += [k for k, good in judged.items() if not good]
            if not judged:
                wrong.append("corrects nothing")
        return sorted(set(wrong))

    @staticmethod
    def _listings_corrected(
        changes: Mapping[str, list[Any]], facts: Mapping[str, Callable[[Any], bool]],
        corrects: Callable[[str, Any, Any], bool],
    ) -> dict[str, bool]:
        """A card may leave a column only if a fact says that it does not belong
        there, and may arrive only if it left such a column."""
        judged: dict[str, bool] = {}
        freed: set[Any] = set()
        arrived: dict[str, set[Any]] = {}
        for key, (old, new) in changes.items():
            if not key.endswith(".cards"):
                judged[key] = corrects(key, old, new)
                continue
            before, after = (set() if v is ABSENT else set(v) for v in (old, new))
            arrived[key] = after - before
            left = before - after
            if left:
                try:
                    judged[key] = key in facts and not any(facts[key](card) for card in left)
                except Exception:
                    judged[key] = False
                if judged[key]:
                    freed |= left
        for key, cards in arrived.items():
            if cards - freed:
                judged[key] = False
        return judged

    def _rival_outcome(
        self, verdict: Verdict, actions: Actions, trial: Trial
    ) -> RivalOutcome | None:
        if not all(o.valid for o in trial):
            return None  # RIVAL has failed
        if all(o.symptom for o in trial):
            return RivalOutcome.NO_EFFECT
        clean = {self._clean_cure(o, actions) for o in trial}
        if any(o.symptom for o in trial) or len(clean) > 1:
            return RivalOutcome.UNSTABLE
        if verdict is Verdict.SOFTWARE_BUG or clean == {False}:
            return RivalOutcome.WORKAROUND
        return RivalOutcome.ALTERNATIVE

    def _rival_is_not_enough(self, rival: Actions, outcome: RivalOutcome) -> bool:
        """Two causes are not both needed if a rival with one part is enough."""
        if outcome is RivalOutcome.ALTERNATIVE:
            needed = needed_actions(Remedy(rival), self._failing, self._cures)
            return len(group_parts(Remedy(needed), self._runs)) > 1
        return outcome is not RivalOutcome.UNSTABLE

    def _with_durability(
        self, result: GateResult, remedy: Actions, parts: tuple[Actions, ...], newer: Actions
    ) -> GateResult:
        """A failed measurement here leaves the verdict alone: it only means
        that lasting was not tested."""
        try:
            if not self._returns(remedy):
                return replace(result, durability=Durability.HOLDS)
        except MeasurementFailed:
            return result
        result = replace(result, durability=Durability.RETURNS)
        if any(a.tag is Tag.VERSION for a in remedy):
            return result
        for i in range(len(parts)):
            option = sum(parts[:i] + parts[i + 1 :], ()) + newer
            try:
                cured = self._every("lasting", option, lambda o: self._clean_cure(o, option))
                if cured and not self._returns(option):
                    return replace(result, lasting_remedy=Remedy(option))
            except MeasurementFailed:
                continue
        return result

    # --- measurements -------------------------------------------------------

    def _start(
        self, name: str, actions: Actions, count: int, clock: int | None = None
    ) -> list[Future[_Observation]]:
        """Make sure `count` copies of this trial are running or done. The same
        actions are measured once per proposal, whatever the trial is called."""
        trial = self._trials.setdefault(_key(actions) + str(clock or ""), [])
        for repeat in range(len(trial), count):
            trial.append(self._pool.submit(self._measure, name, repeat, actions, clock))
        return trial

    def _trial(self, name: str, actions: Actions) -> Trial:
        return [f.result() for f in self._start(name, actions, REPEATS)]

    def _every(
        self, name: str, actions: Actions, holds: Callable[[_Observation], bool]
    ) -> bool:
        """Whether every copy agrees. Stops when the first one already does not."""
        first = self._start(name, actions, 1)[0].result()
        return holds(first) and all(holds(o) for o in self._trial(name, actions))

    def _failing(self, actions: Actions) -> set[int]:
        return set(self._start("without_some", actions, 1)[0].result().failed)

    def _cures(self, actions: Actions) -> bool:
        return self._every("without_some", actions, lambda o: o.cured)

    def _runs(self, actions: Actions) -> bool:
        return self._every("runs_alone", actions, lambda o: not o.failed)

    def _measure(
        self, name: str, repeat: int, actions: Actions, clock: int | None
    ) -> _Observation:
        world = self._lab.world

        def measure(copy: _Watched, note: dict[str, Any]) -> _Observation:
            before = world.dump(copy)
            note["before"] = self._keep(before)
            configured = None
            note["responses"] = responses = []
            for action in actions:
                if configured is None and action.tag is not Tag.CONFIG:
                    configured = world.dump(copy)
                responses.append(copy.apply(action))
            failed = frozenset(i for i, r in enumerate(responses) if not succeeded([r]))
            if failed:
                return _Observation(failed)
            after = world.dump(copy)
            configured = after if configured is None else configured
            note["configured"], note["after"] = self._keep(configured), self._keep(after)
            seen.update(before=before, configured=configured, after=after,
                        responses=tuple(responses))
            note["probe"] = probe = world.probe(copy, self._lab.refs)
            return _Observation(frozenset(), probe=probe, **seen)

        def refused(answer: str) -> _Observation | None:
            """Only actions can make the application refuse; an untouched or
            merely restarted copy that refuses is a failed measurement."""
            if seen and any(a.tag is Tag.CONFIG for a in actions):
                return _Observation(frozenset(), refused=answer, **seen)
            return None

        seen: dict[str, Any] = {}
        return self._on_fresh_copy(name, repeat, actions, measure, clock, refused)

    def _returns(self, actions: Actions) -> bool:
        """Whether the symptom comes back on any cured copy in normal use."""
        def measure(copy: _Watched, note: dict[str, Any]) -> bool:
            note["responses"] = [copy.apply(a) for a in actions]
            if not succeeded(note["responses"]):
                raise MeasurementFailed("a remedy that worked before failed now")
            note["recurs"] = back = self._lab.world.recurs(copy, self._lab.refs)
            return back

        return any(list(self._pool.map(
            lambda repeat: self._on_fresh_copy("recurs", repeat, actions, measure),
            range(REPEATS))))

    def _compare_arm_check(self, check: SymptomCheck, remedy: Actions) -> None:
        """Record what the arm's own check says before and after the remedy,
        for the reviewer. It never influences the decision."""
        def measure(copy: _Watched, note: dict[str, Any]) -> None:
            note["responses"] = [copy.apply(a) for a in actions_of[note["trial"]]]
            note["steps"] = steps = [
                _plain(copy.request(c.method, c.path, c.body)) for c in check.steps]
            try:
                note["symptom_present"] = symptom_present(check, steps)
            except CheckError as error:
                note["check_error"] = str(error)

        actions_of: dict[str, Actions] = {"arm_check_before": (), "arm_check_after": remedy}
        for name, actions in actions_of.items():
            # Nobody reads the result, so a failure here is only recorded.
            self._pool.submit(self._on_fresh_copy, name, 0, actions, measure)

    def _on_fresh_copy(
        self, trial: str, repeat: int, actions: Actions,
        measure: Callable[[_Watched, dict[str, Any]], Any], clock: int | None = None,
        refused: Callable[[str], Any] = lambda answer: None,
    ) -> Any:
        """Run `measure` on a fresh copy, and once more on another one if the
        measurement failed. Every attempt is recorded. `refused` may turn a
        measurement that ended twice in the same refusal into a result."""
        lab, trouble, refusals = self._lab, "", []
        if clock is not None:
            lab = copying.copy(lab)
            lab.world = replace(lab.world, clock_start=clock)
        for attempt in range(1, ATTEMPTS + 1):
            with self._lock:
                self.copies += 1
            note: dict[str, Any] = {
                "trial": trial, "repeat": repeat, "attempt": attempt, "actions": actions}
            result = copy = None
            try:
                with lab.fresh_copy() as real:
                    copy = _Watched(real)
                    result = measure(copy, note)
                    if clock is not None:
                        note["clock"], note["server_date"] = clock, copy.date
                        started = parsedate_to_datetime(copy.date).timestamp()
                        if not 0 <= started - clock < CLOCK_TOLERANCE_S:
                            raise RuntimeError("the copy does not run at the wanted time")
                trouble = copy.trouble
            except Exception as error:  # whatever went wrong, nothing was measured
                trouble = f"{type(error).__name__}: {error}"
                if copy is not None and copy.refusal and not copy.trouble:
                    refusals.append(copy.refusal)
            note["measurement_failed"] = trouble or None
            self._log("gate_copy", note)
            if not trouble:
                return result
        if len(refusals) == ATTEMPTS and len(set(refusals)) == 1:
            if (result := refused(refusals[0])) is not None:
                return result
        raise MeasurementFailed(f"{trial}, copy {repeat + 1}: {trouble}")

    # --- record -------------------------------------------------------------

    def _keep(self, dump: Dump) -> str:
        """Write each distinct dump once, in full, and refer to it by hash."""
        text = json.dumps(to_json(dump), sort_keys=True)
        name = hashlib.sha256(text.encode()).hexdigest()[:16]
        with self._lock:
            new = name not in self._dumps
            self._dumps.add(name)
        if new:
            self._log("gate_dump", {"dump": name, "values": dump})
        return name

    def _log(self, kind: str, data: Any) -> None:
        if self._record is not None:
            with self._lock:
                self._record.append(kind, data)


def _ordered(actions: Actions) -> Actions:
    """Config first, then the version change."""
    return tuple(sorted(actions, key=lambda a: a.tag is Tag.VERSION))


def _without(actions: Actions, taken: Actions) -> Actions:
    """`actions` minus `taken`, in order; a repeated action counts each time."""
    left = list(taken)
    return tuple(a for a in actions if a not in left or left.remove(a))


def _has_fields(action: Action) -> bool:
    return action.call is not None and isinstance(action.call.body, Mapping)


def _names(keys: set[str]) -> tuple[str, ...]:
    return tuple(sorted({field_name(k) for k in keys}))


def _key(actions: Actions) -> str:
    return json.dumps([a.signature for a in actions])


def _plain(response: Any) -> ApiResponse | None:
    """Status and body only: headers and addresses do not belong in a record."""
    return response and ApiResponse(response.status, response.body)


def _changes_server(actions: Actions, case: Case) -> bool:
    """Whether the copy ends with another version or other server settings than
    installed. Data dumps cannot show this."""
    final = {a.name: a.value for a in actions if a.kind is ActionKind.SERVER_SETTING}
    return any(case.server_settings.get(n) != v for n, v in final.items()) or any(
        a.kind is ActionKind.VERSION and a.value != case.installed_version for a in actions)
