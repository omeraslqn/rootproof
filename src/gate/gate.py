"""Decide a proposal from the gate's own measurements on fresh copies.

The gate uses only the proposed verdict, the two remedies, the ledger status
and what `World.dump`, `World.probe` and `World.recurs` measure. It never looks
at the case label, the complaint, the hypotheses' wording or the draft reply.
Rules: docs/TASARIM.md, section 5.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import Any

from core.compare import (
    content_changes, diff, field_name, group_parts, needed_actions, succeeded,
    undeclared_changes,
)
from core.logic import CheckError, HypothesisLedger, symptom_present
from core.record import RunRecord, to_json
from core.types import (
    Action, ActionKind, ApiResponse, Case, CheckCode, Durability, GateCheck, GateResult,
    ProbeResult, Proposal, Remedy, RivalOutcome, SymptomCheck, Tag, Verdict,
)
from core.world import Copy, Lab

REPEATS = 3  # every repeat must agree; there is no majority vote
ATTEMPTS = 2  # a failed measurement is repeated once on another fresh copy

Actions = tuple[Action, ...]
Dump = Mapping[str, Any]


@dataclass(frozen=True)
class _Observation:
    """One fresh copy. When an action failed, nothing else was measured: a
    failed action proves nothing and refutes nothing."""

    failed: frozenset[int]  # positions of the actions that did not succeed
    before: Dump | None = None
    configured: Dump | None = None  # after the config actions
    after: Dump | None = None  # after a version change or restart too
    probe: ProbeResult | None = None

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
        if not self.valid:
            return f"failed actions {sorted(self.failed)}"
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

    def request(self, method: str, path: str, body: Any = None) -> Any:
        try:
            reply = self._copy.request(method, path, body)
        except Exception as error:
            self.trouble = self.trouble or f"{type(error).__name__}: {error}"
            raise
        self.trouble = self.trouble or _broken(reply)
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

        baseline = self._trial("baseline", ())
        check(CheckCode.SYMPTOM_BEFORE,
              all(o.symptom and o.probe.healthy_ok for o in baseline), baseline)
        restarted = self._trial("restart", restart)
        check(CheckCode.RESTART_ONLY, all(o.symptom for o in restarted), restarted)
        upgraded = self._trial("version", newer)
        if verdict is Verdict.SOFTWARE_BUG:
            gone = all(o.valid and not o.symptom for o in upgraded)
            check(CheckCode.VERSION_ONLY, gone, upgraded)
        else:
            check(CheckCode.VERSION_ONLY, all(o.symptom for o in upgraded), upgraded)

        rivals = self._trial("rival", rival)
        changes_server = _changes_server(rival, case)
        check(CheckCode.RIVAL,
              all(o.valid and (changes_server or o.before != o.after) for o in rivals), rivals)
        outcome = self._rival_outcome(verdict, rival, rivals)

        treated = self._trial("remedy", remedy)
        check(CheckCode.ACTIONS, all(o.valid for o in treated), treated)
        result = GateResult(
            verdict, tuple(checks), rival_outcome=outcome,
            migration_effect=diff(upgraded[0].configured, upgraded[0].after))
        if not all(o.valid for o in treated):
            return result  # nothing was measured that the other checks could use

        check(CheckCode.SYMPTOM_AFTER, all(not o.symptom for o in treated), treated)
        check(CheckCode.GOAL, all(o.probe.goal_achieved for o in treated), treated)
        needed = remedy
        if all(o.cured for o in treated):
            needed = needed_actions(Remedy(remedy), self._failing, self._cures)
        # Without its unneeded steps the remedy must be just as clean.
        core = self._trial("needed", needed)
        both = [(o, remedy) for o in treated] + [(o, needed) for o in core]
        check(CheckCode.RULE, all(o.probe.rule_intact for o, _ in both), treated)
        check(CheckCode.HEALTHY, all(o.probe.healthy_ok for o, _ in both), treated)
        damage = {k for o, actions in both for k in self._damage(o, actions)}
        check(CheckCode.DATA, not damage, sorted(damage)[:20])

        unneeded = set(Remedy(remedy).components()) - set(Remedy(needed).components())
        check(CheckCode.MINIMAL, not unneeded, sorted(unneeded))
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

        spare = list(remedy)
        for action in needed:
            spare.remove(action)
        result = replace(result, checks=tuple(checks), spare_actions=tuple(spare),
                         remedy_changes=diff(treated[0].before, treated[0].after),
                         changed_fields=tuple(sorted({field_name(k) for k in damage})))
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
            *undeclared_changes(o.before, o.configured, actions),
        }

    def _clean_cure(self, o: _Observation, actions: Actions) -> bool:
        return (o.cured and o.probe.rule_intact and o.probe.healthy_ok
                and not self._damage(o, actions))

    def _rival_outcome(
        self, verdict: Verdict, actions: Actions, trial: Trial
    ) -> RivalOutcome | None:
        if not all(o.valid for o in trial):
            return None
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

    def _start(self, name: str, actions: Actions, count: int) -> list[Future[_Observation]]:
        """Make sure `count` copies of this trial are running or done. The same
        actions are measured once per proposal, whatever the trial is called."""
        trial = self._trials.setdefault(_key(actions), [])
        for repeat in range(len(trial), count):
            trial.append(self._pool.submit(self._measure, name, repeat, actions))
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
        return self._every("runs_alone", actions, lambda o: o.valid)

    def _measure(self, name: str, repeat: int, actions: Actions) -> _Observation:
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
            note["probe"] = probe = world.probe(copy, self._lab.refs)
            return _Observation(frozenset(), before, configured, after, probe)

        return self._on_fresh_copy(name, repeat, actions, measure)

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
        measure: Callable[[_Watched, dict[str, Any]], Any],
    ) -> Any:
        """Run `measure` on a fresh copy, and once more on another one if the
        measurement failed. Every attempt is recorded."""
        trouble = ""
        for attempt in range(1, ATTEMPTS + 1):
            with self._lock:
                self.copies += 1
            note: dict[str, Any] = {
                "trial": trial, "repeat": repeat, "attempt": attempt, "actions": actions}
            result = None
            try:
                with self._lab.fresh_copy() as real:
                    copy = _Watched(real)
                    result = measure(copy, note)
                trouble = copy.trouble
            except Exception as error:  # whatever went wrong, nothing was measured
                trouble = f"{type(error).__name__}: {error}"
            note["measurement_failed"] = trouble or None
            self._log("gate_copy", note)
            if not trouble:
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
