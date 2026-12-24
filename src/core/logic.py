"""Pure helpers: check evaluation, output filter, budget, hypothesis ledger."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .types import (
    ApiResponse,
    Condition,
    Hypothesis,
    HypothesisStatus,
    Op,
    Prediction,
    Proposal,
    SymptomCheck,
)


class CheckError(Exception):
    """The check cannot be evaluated. This is not the same as 'no symptom'."""


def _select(value: Any, keys: list[str]) -> Any:
    for i, key in enumerate(keys):
        if key == "*":
            if value is None:
                return []
            if not isinstance(value, list):
                raise CheckError("'*' needs a list")
            return [_select(item, keys[i + 1 :]) for item in value]
        try:
            value = value[int(key)] if isinstance(value, list) else value[key]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise CheckError(f"no value at {key!r}") from exc
    return value


def condition_holds(condition: Condition, responses: Sequence[ApiResponse]) -> bool:
    response = responses[condition.step]
    root, *keys = condition.path.split(".")
    if root == "status" and not keys:
        actual: Any = response.status
    elif root == "body":
        actual = _select(response.body, keys)
    else:
        raise CheckError(f"bad path: {condition.path!r}")
    op, expected = condition.op, condition.value
    try:
        if op is Op.EQ:
            return actual == expected
        if op is Op.NE:
            return actual != expected
        if op is Op.LT:
            return actual < expected
        if op is Op.GT:
            return actual > expected
        # The API may send null for an empty list.
        items = [] if actual is None else actual
        if op is Op.LEN_EQ:
            return len(items) == expected
        return (expected in items) == (op is Op.CONTAINS)
    except TypeError as exc:
        raise CheckError(f"cannot compare: {exc}") from exc


def symptom_present(check: SymptomCheck, responses: Sequence[ApiResponse]) -> bool:
    if len(responses) != len(check.steps):
        raise CheckError("not every step has a response")
    # Evaluate all conditions, so a broken one is never hidden by a false one.
    return all([condition_holds(c, responses) for c in check.present_when])


_SECRET_KEYS = {"password", "token", "old_password", "new_password", "secret", "frontend_url"}


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: "<redacted>" if k.lower() in _SECRET_KEYS else _redact(v) for k, v in value.items()
        }
    if isinstance(value, str):
        return re.sub(r"127\.0\.0\.1:\d+", "<host>", value)
    return [_redact(v) for v in value] if isinstance(value, list) else value


# Bulky fields left out of summaries, the same list for every case.
BULKY_FIELDS = frozenset(
    "assignees attachments background_blur_hash background_information buckets created_by "
    "cover_image_attachment_id end_date frontend_settings hex_color is_favorite is_unread "
    "labels max_permission owner percent_done reactions related_tasks reminders repeat_after "
    "repeat_mode start_date subscription updated".split()
)


def summarise(body: Any) -> dict[str, Any]:
    """Drop bulky fields and say which ones were dropped."""
    omitted: set[str] = set()

    def keep(value: Any) -> Any:
        if isinstance(value, list):
            return [keep(v) for v in value]
        if not isinstance(value, dict):
            return value
        omitted.update(BULKY_FIELDS & value.keys())
        return {k: keep(v) for k, v in value.items() if k not in BULKY_FIELDS}

    summary = keep(body)
    return {"omitted_fields": sorted(omitted), "summary": summary}


def visible_response(
    status: int, body: Any, max_chars: int = 20_000, always_summarise: bool = False
) -> ApiResponse:
    """The only form in which an application response may reach an arm.

    Passes on status and redacted body. There is no parameter for headers,
    folders, server logs or environment records, and local addresses are
    masked. A long body is summarised, and cut only if that is not enough; both
    are marked. Evaluate symptom checks on the full body, before calling this.
    `Case.state` is built with `always_summarise=True`.
    """
    body = _redact(body)
    size = len(json.dumps(body, ensure_ascii=False))
    if always_summarise or size > max_chars:
        body = summarise(body)
        text = json.dumps(body, ensure_ascii=False)
        if len(text) > max_chars:
            body = {"truncated": True, "total_chars": size, "start": text[:max_chars]}
    return ApiResponse(status, body)


class BudgetExceeded(Exception):
    pass


@dataclass
class Budget:
    """Counts experiments (fresh copies) and proposals. Measurements made by
    the gate itself are not charged to the arm."""

    max_experiments: int
    max_proposals: int
    experiments: int = 0
    proposals: int = 0

    def spend_experiment(self) -> None:
        if self.experiments >= self.max_experiments:
            raise BudgetExceeded("no experiments left")
        self.experiments += 1

    def refund_experiment(self) -> None:
        """Only for environment faults, never for an arm's own mistake."""
        if self.experiments == 0:
            raise ValueError("nothing to refund")
        self.experiments -= 1

    def spend_proposal(self) -> None:
        if self.proposals >= self.max_proposals:
            raise BudgetExceeded("no proposals left")
        self.proposals += 1

    def refund_proposal(self) -> None:
        """Only when the gate could not measure (`GateResult.measurement_failed`)."""
        if self.proposals == 0:
            raise ValueError("nothing to refund")
        self.proposals -= 1

    @property
    def proposals_left(self) -> int:
        return self.max_proposals - self.proposals


