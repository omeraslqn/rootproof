"""K4: an agent that investigates copies through the five tools.

The model chooses checks, hypotheses, experiments, verdict and wording. Code
keeps the protocol: one experiment at a time, predictions first, registered
hypotheses filled in by id, a bounded history, and a conclusion before the model
calls run out. A request stopped here never reaches the tools and costs only the
model call. A definite proposal is never stopped: each one goes to the gate.
"""

from __future__ import annotations

import json
from typing import Any

from core import BudgetExceeded, Hypothesis, from_json

from .common import (
    CASE_TEMPLATE, KNOWLEDGE, SHORTENED_NOTE, case_message, compact, decode_bodies,
    json_proposal, only, shorten, text_call, with_arguments,
)

METHOD = """
# Your task
Investigate private copies of the installation with the tools, then propose a \
verdict. A gate in code repeats the decisive measurements on its own copies and \
accepts or rejects the proposal.
You have 10 experiments, 2 proposals and 25 replies. Every reply must contain a \
tool call. read_state costs no experiment, and one reply may contain several \
read_state calls. Send at most one experiment per reply, so that its result can \
guide the next one.
Every experiment starts from a fresh copy of the original state. Nothing \
carries over, so include all actions an experiment needs.

# Method
1. Read what you still need. Turn the complaint into a symptom check and confirm \
it with check_symptom. If the symptom is not present, the check does not capture \
the complaint yet: correct it before anything else. Later experiments use the \
last check that could be evaluated.
2. Register at least two rival hypotheses in the "hypotheses" field of an \
experiment. Each needs its own remedy: the same remedy under two ids is one \
explanation. Together they should imply different \
definite verdicts.
3. Before each try_actions or try_version_or_restart, record in "predictions" \
what the hypotheses expect: {"hypothesis_id": "h1", "expects_symptom": false} \
means that under h1 the symptom is gone after this experiment. Code compares \
predictions with the result. A match makes a hypothesis SUPPORTED, one miss \
makes it REFUTED for good, also under a new id. So predict only what follows \
from the hypothesis:
   - its own complete remedy removes the symptom;
   - MISCONFIGURATION: the newer version alone leaves the symptom;
   - TWO_CAUSES: each part alone leaves the symptom;
   - SOFTWARE_BUG: a restart alone leaves the symptom. It does not say whether \
some other change might also hide the symptom, so make no prediction there.
4. Choose the experiment whose result separates the remaining hypotheses best. \
An experiment for which all of them expect the same result decides little. \
Useful are: each remedy alone, the newer version alone, a restart alone, and \
both parts together if neither was enough.
5. After each result, say what it means for every hypothesis. If evidence \
contradicts one, drop it, or register a new one with "replaces" and test that. \
Do not defend a refuted explanation. symptom_present null means that nothing was \
measured: read "error", correct the request and repeat it. measurement_failed true means \
that the measurement failed, also in an automatic rerun: the result is evidence \
for nothing and changes no hypothesis, but the experiment is charged. Your own \
request may be the reason, so check it before you repeat it.
6. Look at "data_changes" after your remedy. If it lists a field you did not \
mean to change, send the object complete. Consider whether the remedy corrects \
the cause or only hides the symptom, and whether ordinary use would bring the \
symptom back.
7. Propose when the chosen hypothesis is SUPPORTED, its rival has been tested, \
and the controls in the verdict's definition were run. Keep in mind that a \
rejection is only useful while experiments and replies are left.

# Proposing
Call propose_verdict alone in a reply, with verdict, chosen_id, rival_id and \
draft_reply. Leave out "hypotheses" and "symptom_check": the hypotheses are \
filled in as you registered them under these ids, and so is the last check that \
worked. To change a remedy, register and test a new hypothesis.
If the gate rejects the proposal, read its reasons as questions about your \
evidence, investigate those, and do not send the same proposal again.
If the evidence does not decide between the explanations when the budget ends, \
propose NOT_PROVEN with a draft_reply that says what was tested and what is open.
"""

