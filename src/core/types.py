"""Shared vocabulary for arms, toolbox and gate. Standard library only.

An *arm* receives a `Case` and a `Toolbox`, investigates, and submits a
`Proposal`. An arm never decides the final verdict: the *gate* repeats the
decisive measurements on fresh copies and accepts or rejects the proposal.

How to use this as an arm author
--------------------------------
1. Read `Case`: complaint, installed version, state dump, open page. The API is
   described in `core.api_reference.API_REFERENCE`.
2. Write a `SymptomCheck` that turns the complaint into something executable,
   and confirm on an untouched copy that the symptom is present.
3. State at least two rival `Hypothesis` objects, each with the remedy that
   would cure the symptom if it were true. Pass what each of them predicts
   together with the experiment, so it is recorded before the result.
4. Run experiments. Every experiment starts from its own fresh copy, so
   nothing carries over from one experiment to the next.
5. Submit a `Proposal`. If it is rejected you get `GateFeedback`; investigate
   further if budget remains. Otherwise the outcome is `NOT_PROVEN`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol
from urllib.parse import unquote


class Verdict(str, Enum):
    """The four possible outcomes. The first three are *definite* verdicts.

    SOFTWARE_BUG: with the same data and settings, the newer version alone
        removes the symptom; restarting the installed version does not.
    MISCONFIGURATION: correcting one setting or one kind of usage removes the
        symptom on the installed version; the newer version alone does not.
    TWO_CAUSES: two remedies are both needed. Neither is enough alone, together
        they are. Two remedies that each work alone are not two causes.
    NOT_PROVEN: the evidence does not establish any of the above.
    """

    SOFTWARE_BUG = "SOFTWARE_BUG"
    MISCONFIGURATION = "MISCONFIGURATION"
    TWO_CAUSES = "TWO_CAUSES"
    NOT_PROVEN = "NOT_PROVEN"

    @property
    def definite(self) -> bool:
        return self is not Verdict.NOT_PROVEN


# --- talking to the application -------------------------------------------


@dataclass(frozen=True)
class ApiCall:
    """One HTTP call. `path` is relative to the API root and starts with '/'.

    Percent-encode query values. Authentication is added by the environment;
    never put credentials here.
    """

    method: str
    path: str
    body: Any = None

    def __post_init__(self) -> None:
        if self.method not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            raise ValueError(f"unsupported method: {self.method!r}")
        path = self.path.split("?")[0]
        if not path.startswith("/") or path.startswith("//") or ".." in path:
            raise ValueError(f"path must be relative to the API root: {self.path!r}")


@dataclass(frozen=True)
class ApiResponse:
    status: int
    body: Any = None


class Op(str, Enum):
    EQ = "eq"
    NE = "ne"
    LT = "lt"
    GT = "gt"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    LEN_EQ = "len_eq"


@dataclass(frozen=True)
class Condition:
    """A test on the response of step number `step` (0-based).

    `path` is "status" for the HTTP status, "body" for the whole body, or
    "body." plus dot-separated keys, list indexes, or "*" for every item of a
    list. Example: "body.*.name" is the list of all names.
    """

    step: int
    path: str
    op: Op
    value: Any


@dataclass(frozen=True)
class SymptomCheck:
    """An executable form of the complaint.

    The steps run in order on a copy. The symptom is present when *all*
    conditions hold. Steps may change state, because the copy is discarded.
    Describe the customer's problem, not only an error message: a silent
    failure is still a failure.

    The gate does not trust this check. It measures the symptom with its own.
    """

    description: str
    steps: tuple[ApiCall, ...]
    present_when: tuple[Condition, ...]

    def __post_init__(self) -> None:
        if not self.steps or not self.present_when:
            raise ValueError("a symptom check needs steps and conditions")
        if any(not 0 <= c.step < len(self.steps) for c in self.present_when):
            raise ValueError("a condition refers to a step that does not exist")


# --- actions and remedies ---------------------------------------------------


class ActionKind(str, Enum):
    API = "API"  # a state-changing API call
    SERVER_SETTING = "SERVER_SETTING"  # set a server setting, then restart
    VERSION = "VERSION"  # start the same data with another version
    RESTART = "RESTART"  # stop and start, nothing else


class Tag(str, Enum):
    CONFIG = "CONFIG"  # settings, data or usage
    VERSION = "VERSION"
    CONTROL = "CONTROL"  # a restart: a control experiment, never a remedy


@dataclass(frozen=True)
class Action:
    """One change to a copy. Use the constructors `api`, `server_setting`,
    `version` and `restart` instead of filling the fields by hand."""

    kind: ActionKind
    call: ApiCall | None = None
    name: str | None = None
    value: str | None = None

    def __post_init__(self) -> None:
        filled = (self.call is not None, self.name is not None, self.value is not None)
        expected = {
            ActionKind.API: (True, False, False),
            ActionKind.SERVER_SETTING: (False, True, True),
            ActionKind.VERSION: (False, False, True),
            ActionKind.RESTART: (False, False, False),
        }[self.kind]
        if filled != expected:
            raise ValueError(f"wrong fields for a {self.kind.value} action")
        if self.call is not None and self.call.method == "GET":
            raise ValueError("a GET call changes nothing, so it is not an action")

    @staticmethod
    def api(method: str, path: str, body: Any = None) -> Action:
        return Action(ActionKind.API, call=ApiCall(method, path, body))

    @staticmethod
    def server_setting(name: str, value: str) -> Action:
        """Only names listed in `Case.server_settings` are accepted."""
        return Action(ActionKind.SERVER_SETTING, name=name, value=value)

    @staticmethod
    def version(value: str) -> Action:
        return Action(ActionKind.VERSION, value=value)

    @staticmethod
    def restart() -> Action:
        return Action(ActionKind.RESTART)

    @property
    def tag(self) -> Tag:
        if self.kind is ActionKind.VERSION:
            return Tag.VERSION
        return Tag.CONTROL if self.kind is ActionKind.RESTART else Tag.CONFIG

    @property
    def component(self) -> str:
        """What this action changes, derived by code rather than declared.

        API calls that differ only in numeric ids share a component, so doing
        the same kind of change to several items counts as one remedy part.
        """
        if self.call is not None:
            path = self.call.path.split("?")[0].rstrip("/")
            return "api:" + re.sub(r"/-?\d+(?=/|$)", "/{id}", path)
        if self.kind is ActionKind.SERVER_SETTING:
            return f"server:{self.name}"
        return self.kind.value.lower()

    @property
    def signature(self) -> str:
        """Same change, same text: ignores key order, encoding and 'v2' / '2'."""
        if self.call is not None:
            path = unquote(self.call.path).rstrip("/")
            return f"{self.call.method} {path} {json.dumps(self.call.body, sort_keys=True)}"
        value = (self.value or "").strip()
        if self.kind is ActionKind.VERSION:
            value = value.removeprefix("v")
        return f"{self.component}={value}"


@dataclass(frozen=True)
class Remedy:
    """Everything the customer would have to do, in order.

    The gate groups actions into parts by `Action.component`. A component that
    cannot run without another one (its calls fail alone) is a dependent step
    and joins that part. One part fits a single-cause verdict and two parts fit
    TWO_CAUSES. Every call must succeed. Leave out every step and every changed
    field that is not needed: they are rejected, and so is any setting that
    changes without being named in a request body (for example reset by
    omission). An extra step is fine only if it could replace a needed one.
    Config actions are applied before a version change.
    """

    actions: tuple[Action, ...]

    def __post_init__(self) -> None:
        if not self.actions:
            raise ValueError("a remedy needs at least one action")
        if any(a.tag is Tag.CONTROL for a in self.actions):
            raise ValueError("a restart is a control, not a remedy")
        if sum(a.tag is Tag.VERSION for a in self.actions) > 1:
            raise ValueError("a remedy may change the version only once")

    @property
    def signature(self) -> frozenset[str]:
        return frozenset(a.signature for a in self.actions)

    def components(self) -> dict[str, tuple[Action, ...]]:
        """Actions grouped by component, version change last."""
        grouped: dict[str, tuple[Action, ...]] = {}
        for action in sorted(self.actions, key=lambda a: a.tag is Tag.VERSION):
            grouped[action.component] = grouped.get(action.component, ()) + (action,)
        return grouped


# --- what an arm sees -------------------------------------------------------


@dataclass(frozen=True)
class Case:
    """Everything an arm is told. Every arm gets the same content.

    case_id: neutral label without meaning.
    complaint: the customer's words.
    now: time on the application's clock (ISO 8601, UTC). Use this instead of
        today's date. Every copy starts at this time.
    customer_facts: things support would know about the customer.
    open_page: the read calls the customer's open page makes, in order. Query
        parameters belong to that page and are not stored on the server.
    state: dump of the untouched copy, API path -> response body, collected
        with the same recipe for every case. Bulky fields are left out and
        named under "omitted_fields"; `read_state` can fetch single objects.
    server_settings: server settings an administrator could read or change.
    """

    case_id: str
    complaint: str
    installed_version: str
    available_versions: tuple[str, ...]
    now: str
    customer_facts: tuple[str, ...] = ()
    open_page: tuple[ApiCall, ...] = ()
    state: Mapping[str, Any] = field(default_factory=dict)
    server_settings: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Hypothesis:
    """A possible explanation. It is never edited: to revise one, add a new
    hypothesis and name the old one in `replaces`.

    Its identity is `signature`: the implied verdict plus the remedy. Repeating
    a refuted hypothesis under another id or in other words changes nothing. A
    refutation belongs to the symptom check it was measured with.
    """

    id: str
    statement: str
    implies: Verdict
    remedy: Remedy
    replaces: str | None = None

    @property
    def signature(self) -> tuple[Verdict, frozenset[str]]:
        return (self.implies, self.remedy.signature)


class HypothesisStatus(str, Enum):
    """Set by code from predictions and results, never by an arm."""

    OPEN = "OPEN"  # no prediction tested yet
    SUPPORTED = "SUPPORTED"  # every tested prediction came true
    REFUTED = "REFUTED"  # a prediction failed with the check in use


@dataclass(frozen=True)
class Prediction:
    """What a hypothesis expects from the experiment it is submitted with."""

    hypothesis_id: str
    expects_symptom: bool


@dataclass(frozen=True)
class ExperimentResult:
    """symptom_present is None when the check could not be evaluated; `error`
    then says why, and no hypothesis changes status."""

    experiment_id: str
    actions: tuple[Action, ...]
    symptom_present: bool | None
    action_responses: tuple[ApiResponse, ...] = ()
    check_responses: tuple[ApiResponse, ...] = ()
    reads: Mapping[str, Any] = field(default_factory=dict)
    hypothesis_status: Mapping[str, HypothesisStatus] = field(default_factory=dict)
    error: str | None = None


@dataclass(frozen=True)
class Proposal:
    """A verdict with what the gate needs to test it.

    A definite verdict names two hypotheses: the chosen one, whose remedy is
    the proposed remedy, and the best rival. The rival must imply another
    verdict, change something else and really have an effect. It may turn out
    to work; that alone does not sink a correct verdict.

    An arm that can run experiments must have tested both: the chosen
    hypothesis has to be SUPPORTED and the rival must not be OPEN.
    `draft_reply` is stored for review; customers get text built by code.
    """

    verdict: Verdict
    hypotheses: tuple[Hypothesis, ...] = ()
    chosen_id: str | None = None
    rival_id: str | None = None
    symptom_check: SymptomCheck | None = None
    draft_reply: str = ""

    def _find(self, hypothesis_id: str | None) -> Hypothesis | None:
        return next((h for h in self.hypotheses if h.id == hypothesis_id), None)

    @property
    def chosen(self) -> Hypothesis | None:
        return self._find(self.chosen_id)

    @property
    def rival(self) -> Hypothesis | None:
        return self._find(self.rival_id)

    def problems(self, case: Case) -> tuple[str, ...]:
        """Formal gaps that make a definite verdict untestable."""
        if not self.verdict.definite:
            return ()
        ids = [h.id for h in self.hypotheses]
        if len(set(ids)) != len(ids):
            return ("two hypotheses share an id",)
        if self.chosen is None or self.rival is None:
            return ("chosen or rival hypothesis is not listed",)
        found = []
        if self.chosen.implies is not self.verdict:
            found.append("chosen hypothesis implies another verdict")
        if not self.rival.implies.definite or self.rival.implies is self.verdict:
            found.append("rival hypothesis must imply another definite verdict")
        if set(self.chosen.remedy.components()) == set(self.rival.remedy.components()):
            found.append("rival remedy changes the same thing as the remedy")
        for hypothesis in (self.chosen, self.rival):
            for action in hypothesis.remedy.actions:
                if problem := action_problem(action, case):
                    found.append(f"{hypothesis.id}: {problem}")
        return tuple(found)


def action_problem(action: Action, case: Case) -> str | None:
    """Why an action is not allowed or cannot change anything, if so."""
    if action.kind is ActionKind.VERSION:
        if action.value == case.installed_version:
            return "this version is already installed"
        if action.value not in case.available_versions:
            return "this version is not available"
    if action.kind is ActionKind.SERVER_SETTING:
        if action.name not in case.server_settings:
            return "unknown server setting"
        if action.value == case.server_settings[action.name]:
            return "the server setting already has this value"
    if action.call is not None and re.match(r"/(login|register|token)", action.call.path):
        return "accounts and sessions are off limits"
    return None


# --- gate -------------------------------------------------------------------


@dataclass(frozen=True)
class ProbeResult:
    """One measurement of one copy by the gate's own hand-written functions.

    It reports observations and holds no verdict. Arms never see it.
    """

    symptom_present: bool
    goal_achieved: bool  # the customer can do what they were trying to do
    rule_intact: bool  # the rule complained about is unchanged and enforced; gate-only
    healthy_ok: bool  # unrelated examples that worked before still work
    details: Mapping[str, Any] = field(default_factory=dict)


class CheckCode(str, Enum):
    MEASUREMENT = "MEASUREMENT"  # a measurement failed twice; says nothing about the proposal
    FORM = "FORM"
    HYPOTHESIS = "HYPOTHESIS"
    RIVAL = "RIVAL"
    ACTIONS = "ACTIONS"
    MINIMAL = "MINIMAL"
    OTHER_TIMES = "OTHER_TIMES"
    SYMPTOM_BEFORE = "SYMPTOM_BEFORE"
    SYMPTOM_AFTER = "SYMPTOM_AFTER"
    GOAL = "GOAL"
    RULE = "RULE"
    DATA = "DATA"
    HEALTHY = "HEALTHY"
    # The controls below decide between verdicts. Arms only ever see VERDICT.
    PARTS = "PARTS"
    RESTART_ONLY = "RESTART_ONLY"
    VERSION_ONLY = "VERSION_ONLY"
    EACH_PART_ALONE = "EACH_PART_ALONE"
    RIVAL_SUFFICIENT = "RIVAL_SUFFICIENT"
    FACTS = "FACTS"  # a changed setting was not wrong for this customer, or still is
    VERDICT = "VERDICT"


# RULE is hidden too: a rule may already misbehave before any remedy, and naming
# it would tell an arm which kind of case it is looking at.
_HIDDEN = {
    CheckCode.RULE,
    CheckCode.PARTS,
    CheckCode.RESTART_ONLY,
    CheckCode.VERSION_ONLY,
    CheckCode.EACH_PART_ALONE,
    CheckCode.RIVAL_SUFFICIENT,
    CheckCode.FACTS,
}

FEEDBACK_TEXT = {
    CheckCode.MEASUREMENT: "A measurement failed, so the proposal was not judged. "
    "This does not use up a proposal.",
    CheckCode.FORM: "The proposal is incomplete or malformed.",
    CheckCode.HYPOTHESIS: "Your recorded predictions do not back this choice: the chosen "
    "hypothesis must be supported and the rival tested, exactly as registered.",
    CheckCode.RIVAL: "The rival remedy is not a genuine alternative: it fails or has no effect.",
    CheckCode.ACTIONS: "A step of the remedy does not succeed.",
    CheckCode.MINIMAL: "The remedy contains a change that is not needed.",
    CheckCode.OTHER_TIMES: "The remedy does not work at other times of the same day.",
    CheckCode.SYMPTOM_BEFORE: "The symptom could not be reproduced reliably before the remedy.",
    CheckCode.SYMPTOM_AFTER: "The symptom is not reliably gone after the remedy.",
    CheckCode.GOAL: "The customer still cannot do what they were trying to do.",
    CheckCode.DATA: "The remedy alters customer data or a setting it does not name.",
    CheckCode.HEALTHY: "Something that worked before no longer works.",
    CheckCode.VERDICT: "The gate's controls do not support this verdict with this remedy: "
    "it may only hide the symptom, or another verdict may fit.",
}


@dataclass(frozen=True)
class GateCheck:
    code: CheckCode
    passed: bool
    detail: str = ""  # for the run record only


class RivalOutcome(str, Enum):
    NO_EFFECT = "NO_EFFECT"  # the symptom stays
    WORKAROUND = "WORKAROUND"  # hides the symptom, or is not needed for the cure
    ALTERNATIVE = "ALTERNATIVE"  # also a clean remedy; reported to the reviewer
    UNSTABLE = "UNSTABLE"  # repeats disagree


class Durability(str, Enum):
    """Does the cure last under continued normal use? Never changes a verdict,
    but the customer's reply must say it."""

    NOT_TESTED = "NOT_TESTED"
    HOLDS = "HOLDS"
    RETURNS = "RETURNS"  # the symptom comes back: a temporary remedy