class HypothesisLedger:
    """Keeps hypotheses and derives their status from recorded predictions.

    Status belongs to `Hypothesis.signature` (implied verdict + remedy), so a
    refuted explanation stays refuted under a new id or new wording.

    A refutation belongs to the symptom check it was measured with. This class
    knows no checks: it treats all results as measured with one. The tools use
    `toolbox.evidence.CheckedLedger`, which keeps the results of each check apart.
    """

    def __init__(self) -> None:
        self.hypotheses: dict[str, Hypothesis] = {}
        self._status: dict[Any, HypothesisStatus] = {}
        self._pending: dict[str, tuple[Prediction, ...]] = {}
        self._closed: set[str] = set()

    @property
    def status(self) -> dict[str, HypothesisStatus]:
        return {i: self._status[h.signature] for i, h in self.hypotheses.items()}

    def add(self, hypothesis: Hypothesis) -> None:
        known = self.hypotheses.get(hypothesis.id)
        if known == hypothesis:
            return
        if known is not None:
            raise ValueError(f"hypothesis {hypothesis.id!r} exists; add a new one to revise it")
        if hypothesis.replaces is not None and hypothesis.replaces not in self.hypotheses:
            raise ValueError(f"unknown hypothesis: {hypothesis.replaces!r}")
        self.hypotheses[hypothesis.id] = hypothesis
        self._status.setdefault(hypothesis.signature, HypothesisStatus.OPEN)

    def predict(self, experiment_id: str, predictions: tuple[Prediction, ...]) -> None:
        """Call before the experiment starts."""
        if experiment_id in self._closed or experiment_id in self._pending:
            raise ValueError("predictions must be recorded once, before the result")
        for p in predictions:
            if p.hypothesis_id not in self.hypotheses:
                raise ValueError(f"unknown hypothesis: {p.hypothesis_id!r}")
        signatures = [self.hypotheses[p.hypothesis_id].signature for p in predictions]
        if len(set(signatures)) != len(signatures):
            raise ValueError("one prediction per hypothesis")
        self._pending[experiment_id] = predictions

    def observe(self, experiment_id: str, present: bool | None) -> None:
        """Compare with the result. None (no measurement) changes nothing."""
        if experiment_id in self._closed:
            raise ValueError("this experiment already has a result")
        self._closed.add(experiment_id)
        for p in self._pending.pop(experiment_id, ()):
            signature = self.hypotheses[p.hypothesis_id].signature
            if present is None or self._status[signature] is HypothesisStatus.REFUTED:
                continue
            matched = p.expects_symptom == present
            self._status[signature] = (
                HypothesisStatus.SUPPORTED if matched else HypothesisStatus.REFUTED
            )

    def problems(self, proposal: Proposal) -> tuple[str, ...]:
        """Why the recorded evidence does not back a definite proposal."""
        if not proposal.verdict.definite:
            return ()
        found = []
        for role, hypothesis in (("chosen", proposal.chosen), ("rival", proposal.rival)):
            if hypothesis is None or self.hypotheses.get(hypothesis.id) != hypothesis:
                found.append(f"{role} hypothesis differs from the registered one")
                continue
            status = self._status[hypothesis.signature]
            if status is HypothesisStatus.OPEN:
                found.append(f"{role} hypothesis was never tested")
            elif role == "chosen" and status is HypothesisStatus.REFUTED:
                found.append("chosen hypothesis was refuted")
        return tuple(found)

    def refuted_lookalikes(self, hypothesis: Hypothesis) -> tuple[str, ...]:
        """Refuted hypotheses with the same verdict that change the same kind of
        thing with other values. Not proof of a repeat: listed for human review."""
        kind = set(hypothesis.remedy.components())
        return tuple(
            i
            for i, h in self.hypotheses.items()
            if self._status[h.signature] is HypothesisStatus.REFUTED
            and h.signature != hypothesis.signature
            and h.implies is hypothesis.implies
            and set(h.remedy.components()) == kind
        )
