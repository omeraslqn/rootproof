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
experiment is then repeated once on another copy at no cost. If that fails too,
no hypothesis changes, the experiment is given back and the result says
`measurement_failed`. A gate that could not measure answers with the code
MEASUREMENT and gives the proposal back. A 4xx is the arm's own.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote

from core.compare import diff
from core.logic import Budget, BudgetExceeded, CheckError, HypothesisLedger
from core.logic import symptom_present as evaluate
from core.record import RunRecord, from_json, to_json
from core.types import (
    Action, ApiCall, ApiResponse, Case, CheckCode, ExperimentResult, FEEDBACK_TEXT, GateFeedback, GateResult,
    Hypothesis, Prediction, Proposal, SymptomCheck, Tag, Verdict, action_problem,
)
from core.world import Gate
from llm.secrets import redact

from worlds.measuring import MeasurementError

from .case import visible
from .lab import EnvironmentFault, SeededLab

TOOL_NAMES = (
    "read_state", "check_symptom", "try_actions", "try_version_or_restart", "propose_verdict",
)
ATTEMPTS = 2  # a failed measurement is repeated once, free, on another fresh copy
MAX_FAULTS = 3  # refunded environment faults before the run is given up
MAX_REFUNDS = 3  # experiments given back because the application answered badly;
# later ones are charged, so a request that always breaks the server cannot go on forever
MAX_READS = 100  # per run. A model's history keeps a trace of every read, so endless reads
# would make its next request too large to send, and the run would end without a result
MAX_UNJUDGED = 2  # proposals the gate could not measure before the run is given up
# Key in `ExperimentResult.reads`; paths start with "/", so it cannot collide.
CHANGES = "data_changes"
FAULT_TEXT = "environment fault; nothing was measured and nothing was charged"
READS_TEXT = (f"not read: this run has used its {MAX_READS} reads; go on with what you have read, "
              "run an experiment or propose a verdict")
FAILED_TEXT = "measurement failed ({}), also on a second copy; no hypothesis changed"


@dataclass(frozen=True)
class ToolResult(ExperimentResult):
    """What every experiment tool returns, the same for all arms.

    measurement_failed: the environment or the application failed, also on a
        second copy. The result is no evidence and no hypothesis changed.
    charged: False when the experiment was given back to the budget.
    """

    measurement_failed: bool = False
    charged: bool = True


