"""The five tools of an arm (implements `core.types.Toolbox`).

Budgets, hypothesis status and the run record live here, so they work the same
for every arm. A mistake by the arm or a failing environment comes back as
data. Only two things are raised: `core.BudgetExceeded`, as the interface
promises, and `RunAborted`, which ends the run and which arms must not catch.

Language-model arms use `call(name, arguments)`: the same tools with plain JSON
in and out, where an empty budget is data too.

An experiment with config actions also returns `reads["data_changes"]`: every
field of the user data that differs after those actions, with the value before
and after. An update with an incomplete body can change more than it names.

A server error, an answer without JSON or unreadable user data is not an
observation (measured cause: "database is locked", runs/stage1/http500/). The
experiment is then repeated once on another copy at no cost, and the result says
`repeated`. If that fails too, the result says `measurement_failed`: no hypothesis
changes, and the experiment stays charged, because a refund would tell the arm
something for free. A copy that does not even start ends the run as a failure of
the environment. A gate that could not measure answers with the code MEASUREMENT
and gives the proposal back. A 4xx is the arm's own.

A request is turned back only before anything runs: for its form, or because a
condition path does not exist in the untouched state this arm has already been
shown. That registers nothing, tells nothing new and is not charged, for at most
MAX_TURNED_BACK times per run. Whatever ran is charged, also if the check then
cannot be evaluated or the measurement fails. Nothing is ever refunded.

What a result says about a hypothesis depends on the check it was measured with:
see `evidence`.
"""

from __future__ import annotations

import copy as copying
import re
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote

from core.compare import diff, field_name
from core.logic import Budget, BudgetExceeded, CheckError
from core.logic import symptom_present as evaluate
from core.record import RunRecord, to_json
from core.types import (
    Action, ApiCall, ApiResponse, Case, CheckCode, ExperimentResult, FEEDBACK_TEXT, GateFeedback,
    GateResult, Hypothesis, Prediction, Proposal, SymptomCheck, Tag, Verdict, action_problem,
)
from core.world import Gate
from llm.secrets import redact

from worlds.measuring import MeasurementError

from .case import clean_error, visible
from .evidence import CheckedLedger, decided_part, echoed
from .lab import EnvironmentFault, SeededLab
from .parsing import (
    NOT_COMPARABLE, check_problems, path_problem, read_arguments, unreadable, unreadable_in_state, with_slash,
)

TOOL_NAMES = (
    "read_state", "check_symptom", "try_actions", "try_version_or_restart", "propose_verdict",
)
ATTEMPTS = 2  # a failed measurement is repeated once, free, on another fresh copy
MAX_NAMES = 10  # as in GateResult.feedback
MAX_TURNED_BACK = 10  # requests turned back without charge; later ones cost an experiment
MAX_READS = 100  # per run. A model's history keeps a trace of every read, so endless reads
# would make its next request too large to send, and the run would end without a result
MAX_UNJUDGED = 2  # proposals the gate could not measure before the run is given up
# Key in `ExperimentResult.reads`; paths start with "/", so it cannot collide.
CHANGES = "data_changes"
READS_TEXT = (f"not read: this run has used its {MAX_READS} reads; go on with what you have read, "
              "run an experiment or propose a verdict")
FAILED_TEXT = "measurement failed, also on a second copy; no hypothesis changed"
FAILED_READ = "the read failed, also on a second copy"