@dataclass(frozen=True)
class GateFeedback:
    """All an arm learns from the gate. It never says which verdict would
    pass, what a control measured, or how the rival remedy behaved. VERDICT is
    reported only when no other check failed. For DATA and MINIMAL the
    message names the fields that the arm's own remedy should have left alone."""

    accepted: bool
    failed: tuple[CheckCode, ...]
    messages: tuple[str, ...]
    proposals_left: int


@dataclass(frozen=True)
class GateResult:
    """Full result for the run record. Arms only receive `feedback()`."""

    proposed: Verdict
    checks: tuple[GateCheck, ...]
    rival_outcome: RivalOutcome | None = None
    migration_effect: Mapping[str, Any] | None = None
    durability: Durability = Durability.NOT_TESTED
    lasting_remedy: Remedy | None = None  # measured replacement, if RETURNS
    spare_actions: tuple[Action, ...] = ()  # accepted extras: each could replace a needed step
    remedy_changes: Mapping[str, Any] | None = None  # full before/after diff
    changed_fields: tuple[str, ...] = ()  # why DATA failed, e.g. "project.colour"
    unneeded_fields: tuple[str, ...] = ()  # why MINIMAL failed, if a field was the reason

    @property
    def accepted(self) -> bool:
        """A definite verdict without any check is never accepted."""
        if not self.proposed.definite:
            return True
        return bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def measurement_failed(self) -> bool:
        """Not a decision: whoever counts proposals must give this one back."""
        return any(c.code is CheckCode.MEASUREMENT and not c.passed for c in self.checks)

    @property
    def final_verdict(self) -> Verdict:
        return self.proposed if self.accepted else Verdict.NOT_PROVEN

    def feedback(self, proposals_left: int) -> GateFeedback:
        failed: list[CheckCode] = []
        if not self.accepted:
            open_codes = [c.code for c in self.checks if not c.passed and c.code not in _HIDDEN]
            failed = list(dict.fromkeys(open_codes)) or [CheckCode.VERDICT]
        messages = [FEEDBACK_TEXT[c] for c in failed]
        # Say what the arm's own request did; this tells nothing about the verdict.
        for code, label, names in ((CheckCode.DATA, "Changed", self.changed_fields),
                                   (CheckCode.MINIMAL, "Not needed", self.unneeded_fields)):
            if code in failed and names:
                more = f" and {len(names) - 10} more" if len(names) > 10 else ""
                messages[failed.index(code)] += f" {label}: {', '.join(names[:10])}{more}"
        return GateFeedback(self.accepted, tuple(failed), tuple(messages), proposals_left)