class RunAborted(BaseException):
    """The run cannot continue. A BaseException, so `except Exception` in an arm
    does not hide it. `reason` is "environment_fault", "gate_measurement" (the
    gate could not measure) or "gate_error" (a bug)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason, self.detail = reason, detail


class _Invalid(Exception):
    """The arm asked for something that cannot be run."""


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
    """

    def __init__(
        self, *, lab: SeededLab, case: Case, gate: Gate | None, budget: Budget,
        events: RunRecord, raw: RunRecord, investigates: bool = True,
    ) -> None:
        self._lab, self._case, self._gate = lab, case, gate
        self._budget, self._investigates = budget, investigates
        self._events, self._raw = SafeRecord(events), SafeRecord(raw)
        self._ledger = HypothesisLedger()
        self._check: SymptomCheck | None = None
        self._started = 0  # experiment numbers, never reused after a refund
        self._reads = 0
        self._faults = 0
        self._failed_measurements = 0
        self._refunds = 0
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
                "reads": self._reads, "faults": self._faults,
                "failed_measurements": self._failed_measurements,
                "unjudged_proposals": self._unjudged}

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
                with self._copy(name, attempt) as copy:
                    reply = copy.request("GET", call.path)
                    shown = visible(copy, reply)
                if not (trouble := _broken(reply)):
                    break
                self._note_failure(name, attempt, trouble)  # the last one is shown as it is
        except _Invalid as error:
            shown = ApiResponse(0, {"error": str(error)})
        except EnvironmentFault as error:
            self._fault(name, error)
            shown = ApiResponse(0, {"error": FAULT_TEXT})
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
        if self._gate is None or not proposal.verdict.definite:
            result, feedback = None, GateFeedback(True, (), (), left)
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
            feedback = result.feedback(left)
        if feedback.accepted:
            self._accepted, self._accepted_result = proposal, result
        self._finished = feedback.accepted or left == 0
        self._events.append("gate_feedback", {
            "number": self._budget.proposals, "gated": self._gate is not None,
            "feedback": feedback})
        return feedback

    def _not_judged(self, result: GateResult) -> GateFeedback:
        """Give the proposal back. An arm that cannot act on that, or a gate that
        keeps failing, ends the run without a result."""
        number = self._budget.proposals
        self._budget.refund_proposal()
        self._unjudged += 1
        self._open_claim = True
        feedback = result.feedback(self._budget.proposals_left)
        self._events.append("gate_feedback", {
            "number": number, "gated": True, "refunded": True, "feedback": feedback})
        if not self._investigates or self._unjudged >= MAX_UNJUDGED:
            raise self._abort("gate_measurement",
                              f"proposals the gate could not measure: {self._unjudged}")
        return feedback

    # --- plain JSON for language models -------------------------------------

    def call(self, name: str, arguments: Mapping[str, Any] | None) -> dict[str, Any]:
        """Run a tool by name. Never raises for a mistake of the model; a
        malformed request costs what a well-formed one would."""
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
        kinds, required = _PARAMETERS[name]
        try:
            if not isinstance(arguments, Mapping):
                raise ValueError("the arguments are not a JSON object")
            if name == "propose_verdict" and "proposal" not in arguments:
                arguments = {"proposal": arguments}
            if unknown := set(arguments) - set(kinds):
                raise ValueError(f"unknown arguments: {sorted(unknown)}")
            if missing := set(required) - set(arguments):
                raise ValueError(f"missing arguments: {sorted(missing)}")
            parsed = {k: from_json(kinds[k], v) for k, v in arguments.items()}
        except (ValueError, TypeError, AttributeError, KeyError) as error:
            return self._malformed(name, arguments, str(error))
        return to_json(getattr(self, name)(**parsed))

    def _malformed(self, name: str, arguments: Any, problem: str) -> dict[str, Any]:
        problem = f"malformed request: {problem}"
        if name == "propose_verdict":
            claimed = claimed_verdict(arguments)
            self._spend_proposal(claimed)
            self._events.append("proposal", {
                "number": self._budget.proposals, "malformed": arguments, "problem": problem,
                "claimed_verdict": claimed})
            return {**to_json(self._refuse_proposal(self._budget.proposals_left)),
                    "error": problem}
        self._open()
        if name == "read_state":
            self._events.append("read", {"path": arguments, "response": {"error": problem}})
            return {"error": problem}

        def plan() -> None:
            raise _Invalid(problem)

        return to_json(self._experiment(name, plan, (), (), (), (), malformed=arguments))

    def _refuse_proposal(self, left: int) -> GateFeedback:
        code = CheckCode.FORM
        feedback = GateFeedback(False, (code,), (FEEDBACK_TEXT[code],), left)
        self._finished = left == 0
        self._events.append("gate_feedback", {
            "number": self._budget.proposals, "gated": self._gate is not None,
            "feedback": feedback})
        return feedback

    # --- shared by the experiments --------------------------------------------

    def _experiment(
        self, tool: str, plan: Callable[[], None], actions: Any, hypotheses: Any,
        predictions: Any, reads: Any, new_check: SymptomCheck | None = None,
        malformed: Any = None,
    ) -> ToolResult:
        self._open()
        self._spend(self._budget.spend_experiment, tool)
        self._started += 1
        name, started = f"e{self._started}", time.monotonic()
        check = new_check or self._check
        present, error, charged, failed, fault = None, None, True, False, None
        done: list[ApiResponse] = []
        seen: list[ApiResponse] = []
        shown_reads: dict[str, ApiResponse] = {}
        try:
            try:
                plan()
                actions, reads = tuple(actions), tuple(reads)
                self._validate(actions, reads, check)
                for hypothesis in hypotheses:
                    self._ledger.add(hypothesis)
                self._ledger.predict(name, tuple(predictions))
            except (ValueError, TypeError, AttributeError) as problem:
                raise _Invalid(str(problem)) from problem
            finally:
                # On disk before the copy starts, and also when it is refused.
                self._events.append("prediction", {
                    "experiment_id": name, "tool": tool, "actions": _plain(actions),
                    "hypotheses": _plain(hypotheses), "predictions": _plain(predictions),
                    "reads": _plain(reads), "check": _plain(check),
                    **({"malformed": malformed} if malformed is not None else {})})
            present, error = self._measure(
                name, actions, reads, check, done, seen, shown_reads)
        except _Invalid as problem:
            error = str(problem)
        except EnvironmentFault as problem:
            error, fault, failed, charged = FAULT_TEXT, problem, True, False
        except _MeasurementFailed as problem:
            failed, charged = True, self._refunds >= MAX_REFUNDS
            self._refunds += 1
            error = FAILED_TEXT.format(problem) + (
                "; the experiment was charged" if charged else "; the experiment was given back")
        if not charged:
            self._budget.refund_experiment()
        self._ledger.observe(name, present)
        if new_check is not None and present is not None:
            self._check = new_check
        result = ToolResult(
            name, actions if isinstance(actions, tuple) else (), present, tuple(done),
            tuple(seen), shown_reads, self._ledger.status, error,
            measurement_failed=failed, charged=charged)
        self._events.append("experiment", {
            "tool": tool, "result": result,
            "seconds": round(time.monotonic() - started, 3)})
        if fault:
            self._fault(name, fault)
        return result

    def _validate(self, actions: tuple, reads: tuple, check: SymptomCheck | None) -> None:
        for number, action in enumerate(actions, 1):
            problem = action_problem(action, self._case)
            if action.call is not None:
                problem = _path_problem(action.call.path, self._case) or problem
            if problem:
                raise _Invalid(f"action {number}: {problem}")
        for path in reads:
            _get(path, self._case)
        for number, step in enumerate(check.steps if check else ()):
            if problem := _path_problem(step.path, self._case):
                raise _Invalid(f"check step {number}: {problem}")

    def _measure(
        self, name: str, actions: tuple, reads: tuple, check: SymptomCheck | None,
        done: list, seen: list, shown_reads: dict,
    ) -> tuple[bool | None, str | None]:
        """Run on a fresh copy and, if that fails, once more on another one."""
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
                    raise
        raise AssertionError("unreachable")

    def _note_failure(self, name: str, attempt: int, trouble: str) -> None:
        self._failed_measurements += 1
        self._events.append("measurement_failed", {
            "during": name, "attempt": attempt, "trouble": trouble,
            "repeated": attempt < ATTEMPTS})

    def _run(
        self, copy: Any, actions: tuple, reads: tuple, check: SymptomCheck | None,
        done: list, seen: list, shown_reads: dict, last: bool,
    ) -> tuple[bool | None, str | None]:
        config = [a for a in actions if a.tag is Tag.CONFIG]
        before = self._user_data(copy) if config else None
        failed = self._apply(copy, config, len(actions), done)
        if config:
            shown_reads[CHANGES] = _changes(copy, before, self._user_data(copy))
        failed = failed or self._apply(copy, actions[len(config):], len(actions), done)
        if failed:
            return None, failed
        for path in reads:
            reply = copy.request("GET", path)
            if not last and (trouble := _broken(reply)):
                raise _MeasurementFailed(f"read {path}: {trouble}")
            shown_reads[path] = visible(copy, reply)  # broken twice: shown as it is
        if check is None:
            return None, "no symptom check yet; use check_symptom first"
        full = []
        for number, step in enumerate(check.steps):
            reply = copy.request(step.method, step.path, step.body)
            if trouble := _broken(reply):
                raise _MeasurementFailed(f"check step {number}: {trouble}")
            full.append(ApiResponse(reply.status, reply.body))
            seen.append(visible(copy, reply))
        try:
            return evaluate(check, full), None
        except CheckError as problem:
            return None, f"the check cannot be evaluated: {problem}"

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

    def _copy(self, name: str, attempt: int) -> Any:
        return _RecordedCopy(self._lab, self._raw, name, attempt)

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

    def _fault(self, name: str, error: Exception) -> None:
        self._faults += 1
        self._events.append("fault", {"during": name, "detail": str(error)})
        if self._faults >= MAX_FAULTS:
            raise self._abort("environment_fault", f"{self._faults} faults") from error

    def _abort(self, reason: str, detail: str) -> RunAborted:
        self._aborted = RunAborted(reason, detail)
        self._events.append("abort", {"reason": reason, "detail": detail})
        return self._aborted