@dataclass(frozen=True)
class ToolResult(ExperimentResult):
    """What every experiment tool returns, the same for all arms.

    measurement_failed: the application failed, also on a second copy. The
        result is no evidence and no hypothesis changed.
    charged: False only when the request was turned back before anything ran.
    repeated: the first copy gave no measurement; this is the second one.
    check_note: why the results of the check in use change no hypothesis yet.
    to_test_again: hypothesis id -> experiments that went against it with another
        check and have to be repeated with the present one.
    refuted_by: refuted hypothesis id -> the first experiment that did it, with what was
        expected and what was measured. Predictions count for every id with the same
        verdict and the same steps in the same order.
    """

    measurement_failed: bool = False
    charged: bool = True
    repeated: bool = False
    check_note: str = ""
    to_test_again: Mapping[str, Any] = field(default_factory=dict)
    refuted_by: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolFeedback(GateFeedback):
    """The gate's answer, with the names in its messages also as lists. They say
    only what the arm's own remedy changed: `changed_fields` when DATA failed,
    `unneeded_fields` when MINIMAL failed because of a field."""

    changed_fields: tuple[str, ...] = ()
    unneeded_fields: tuple[str, ...] = ()


def _feedback(result: GateResult, left: int, form: Sequence[str] = (),
              evidence: Sequence[str] = ()) -> ToolFeedback:
    told = result.feedback(left)
    why = {CheckCode.FORM: form, CheckCode.HYPOTHESIS: evidence}
    messages = tuple(_with_problems(m, why.get(c, ()))
                     for c, m in zip(told.failed, told.messages))
    return ToolFeedback(
        told.accepted, told.failed, messages, told.proposals_left,
        result.changed_fields[:MAX_NAMES] if CheckCode.DATA in told.failed else (),
        result.unneeded_fields[:MAX_NAMES] if CheckCode.MINIMAL in told.failed else ())


def _with_problems(message: str, problems: Sequence[str]) -> str:
    return clean_error(" ".join([message, "; ".join(problems)])) if problems else message


def form_problems(proposal: Proposal, case: Case) -> list[str]:
    """`Proposal.problems` with the field and what is allowed there. It reads only
    the proposal and the case the arm was given, so it says nothing about the verdict."""
    if not proposal.problems(case):
        return []
    ids = [h.id for h in proposal.hypotheses]
    if len(set(ids)) != len(ids):
        return ["hypotheses: two entries with the same id, allowed: a different id for each"]
    found = [f"{name}: not the id of an entry in hypotheses, allowed: an id listed there"
             for name, one in (("chosen_id", proposal.chosen), ("rival_id", proposal.rival))
             if one is None]
    if found:
        return found
    chosen, rival = (f"hypotheses[{ids.index(h.id)}]" for h in (proposal.chosen, proposal.rival))
    if proposal.chosen.implies is not proposal.verdict:
        found.append(f"{chosen}.implies: differs from verdict, allowed for the chosen "
                     "hypothesis: the same value as verdict")
    if not proposal.rival.implies.definite or proposal.rival.implies is proposal.verdict:
        found.append(f"{rival}.implies: allowed for the rival hypothesis: a definite value "
                     "other than verdict")
    if set(proposal.chosen.remedy.components()) == set(proposal.rival.remedy.components()):
        found.append(f"{rival}.remedy: changes the same thing as the remedy of the chosen "
                     "hypothesis, allowed: a remedy that changes something else")
    for where, hypothesis in ((chosen, proposal.chosen), (rival, proposal.rival)):
        for number, action in enumerate(hypothesis.remedy.actions):
            if plain := action_problem(action, case):
                found.append(f"{where}.remedy.actions[{number}]."
                             f"{_action_problem(action, case) or plain}")
    return found