# --- the arm's tools --------------------------------------------------------


class Toolbox(Protocol):
    """The only five tools an arm has. The toolbox writes the run record and
    counts the budget; arms do neither.

    One experiment = one budget unit, spent before its fresh copy starts and
    never given back. A failed measurement is repeated once on another copy at
    no cost; if that fails too, the unit stays spent. Only a request turned back
    before anything runs is free, a limited number of times. Reading state is
    free, also up to a limit. Each submitted proposal costs one proposal unit,
    which is given back only if the gate could not measure. When a budget is
    empty the tool raises `BudgetExceeded`.

    `hypotheses` registers new hypotheses; `predictions` is recorded before the
    copy starts and compared with the result by code.
    """

    def read_state(self, path: str) -> ApiResponse:
        """GET one API path from the untouched copy."""
        ...

    def check_symptom(
        self,
        check: SymptomCheck,
        hypotheses: tuple[Hypothesis, ...] = (),
    ) -> ExperimentResult:
        """Run the check on an untouched copy. The last check that ran without
        an error is the one used by later experiments."""
        ...

    def try_actions(
        self,
        actions: tuple[Action, ...],
        hypotheses: tuple[Hypothesis, ...] = (),
        predictions: tuple[Prediction, ...] = (),
        reads: tuple[str, ...] = (),
    ) -> ExperimentResult:
        """Apply CONFIG actions to a fresh copy, GET `reads`, run the check."""
        ...

    def try_version_or_restart(
        self,
        step: Action,
        config_actions: tuple[Action, ...] = (),
        hypotheses: tuple[Hypothesis, ...] = (),
        predictions: tuple[Prediction, ...] = (),
        reads: tuple[str, ...] = (),
    ) -> ExperimentResult:
        """Apply `config_actions`, then one VERSION or RESTART step, to a fresh
        copy, GET `reads`, run the check."""
        ...

    def propose_verdict(self, proposal: Proposal) -> GateFeedback:
        """Send a proposal to the gate. NOT_PROVEN ends the run."""
        ...