class _RecordedCopy:
    """A fresh copy whose raw traffic is kept, whatever happens."""

    def __init__(self, lab: SeededLab, raw: SafeRecord, name: str, attempt: int) -> None:
        self._context, self._raw = lab.fresh_copy(), raw
        self._name, self._attempt = name, attempt

    def __enter__(self) -> Any:
        self._copy = self._context.__enter__()
        return self._copy

    def __exit__(self, *exc: Any) -> Any:
        self._raw.append("copy", {
            "for": self._name, "attempt": self._attempt, "requests": self._copy.records})
        return self._context.__exit__(*exc)


def _changes(copy: Any, before: Mapping[str, Any], after: Mapping[str, Any]) -> Any:
    """Every difference in user data around the config actions, intended or not.

    It does not sort them into wanted and unwanted; that is the gate's job.
    """
    listed = [{"field": key, "before": old, "after": new}
              for key, (old, new) in diff(before, after).items()]
    return visible(copy, ApiResponse(200, listed)).body


def _path_problem(path: str, case: Case) -> str | None:
    if not isinstance(path, str) or not re.fullmatch(r"[!-~]+", path) or "#" in path:
        return "percent-encode spaces, '#' and special characters in the path"
    plain = unquote(path.split("?")[0])
    try:
        return action_problem(Action.api("POST", plain), case)
    except ValueError as error:
        return str(error)


def _get(path: Any, case: Case) -> ApiCall:
    if problem := _path_problem(path, case):
        raise _Invalid(problem)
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


_H, _P, _R = tuple[Hypothesis, ...], tuple[Prediction, ...], tuple[str, ...]
_PARAMETERS: dict[str, tuple[dict[str, Any], tuple[str, ...]]] = {
    "read_state": ({"path": str}, ("path",)),
    "check_symptom": ({"check": SymptomCheck, "hypotheses": _H}, ("check",)),
    "try_actions": (
        {"actions": tuple[Action, ...], "hypotheses": _H, "predictions": _P, "reads": _R},
        ("actions",)),
    "try_version_or_restart": (
        {"step": Action, "config_actions": tuple[Action, ...], "hypotheses": _H,
         "predictions": _P, "reads": _R}, ("step",)),
    "propose_verdict": ({"proposal": Proposal}, ("proposal",)),
}