class RunAborted(BaseException):
    """The run cannot continue. A BaseException, so `except Exception` in an arm
    does not hide it. `reason` is "environment_fault", "gate_measurement" (the
    gate could not measure) or "gate_error" (a bug)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason, self.detail = reason, detail


class _Invalid(Exception):
    """The arm asked for something that is refused before anything runs."""


class _MeasurementFailed(Exception):
    """The application did not answer properly, so nothing was learned."""


def _broken(reply: Any) -> str | None:
    """Why an answer is no observation. A refusal (4xx, but not
    "too many requests") is one."""
    if reply.status >= 500 or reply.status == 429:
        return f"HTTP {reply.status}"
    if isinstance(reply.body, str) and reply.status < 400 and reply.status != 204:
        return f"HTTP {reply.status} without JSON"
    return None


class SafeRecord:
    """A run record whose every line passes the secret filter."""

    def __init__(self, record: RunRecord) -> None:
        self._record = record

    def append(self, kind: str, data: Any) -> None:
        self._record.append(kind, redact(to_json(data)))


class ArmToolbox:
    """events: the run record (what the arm asked for and saw, gate results).
    raw: unfiltered requests of every copy; arms never see it.
    gate: None for an arm whose verdict goes out unchecked.
    investigates: False for arms without experiments; they cannot read state
        either, and the gate gets no ledger.
    form_repairs: so many proposals with a mistake in their form are given back.
        The gate measures nothing for them, and the arm is told only the field.
    """

    def __init__(
        self, *, lab: SeededLab, case: Case, gate: Gate | None, budget: Budget,
        events: RunRecord, raw: RunRecord, investigates: bool = True,
        form_repairs: int = 0,
    ) -> None:
        self._lab, self._case, self._gate = lab, case, gate
        self._budget, self._investigates = budget, investigates
        self._form_repairs, self._repaired = form_repairs, 0
        self._events, self._raw = SafeRecord(events), SafeRecord(raw)
        self._ledger = CheckedLedger()
        self._check: SymptomCheck | None = None
        self._started = 0  # experiment numbers, never reused after a refund
        self._reads = 0
        self._failed_measurements = 0
        self._turned_back = 0
        self._known: dict[str, Any] = dict(case.state)  # untouched state the arm has seen
        self._unjudged = 0
        self._open_claim = False
        self._aborted: RunAborted | None = None
        self._finished = False
        self._accepted: Proposal | None = None
        self._accepted_result: GateResult | None = None

    # --- for the runner ---------------------------------------------------

    @property
    def finished(self) -> bool:
        """A verdict was accepted, or no proposal is left."""
        return self._finished

    @property
    def accepted(self) -> Proposal | None:
        """The proposal that reaches the customer, if any."""
        return self._accepted

    @property
    def accepted_result(self) -> GateResult | None:
        """The gate's measurements for `accepted`; None if no gate was used."""
        return self._accepted_result

    @property
    def unjudged(self) -> bool:
        """The last definite claim was never judged, because the gate could not
        measure. Then the run has no result, whatever the arm did next."""
        return self._open_claim

    @property
    def aborted(self) -> RunAborted | None:
        return self._aborted

    @property
    def counts(self) -> dict[str, int]:
        return {"experiments": self._budget.experiments, "proposals": self._budget.proposals,
                "reads": self._reads,
                "failed_measurements": self._failed_measurements,
                "turned_back": self._turned_back,
                "unjudged_proposals": self._unjudged, "form_repairs": self._repaired}

    # --- the five tools ---------------------------------------------------

    def read_state(self, path: str) -> ApiResponse:
        self._open()
        if not self._investigates:
            raise BudgetExceeded("this arm cannot read state")
        if self._reads >= MAX_READS:
            shown = ApiResponse(0, {"error": READS_TEXT})
            self._events.append("read", {"path": path, "response": shown})
            return shown
        self._reads += 1
        name, started = f"read{self._reads}", time.monotonic()
        try:
            call = _get(path, self._case)
            for attempt in range(1, ATTEMPTS + 1):
                try:
                    with self._copy(name, attempt) as copy:
                        reply = copy.request("GET", call.path)
                        shown = visible(copy, reply)
                except EnvironmentFault as error:  # it started, but broke down
                    self._note_failure(name, attempt, str(error))
                    shown = ApiResponse(0, {"error": FAILED_READ})
                    continue
                if not (trouble := _broken(reply)):
                    self._known[call.path] = shown.body
                    break
                self._note_failure(name, attempt, trouble)  # the last one is shown as it is
        except _Invalid as error:
            shown = ApiResponse(0, {"error": clean_error(str(error))})
        self._events.append("read", {
            "path": path, "response": shown, "seconds": round(time.monotonic() - started, 3)})
        return shown

    def check_symptom(
        self, check: SymptomCheck, hypotheses: Sequence[Hypothesis] = (),
    ) -> ToolResult:
        def plan() -> None:
            if not isinstance(check, SymptomCheck):
                raise _Invalid("check must be a SymptomCheck")

        return self._experiment("check_symptom", plan, (), hypotheses, (), (), check)

    def try_actions(
        self, actions: Sequence[Action], hypotheses: Sequence[Hypothesis] = (),
        predictions: Sequence[Prediction] = (), reads: Sequence[str] = (),
    ) -> ToolResult:
        def plan() -> None:
            if any(a.tag is not Tag.CONFIG for a in actions):
                raise _Invalid("use try_version_or_restart for a version change or a restart")

        return self._experiment("try_actions", plan, actions, hypotheses, predictions, reads)

    def try_version_or_restart(
        self, step: Action, config_actions: Sequence[Action] = (),
        hypotheses: Sequence[Hypothesis] = (), predictions: Sequence[Prediction] = (),
        reads: Sequence[str] = (),
    ) -> ToolResult:
        def plan() -> None:
            if step.tag is Tag.CONFIG or any(a.tag is not Tag.CONFIG for a in config_actions):
                raise _Invalid("step must be one VERSION or RESTART action, after config actions")

        return self._experiment("try_version_or_restart", plan, (*config_actions, step),
                                hypotheses, predictions, reads)

    def propose_verdict(self, proposal: Proposal) -> GateFeedback:
        plain = _plain(proposal)
        self._spend_proposal(claimed_verdict(plain))
        left = self._budget.proposals_left
        draft = plain.pop("draft_reply", "") if isinstance(plain, dict) else ""
        self._events.append("proposal", {
            "number": self._budget.proposals, "proposal": plain,
            "unverified_draft_reply": draft})  # the model's words; never sent to anyone
        if not isinstance(proposal, Proposal):
            return self._refuse_proposal(left)
        form = form_problems(proposal, self._case)
        if form and self._gate is not None and self._repaired < self._form_repairs:
            return self._refuse_proposal(left, "; ".join(form))
        if self._gate is None or not proposal.verdict.definite:
            result, feedback = None, ToolFeedback(True, (), (), left)
        else:
            started = time.monotonic()
            try:
                result = self._gate.evaluate(
                    self._case, proposal, self._ledger if self._investigates else None)
            except EnvironmentFault as error:
                raise self._abort("environment_fault", f"gate: {error}") from error
            except Exception as error:
                raise self._abort("gate_error", f"{type(error).__name__}: {error}") from error
            self._events.append("gate", {
                "number": self._budget.proposals, "accepted": result.accepted, "result": result,
                "seconds": round(time.monotonic() - started, 3)})
            if result.measurement_failed:
                return self._not_judged(result)
            self._open_claim = False
            feedback = _feedback(result, left, form,
                                 self._ledger.problems(proposal))
        if feedback.accepted:
            self._accepted, self._accepted_result = proposal, result
        self._finished = feedback.accepted or left == 0
        self._events.append("gate_feedback", {
            "number": self._budget.proposals, "gated": self._gate is not None,
            "feedback": feedback})
        return feedback

    def _not_judged(self, result: GateResult) -> GateFeedback:
        """Give the proposal back. An arm with a single answer cannot act on that; there,
        and if the gate keeps failing, the run ends without a result."""
        number = self._budget.proposals
        self._budget.refund_proposal()
        self._unjudged += 1
        self._open_claim = True
        feedback = _feedback(result, self._budget.proposals_left)
        self._events.append("gate_feedback", {
            "number": number, "gated": True, "refunded": True, "feedback": feedback})
        single = not self._investigates and self._budget.max_proposals == 1
        if single or self._unjudged >= MAX_UNJUDGED:
            raise self._abort("gate_measurement",
                              f"proposals the gate could not measure: {self._unjudged}")
        return feedback

    # --- plain JSON for language models -------------------------------------

    def call(self, name: str, arguments: Mapping[str, Any] | None) -> dict[str, Any]:
        """Run a tool by name. Never raises for a mistake of the model. A malformed
        proposal costs a proposal once `form_repairs` are used up, a malformed
        experiment is turned back."""
        try:
            if name not in TOOL_NAMES:
                self._open()
                self._events.append("unknown_tool", {"name": name, "arguments": arguments})
                output: Any = {"error": f"unknown tool; the tools are {', '.join(TOOL_NAMES)}"}
            else:
                output = self._call(name, arguments)
        except BudgetExceeded as error:
            output = {"error": str(error)}
        output["budget_left"] = {
            "experiments": self._budget.max_experiments - self._budget.experiments,
            "proposals": self._budget.proposals_left,
        }
        return output

    def _call(self, name: str, arguments: Any) -> dict[str, Any]:
        try:
            parsed = read_arguments(name, arguments)
        except (ValueError, TypeError) as error:
            return self._malformed(name, arguments, str(error))
        return to_json(getattr(self, name)(**parsed))

    def _malformed(self, name: str, arguments: Any, problem: str) -> dict[str, Any]:
        problem = clean_error(f"malformed request: {problem}")
        if name == "propose_verdict":
            claimed = claimed_verdict(arguments)
            self._spend_proposal(claimed)
            self._events.append("proposal", {
                "number": self._budget.proposals, "malformed": arguments, "problem": problem,
                "claimed_verdict": claimed})
            return {**to_json(self._refuse_proposal(self._budget.proposals_left, problem)),
                    "error": problem}
        self._open()
        if name == "read_state":
            self._events.append("read", {"path": arguments, "response": {"error": problem}})
            return {"error": problem}

        def plan() -> None:
            raise _Invalid(problem)

        return to_json(self._experiment(name, plan, (), (), (), (), malformed=arguments))

    def _refuse_proposal(self, left: int, problem: str = "") -> GateFeedback:
        code, number = CheckCode.FORM, self._budget.proposals
        given_back = self._gate is not None and self._repaired < self._form_repairs
        if given_back:
            self._repaired += 1
            self._budget.refund_proposal()
            left = self._budget.proposals_left
        feedback = ToolFeedback(
            False, (code,), (_with_problems(FEEDBACK_TEXT[code], [problem] if problem else ()),), left)
        self._finished = left == 0
        self._events.append("gate_feedback", {
            "number": number, "gated": self._gate is not None,
            **({"refunded": True} if given_back else {}), "feedback": feedback})
        return feedback

    # --- shared by the experiments --------------------------------------------

    def _experiment(
        self, tool: str, plan: Callable[[], None], actions: Any, hypotheses: Any,
        predictions: Any, reads: Any, new_check: SymptomCheck | None = None,
        malformed: Any = None,
    ) -> ToolResult:
        self._open()
        if self._budget.experiments >= self._budget.max_experiments:
            self._spend(self._budget.spend_experiment, tool)  # refuses
        self._started += 1
        name, started = f"e{self._started}", time.monotonic()
        check = new_check or self._check
        present, error, charged, failed, echo = None, None, True, False, False
        failures = self._failed_measurements
        done: list[ApiResponse] = []
        seen: list[ApiResponse] = []
        shown_reads: dict[str, ApiResponse] = {}
        try:
            try:
                plan()
                actions, reads = tuple(actions), tuple(with_slash(r) for r in reads)
                self._validate(actions, reads, check)
                if new_check and (problem := unreadable_in_state(new_check, self._known)):
                    raise _Invalid(f"check.{problem}")
                ledger = self._registered(name, tuple(hypotheses), tuple(predictions))
            except (ValueError, TypeError, AttributeError) as problem:
                raise _Invalid(str(problem)) from problem
            finally:
                # On disk before the copy starts, and also when it is refused.
                self._events.append("prediction", {
                    "experiment_id": name, "tool": tool, "actions": _plain(actions),
                    "hypotheses": _plain(hypotheses), "predictions": _plain(predictions),
                    "reads": _plain(reads), "check": _plain(check),
                    **({"malformed": malformed} if malformed is not None else {})})
            self._budget.spend_experiment()  # before anything runs, and for good
            self._ledger = ledger
            present, error, echo = self._measure(
                name, actions, reads, check, done, seen, shown_reads)
        except _Invalid as problem:
            if charged := self._turned_back >= MAX_TURNED_BACK:
                self._budget.spend_experiment()
            self._turned_back += 1
            error = f"{problem}. Nothing was run or registered; " + (
                "the experiment was charged" if charged else "the experiment was not charged")
        except _MeasurementFailed:  # the record has the detail
            failed, error = True, FAILED_TEXT
        self._ledger.observe(name, present, check, actions if present is not None else (), echo)
        if new_check is not None and present is not None:
            self._check = new_check
        result = ToolResult(
            name, actions if isinstance(actions, tuple) else (), present, tuple(done),
            tuple(seen), shown_reads, self._ledger.status, error and clean_error(error),
            measurement_failed=failed, charged=charged,
            repeated=self._failed_measurements > failures,
            check_note=self._ledger.check_note, to_test_again=self._ledger.to_test_again,
            refuted_by=self._ledger.refuted_by)
        self._events.append("experiment", {
            "tool": tool, "result": result,
            "seconds": round(time.monotonic() - started, 3)})
        return result

    def _registered(self, name: str, hypotheses: tuple, predictions: tuple) -> CheckedLedger:
        """The ledger with these entries. The present one stays as it is, so a
        request that is turned back leaves nothing behind."""
        ledger = copying.deepcopy(self._ledger)
        for number, new in enumerate(hypotheses):
            known = ledger.hypotheses
            if new.id in known and known[new.id] != new:
                raise _Invalid(
                    f"hypotheses[{number}].id: already registered with other content; "
                    "allowed: an id not yet in use (in use: "
                    f"{', '.join(known)}), or the registered content unchanged")
            if new.replaces is not None and new.replaces not in known:
                raise _Invalid(f"hypotheses[{number}].replaces: unknown id, "
                               f"allowed: a registered id ({', '.join(known) or 'none yet'})")
            ledger.add(new)
        for number, prediction in enumerate(predictions):
            if prediction.hypothesis_id not in ledger.hypotheses:
                raise _Invalid(
                    f"predictions[{number}].hypothesis_id: unknown id, allowed: a registered id "
                    f"({', '.join(ledger.hypotheses) or 'none yet'})")
        try:
            ledger.predict(name, predictions)
        except ValueError:
            raise _Invalid("predictions: two for the same hypothesis or for two with "
                           "the same verdict and remedy, allowed: one") from None
        return ledger

    def _validate(self, actions: tuple, reads: tuple, check: SymptomCheck | None) -> None:
        for number, action in enumerate(actions):
            if problem := _action_problem(action, self._case):
                raise _Invalid(f"action {number + 1} of {len(actions)}, {problem}")
        for number, path in enumerate(reads):
            if problem := _path_problem(path, self._case):
                raise _Invalid(f"reads[{number}]: {problem}")
        if check is None:
            raise _Invalid("no symptom check yet; use check_symptom first")
        for number, step in enumerate(check.steps):
            if problem := _path_problem(step.path, self._case):
                raise _Invalid(f"check.steps[{number}].path: {problem}")
        if problems := check_problems(check):
            raise _Invalid(f"check.{problems[0]}")

    def _measure(
        self, name: str, actions: tuple, reads: tuple, check: SymptomCheck,
        done: list, seen: list, shown_reads: dict,
    ) -> tuple[bool | None, str | None, bool]:
        """Run on a fresh copy and, if that fails, once more on another one. Returns
        the answer of the check, the error, and whether "absent" was only an echo."""
        for attempt in range(1, ATTEMPTS + 1):
            last = attempt == ATTEMPTS
            try:
                with self._copy(name, attempt) as copy:
                    return self._run(copy, actions, reads, check, done, seen, shown_reads, last)
            except (EnvironmentFault, _MeasurementFailed) as error:
                self._note_failure(name, attempt, str(error))
                for kept in (done, seen, shown_reads):
                    kept.clear()
                if last:
                    raise _MeasurementFailed(str(error)) from error
        raise AssertionError("unreachable")

    def _note_failure(self, name: str, attempt: int, trouble: str) -> None:
        self._failed_measurements += 1
        self._events.append("measurement_failed", {
            "during": name, "attempt": attempt, "trouble": trouble,
            "repeated": attempt < ATTEMPTS})

    def _run(
        self, copy: Any, actions: tuple, reads: tuple, check: SymptomCheck,
        done: list, seen: list, shown_reads: dict, last: bool,
    ) -> tuple[bool | None, str | None, bool]:
        config = [a for a in actions if a.tag is Tag.CONFIG]
        before, changes = self._user_data(copy) if config else None, []
        failed = self._apply(copy, config, len(actions), done)
        if config:
            changes = _changes(before, self._user_data(copy))
            shown_reads[CHANGES] = visible(copy, ApiResponse(200, changes)).body
        failed = failed or self._apply(copy, actions[len(config):], len(actions), done)
        if failed:
            return None, failed, False
        for path in reads:
            reply = copy.request("GET", path)
            if not last and (trouble := _broken(reply)):
                raise _MeasurementFailed(f"read {path}: {trouble}")
            shown_reads[path] = visible(copy, reply)  # broken twice: shown as it is
        full = []
        for number, step in enumerate(check.steps):
            reply = copy.request(step.method, step.path, step.body)
            if trouble := _broken(reply):
                raise _MeasurementFailed(f"check step {number}: {trouble}")
            full.append(ApiResponse(reply.status, reply.body))
            seen.append(visible(copy, reply))
        try:
            present, problem = evaluate(check, full), unreadable(check, full, not actions)
        except CheckError:
            # On the untouched copy every condition has to work, so a slip in a path shows.
            if actions and (rest := decided_part(check, full)):
                return False, None, echoed(rest, full, actions, changes)
            present, problem = None, unreadable(check, full, not actions) or NOT_COMPARABLE
        if problem:
            return None, f"the check ran but cannot be evaluated: check.{problem}", False
        return present, None, present is False and echoed(check, full, actions, changes)

    def _apply(self, copy: Any, actions: Sequence[Action], total: int, done: list) -> str | None:
        """Apply until one fails. Config actions always come first."""
        for number, action in enumerate(actions, 1):
            reply = copy.apply(action)
            if reply is None:
                continue
            if trouble := _broken(reply):
                raise _MeasurementFailed(f"action {number}: {trouble}")
            done.append(visible(copy, reply))
            if not 200 <= reply.status < 300:
                return (f"action {number} of {total} did not succeed, "
                        "so nothing after it was run")
        return None

    def _user_data(self, copy: Any) -> Mapping[str, Any]:
        """The world's own dump. Unreadable data is a failed measurement."""
        try:
            return self._lab.world.dump(copy)
        except (MeasurementError, RuntimeError, LookupError, TypeError, AttributeError) as error:
            # The arm sees no detail; the raw record has every answer.
            raise _MeasurementFailed("the user data could not be read") from error

    @contextmanager
    def _copy(self, name: str, attempt: int) -> Iterator[Any]:
        """A fresh copy whose raw traffic is kept, whatever happens. If it does not
        start, also not at the second try, the run ends: no arm did that."""
        for start in range(1, ATTEMPTS + 1):
            context = self._lab.fresh_copy()
            try:
                copy = context.__enter__()
                break
            except EnvironmentFault as error:
                self._events.append("fault", {"during": name, "detail": str(error)})
                if start == ATTEMPTS:
                    raise self._abort("environment_fault", f"no copy starts: {error}") from error
        try:
            yield copy
        except BaseException:
            self._raw.append("copy", {"for": name, "attempt": attempt, "requests": copy.records})
            if not context.__exit__(*sys.exc_info()):
                raise
        else:
            self._raw.append("copy", {"for": name, "attempt": attempt, "requests": copy.records})
            context.__exit__(None, None, None)

    def _open(self) -> None:
        if self._aborted:
            raise self._aborted
        if self._finished:
            raise BudgetExceeded("the run is over")

    def _spend_proposal(self, claimed: str | None) -> None:
        """Every attempt is recorded, also one that comes too late."""
        try:
            self._open()
            self._budget.spend_proposal()
        except BudgetExceeded as error:
            self._events.append("refused", {
                "tool": "propose_verdict", "reason": str(error), "claimed_verdict": claimed})
            raise

    def _spend(self, spend: Callable[[], None], tool: str) -> None:
        try:
            spend()
        except BudgetExceeded as error:
            self._events.append("refused", {"tool": tool, "reason": str(error)})
            raise

    def _abort(self, reason: str, detail: str) -> RunAborted:
        self._aborted = RunAborted(reason, detail)
        self._events.append("abort", {"reason": reason, "detail": detail})
        return self._aborted