PROMPTS = {
    "system": KNOWLEDGE + METHOD,
    "case_template": CASE_TEMPLATE,
    "shortened_note": SHORTENED_NOTE,
    "no_tool_call": "Your reply contained no tool call, so nothing happened. Continue the "
    "investigation with a tool call, or finish with propose_verdict.",
    "wrap_up": "Few replies are left. Run only an experiment that is still decisive, then "
    "call propose_verdict.",
    "last_replies": "Only propose_verdict is available now. Propose what the evidence "
    "establishes, or NOT_PROVEN.",
    "no_experiments": "No experiments are left. Propose what the recorded evidence "
    "establishes, or NOT_PROVEN.",
    "rejected": "The gate rejected this proposal. 'failed' lists the checks that did not pass; "
    "OTHER_TIMES means that the remedy does not hold at another time of day. "
    "'unneeded_fields', if present, names parts the remedy does not need, and "
    "'changed_fields' names unwanted data changes. Investigate the reasons it gives with the "
    "remaining experiments before you propose again. If they cannot be resolved, propose "
    "NOT_PROVEN.",
    "gate_measurement": "The gate's measurement failed. This is no evidence for or against "
    "your proposal, and the proposal was given back. You may send it again.",
    "experiment_measurement": "The measurement failed, also in an automatic rerun. This is "
    "no evidence, and no hypothesis changes status because of it. The experiment was charged.",
    "not_charged": "This request was not charged.",
    "tool_failed": "The tool failed, so there is no result. The answer may have been too large: "
    "ask for less, for example a single object or a narrower query.",
    "one_experiment": "Not run and not charged: only one experiment per reply. Read the "
    "result of the first one, then decide.",
    "proposal_alone": "Not sent and not charged: propose_verdict must be the only call in a "
    "reply, after you have read all results.",
    "after_proposal": "Not run and not charged: read the gate's answer first.",
    "only_proposal": "Not run and not charged: only propose_verdict is available now.",
    "need_rivals": "Not run and not charged: register at least two rival hypotheses with "
    "different remedies first, in the 'hypotheses' field of this request.",
    "need_predictions": "Not run and not charged: record in 'predictions' what at least one "
    "hypothesis expects from this experiment.",
    "need_reply": "Not sent and not charged: 'draft_reply' is missing.",
}

DEFINITE = ("SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES")
EXPERIMENTS = ("check_symptom", "try_actions", "try_version_or_restart")
WRAP_UP_CALLS = 6  # from here on every result asks for a conclusion
LAST_CALLS = 2  # from here on only a proposal is possible: one, and one retry
FRESH_CHARS, OLD_CHARS = 16_000, 1_800  # limits for new and for older results
TURN_CHARS = 32_000  # new results of one reply share this
FRESH_TURNS = 3  # results of this many turns stay in full