def _changes(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every difference in user data around the config actions, intended or not.

    It does not sort them into wanted and unwanted; that is the gate's job. An order
    ("project[1].before[2]") also gets the name of the stored field it comes from, as
    in the gate's messages.
    """
    return [{"field": key, "before": old, "after": new,
             **({"stored_as": field_name(key)} if ".before[" in key else {})}
            for key, (old, new) in diff(before, after).items()]


def _path_problem(path: str, case: Case) -> str | None:
    if problem := path_problem(path):
        return problem
    plain = unquote(path.split("?")[0])
    try:
        return action_problem(Action.api("POST", plain), case)
    except ValueError:
        return "wrong form, allowed: a path relative to the API root"


def _action_problem(action: Action, case: Case) -> str | None:
    """`core.action_problem` with the field and what is allowed."""
    if action.call is not None:
        problem = _path_problem(action.call.path, case)
        return problem and f"call.path: {problem}"
    problem = action_problem(action, case)
    if problem and action.tag is Tag.VERSION:
        allowed = [v for v in case.available_versions if v != case.installed_version]
        return f"value: {problem}, allowed: {', '.join(allowed)}"
    if problem and action.name not in case.server_settings:
        return f"name: {problem}, allowed: {', '.join(case.server_settings)}"
    if problem:
        return f"value: {problem}, allowed: another value"
    return None


def _get(path: Any, case: Case) -> ApiCall:
    path = with_slash(path)
    if problem := _path_problem(path, case):
        raise _Invalid(f"path: {problem}")
    return ApiCall("GET", path)


def claimed_verdict(arguments: Any) -> str | None:
    """The verdict named in a proposal, also if the rest of it is unreadable."""
    if isinstance(arguments, str):  # broken JSON
        found = re.search(r'"verdict"\s*:\s*"([^"]*)"', arguments)
        named: Any = found and found[1]
    elif isinstance(arguments, Mapping):
        inner = arguments.get("proposal")
        named = (inner if isinstance(inner, Mapping) else arguments).get("verdict")
        if named is None and isinstance(inner, str):
            return claimed_verdict(inner)
    else:
        return None
    word = re.sub(r"[\s-]+", "_", named.strip()).upper() if isinstance(named, str) else ""
    return word if word in Verdict.__members__ else None


def _plain(value: Any) -> Any:
    try:
        return to_json(tuple(value) if isinstance(value, (list, tuple)) else value)
    except TypeError:
        return repr(value)