def _dicts(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _definite(name: str, arguments: Any) -> bool:
    """A proposal that is not plainly NOT_PROVEN. Such a claim is always sent."""
    return name == "propose_verdict" and not (
        isinstance(arguments, dict) and arguments.get("verdict") == "NOT_PROVEN")


class _Agent:
    def __init__(self, case, tools, llm) -> None:
        self.tools, self.llm = tools, llm
        self.messages: list[dict] = [
            {"role": "system", "content": PROMPTS["system"]},
            {"role": "user", "content": case_message(case)},
        ]
        self.turns: list[dict[int, str]] = []  # per turn: message position -> full result
        self.registered: dict[str, dict] = {}
        self.status: dict[str, str] = {}
        self.check: dict | None = None
        self.budget: dict[str, int] = {}
        self.over = False

    # -- conversation

    def run(self) -> None:
        silent = False
        while not self.over:
            last = self.llm.calls_left <= LAST_CALLS
            tools = self.llm.tool_definitions
            # With no call left this raises BudgetExceeded. It passes through, so
            # that the runner records the cap as the reason for the end.
            reply = self.llm.chat(
                self.messages,
                tools=only(tools, "propose_verdict") if last else tools,
                tool_choice="required" if last or silent else "auto",
            )
            self.messages.append(reply.message)  # unchanged: may carry signatures
            silent = not reply.tool_calls
            if silent:
                self.messages.append({"role": "user", "content": self._answer_text(reply.text)})
            else:
                self._answer(reply.tool_calls, last)

    def _answer_text(self, text: str | None) -> str:
        """A definite proposal written as text is sent like any other."""
        data = json_proposal(text or "")
        if data is None or data["verdict"] not in DEFINITE:
            return PROMPTS["no_tool_call"]
        result = self._handle(text_call(data), [], False)
        return shorten(compact(self._annotate("propose_verdict", result)), FRESH_CHARS)

    def _answer(self, calls, last: bool) -> None:
        seen, full = [], {}
        limit = max(OLD_CHARS, min(FRESH_CHARS, TURN_CHARS // len(calls)))
        for call in calls:
            if self.over and not _definite(call.name, call.arguments):
                continue
            result = self._handle(call, seen, last)
            seen.append(call.name)
            text = compact(self._annotate(call.name, result))
            full[len(self.messages)] = text
            self.messages.append({"role": "tool", "tool_call_id": call.id,
                                  "content": shorten(text, limit)})
        self.turns.append(full)
        if len(self.turns) > FRESH_TURNS:
            for i, text in self.turns[-FRESH_TURNS - 1].items():
                self.messages[i] = {**self.messages[i], "content": shorten(text, OLD_CHARS)}

    def _annotate(self, name: str, result: dict) -> dict:
        left = self.llm.calls_left
        notices = []
        if name == "propose_verdict" and result.get("accepted") is False:
            failed = "MEASUREMENT" in (result.get("failed") or ())
            notices.append(PROMPTS["gate_measurement" if failed else "rejected"])
        if result.get("measurement_failed") is True:
            notices.append(PROMPTS["experiment_measurement"])
        if result.get("charged") is False:
            notices.append(PROMPTS["not_charged"])
        if left <= LAST_CALLS:
            notices.append(PROMPTS["last_replies"])
        elif self.budget.get("experiments") == 0:
            notices.append(PROMPTS["no_experiments"])
        elif left <= WRAP_UP_CALLS:
            notices.append(PROMPTS["wrap_up"])
        result = {**result, "model_calls_left": left}
        return {**result, "notice": " ".join(notices)} if notices else result

    # -- one tool call

    def _handle(self, call, seen: list[str], last: bool) -> dict:
        arguments = decode_bodies(call.arguments)
        if call.name == "propose_verdict" and isinstance(arguments, dict):
            nested = arguments.get("proposal")
            arguments = self._fill(nested if isinstance(nested, dict) else arguments)
        if refusal := self._refusal(call.name, arguments, seen, last):
            return {"error": PROMPTS[refusal], "hypothesis_status": self.status,
                    "budget_left": self.budget}
        result = self._run_tool(with_arguments(call, arguments))
        self._remember(call.name, arguments, result)
        return result

    def _run_tool(self, call) -> dict:
        try:
            text = self.llm.run_tool(call)
            try:
                result = json.loads(text)
            except ValueError:
                result = None
            return result if isinstance(result, dict) else {"result": text}
        except BudgetExceeded:
            raise
        except Exception as error:  # e.g. an answer too large to fetch or to parse
            if call.name == "propose_verdict":
                raise  # a fault of the gate is not the model's to repair
            return {"error": f"{PROMPTS['tool_failed']} ({type(error).__name__})",
                    "budget_left": self.budget}

    def _fill(self, proposal: dict) -> dict:
        """Add what the model left out of a definite proposal: hypotheses it
        registered under the ids it names, and the last check that worked. What
        the model did write is sent as it is."""
        if proposal.get("verdict") == "NOT_PROVEN":
            return proposal
        filled = dict(proposal)
        given = proposal.get("hypotheses") or []
        if isinstance(given, list) and all(isinstance(h, dict) for h in given):
            given = [h for h in given if set(h) != {"id"}]
            present = [h.get("id") for h in given]
            for i in (proposal.get("chosen_id"), proposal.get("rival_id")):
                if isinstance(i, str) and i in self.registered and i not in present:
                    given.append(self.registered[i])
                    present.append(i)
            filled["hypotheses"] = given
        if not filled.get("symptom_check") and self.check:
            filled["symptom_check"] = self.check
        return filled

    def _too_few_rivals(self, new: Any) -> bool:
        """Explanations are told apart by their remedy, not by their id."""
        try:
            remedies = {from_json(Hypothesis, h).remedy.signature
                        for h in [*self.registered.values(), *(new or [])]}
        except (ValueError, TypeError, AttributeError, KeyError):
            return False  # malformed: the tool says what is wrong
        return len(remedies) < 2

    def _refusal(self, name: str, arguments: Any, seen: list[str], last: bool) -> str | None:
        """Name of the message for a request that breaks the protocol. Requests
        that are malformed go through, and the tool reports the mistake."""
        if _definite(name, arguments):
            return None
        if "propose_verdict" in seen:
            return "after_proposal"
        if last and name != "propose_verdict":
            return "only_proposal"
        if name in EXPERIMENTS and any(n in EXPERIMENTS for n in seen):
            return "one_experiment"
        if name == "propose_verdict" and seen:
            return "proposal_alone"
        if not isinstance(arguments, dict):
            return None
        if name in ("try_actions", "try_version_or_restart"):
            if self._too_few_rivals(arguments.get("hypotheses")):
                return "need_rivals"
            if not arguments.get("predictions"):
                return "need_predictions"
        # A missing text must not cost the last chance to end with a verdict.
        if name == "propose_verdict" and not arguments.get("draft_reply") \
                and self.llm.calls_left > 0:
            return "need_reply"
        return None

    def _remember(self, name: str, arguments: Any, result: dict) -> None:
        if isinstance(result.get("budget_left"), dict):
            self.budget = result["budget_left"]
        if name == "propose_verdict":
            self.over = (self.over or result.get("accepted") is True
                         or self.budget.get("proposals") == 0)
            return
        if name not in EXPERIMENTS or not isinstance(arguments, dict):
            return
        failed = result.get("measurement_failed") is True
        if isinstance(result.get("hypothesis_status"), dict):
            old = self.status if failed else {}
            self.status = result["hypothesis_status"] = {**result["hypothesis_status"], **old}
            for hypothesis in _dicts(arguments.get("hypotheses")):
                if hypothesis.get("id") in self.status:
                    self.registered.setdefault(hypothesis["id"], hypothesis)
        if name == "check_symptom" and result.get("symptom_present") is not None and not failed:
            self.check = arguments.get("check")


def run(case, tools, llm) -> None:
    _Agent(case, tools, llm).run()
