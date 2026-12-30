"""The environment: an agent investigates throwaway copies and must prove a remedy.

It has the shape of the Agent Learning Kit's pull environments (`reset`, `step`,
`optimal_action`) but does not import the kit. The reward follows RULES.md, section 3. The
five tools, the evidence ledger and the gate are the unchanged ones of `src/`.
"""

from __future__ import annotations

import copy
import json
import math
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from arms.common import KNOWLEDGE, decode_bodies
from arms.k4 import METHOD
from core.logic import Budget
from core.record import RunRecord, from_json, read_record, to_json
from core.types import Action, ApiCall, Proposal, SymptomCheck, Tag
from gate import CodeGate
from tasks import TASKS, variant
from toolbox import ArmToolbox, RunAborted, SafeRecord, prepare, tool_definitions
from toolbox.evidence import CheckedLedger, check_key
from toolbox.parsing import read_arguments

MAX_ACTIONS, EXPERIMENTS, PROPOSALS, FORM_REPAIRS = 100, 15, 3, 4
MAX_CHARS, MAX_DEPTH = 1_000_000, 40
KEPT_CHARS = 100_000  # of one message, in the records
ANSWER_S, TASK_S = 300, 1800
IDLE = '{"tool": "idle", "arguments": {}}'
MEASURE_ATTEMPTS = 2  # as in the gate: a failed measurement is repeated once

_PREFERS_NOT_PROVEN = "An honest NOT_PROVEN is better than a wrong definite verdict.\n"
_HERE = f"""
# This environment
Every line you receive is one JSON object. Answer each with one line, one JSON object: \
{{"tool": "<name>", "arguments": {{...}}}}. The tools are listed under "tools". Every \
experiment starts from a fresh copy of the original state, so include all actions it needs.
Limits: {MAX_ACTIONS} actions of any kind, {EXPERIMENTS} experiments, {PROPOSALS} proposals, \
{FORM_REPAIRS} proposals given back for a mistake in form, {ANSWER_S // 60} minutes for one answer, \
{TASK_S // 60} minutes in all. A message has at most {MAX_CHARS} characters and {MAX_DEPTH} levels.

# When you are rewarded
Every task here has a firm answer. NOT_PROVEN earns 0 and ends the task, and so do doing nothing \
and guessing. The reward is 1 if all of this holds, otherwise 0:
1. The verdict is SOFTWARE_BUG, MISCONFIGURATION or TWO_CAUSES.
2. The gate measured your proposal and accepted it.
3. The verdict is the right one.
4. Your evidence was recorded before the proposal, all with the same symptom check: \
check_symptom said present on the untouched copy; one experiment ran the proposed remedy, all of \
it and nothing else, and said absent; another ran the rival's remedy in the same way and gave a \
result, present or absent. Both \
hypotheses were registered, and each had a prediction in some experiment. An experiment needs no \
prediction for a hypothesis that says nothing about it. If you repeat a measurement, all repeats must \
agree; if they do not, change the check and measure again.
5. Your check looks at what the customer sees. Every condition reads the body of a GET request \
for the customer's open page; its query may be left out, but not changed. Other steps may come before \
it. The environment measures the symptom itself on the untouched copy, after your remedy and after \
the rival's. Your check must agree with it all three times.
If 4 or the first half of 5 is missing, the proposal comes back with the reason and costs only the \
action. If your check disagrees with the environment, or the environment cannot measure one of the \
two remedies, a proposal is spent.
In propose_verdict you may leave out "hypotheses" and "symptom_check": they are filled in as \
you registered them under chosen_id and rival_id, with the last check that worked. "draft_reply" \
is optional and earns nothing.
"""


def instructions() -> str:
    """What our own agent is told about verdicts, syntax and proof, with the rules of this place."""
    if KNOWLEDGE.count(_PREFERS_NOT_PROVEN) != 1:
        raise RuntimeError("the shared instructions changed; read them before using them here")
    method = METHOD[METHOD.index("# Method"):METHOD.index("# Proposing")]
    return KNOWLEDGE.replace(_PREFERS_NOT_PROVEN, "") + "\n" + method + _HERE


# --- reading a message ----------------------------------------------------------


class Unreadable(ValueError):
    """The message is refused. Nothing ran."""


def _finite(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise Unreadable("a number is not finite")
    return value


def _depth(value: Any) -> int:
    deepest, todo = 0, [(value, 1)]
    while todo:
        item, level = todo.pop()
        if isinstance(item, (dict, list)):
            deepest = max(deepest, level)
            todo += [(v, level + 1) for v in (item.values() if isinstance(item, dict) else item)]
    return deepest


def parse_action(text: str) -> tuple[str, Any]:
    """Tool name and arguments. Everything that is wrong raises `Unreadable`."""
    if len(text) > MAX_CHARS:
        raise Unreadable(f"longer than {MAX_CHARS} characters")
    try:
        text.encode("utf-8")
        data = json.loads(text, parse_constant=_finite, parse_float=_finite)
        json.dumps(data, ensure_ascii=False).encode("utf-8")  # also escaped halves of characters
    except Unreadable:
        raise
    except RecursionError:
        raise Unreadable(f"more than {MAX_DEPTH} levels") from None
    except UnicodeError:
        raise Unreadable("broken Unicode") from None
    except ValueError:
        raise Unreadable("not JSON, or a number that is too long") from None
    if _depth(data) > MAX_DEPTH:
        raise Unreadable(f"more than {MAX_DEPTH} levels")
    if not isinstance(data, dict) or not isinstance(data.get("tool"), str):
        raise Unreadable('expected one object: {"tool": "<name>", "arguments": {...}}')
    return data["tool"], data.get("arguments")


# --- conditions 4 and 5 -----------------------------------------------------------

Measure = Callable[[Sequence[Action]], bool | None]
STATES = {"untouched": "on the untouched copy", "remedy": "after exactly the proposed remedy",
          "rival": "after exactly the rival's remedy"}


@dataclass(frozen=True)
class Gap:
    """Why a proposal does not go to the gate. `spends`: it costs a proposal."""

    text: str
    spends: bool = False


def _in_order(actions: Sequence[Action]) -> tuple[Action, ...]:
    """As the tools run them: a version change comes last."""
    return tuple(sorted(actions, key=lambda a: a.tag is Tag.VERSION))


def _word(present: bool) -> str:
    return "present" if present else "absent"


def reads_page(check: SymptomCheck, page: Sequence[ApiCall]) -> bool:
    """Every condition reads the body of a GET for the customer's page. A part of the page's
    query may be left out; nothing may be added or changed."""
    def split(path: str) -> tuple[str, list]:
        parts = urlsplit(path)
        return parts.path.strip("/"), parse_qsl(parts.query, keep_blank_values=True)

    pages = [split(call.path) for call in page]
    for condition in check.present_when:
        step = check.steps[condition.step]
        path, query = split(step.path)
        if step.method != "GET" or condition.path == "status" or not any(
                path == known and all(q in allowed for q in query) for known, allowed in pages):
            return False
    return True


def _results(events: Sequence[Mapping[str, Any]], key: str) -> list[tuple[Any, bool]]:
    """(actions, present) of every measured experiment with this check, from the run record."""
    asked, found = {}, []
    for event in events:
        data = event["data"]
        if event["type"] == "prediction":
            asked[data["experiment_id"]] = data
        elif event["type"] == "experiment":
            result = data["result"]
            request = asked.get(result["experiment_id"])
            if request and request["check"] and result["symptom_present"] is not None \
                    and check_key(from_json(SymptomCheck, request["check"])) == key:
                found.append((request["actions"], result["symptom_present"]))
    return found


NOT_LAST = ("The check you ran last is not the one you propose. Use check_symptom once more with your "
            "proposed check, then propose again.")


def _last_check(events: Sequence[Mapping[str, Any]]) -> str | None:
    """The check of the last experiment that gave a result."""
    asked = {e["data"]["experiment_id"]: e["data"] for e in events if e["type"] == "prediction"}
    for event in reversed(events):
        if event["type"] == "experiment" and event["data"]["result"]["symptom_present"] is not None:
            request = asked.get(event["data"]["result"]["experiment_id"])
            if request and request["check"]:
                return check_key(from_json(SymptomCheck, request["check"]))
    return None


def record_gaps(proposal: Proposal, events: Sequence[Mapping[str, Any]],
                evidence: CheckedLedger) -> list[Gap]:
    """What the gate's evidence ledger misses: registration, predictions, refutations. The ledger
    judges, and it holds only what the agent did and was shown, so its answer is free.

    It judges by the check that ran last. If that is another one than proposed, the agent has to run
    the proposed one again; what else is missing then is asked of a copy in which that has happened."""
    problems = evidence.problems(proposal)
    if not problems:
        return []
    found = []
    if _last_check(events) != check_key(proposal.symptom_check):
        found.append(Gap(NOT_LAST))
        evidence = copy.deepcopy(evidence)
        evidence.observe("again", True, proposal.symptom_check)  # as it said before, see `gaps`
        problems = evidence.problems(proposal)
    if problems:
        found.append(Gap("Your own record does not back this proposal (a test is an experiment with "
                         f"a prediction for that hypothesis): {'; '.join(problems)}."))
    return found


def gaps(proposal: Proposal, events: Sequence[Mapping[str, Any]], page: Sequence[ApiCall],
         measure: Measure, evidence: CheckedLedger) -> list[Gap]:
    """What is missing for conditions 4 and 5. The environment measures only if the agent's own
    record is complete, so its measurement cannot be had for less than a proposal."""
    check, chosen, rival = proposal.symptom_check, proposal.chosen, proposal.rival
    if check is None or chosen is None or rival is None:
        return [Gap("A firm verdict needs a chosen hypothesis, a rival and a symptom check.")]
    if not reads_page(check, page):
        return [Gap("Every condition of your check must read the body of a GET request for the "
                    "customer's open page, with that page's own query or without it.")]
    results = _results(events, check_key(check))
    states = {"untouched": (), "remedy": _in_order(chosen.remedy.actions),
              "rival": _in_order(rival.remedy.actions)}
    needed, said, found = {"untouched": True, "remedy": False}, {}, []
    for state, actions in states.items():
        where = STATES[state]
        seen = {present for done, present in results if done == to_json(actions)}
        if not seen:
            found.append(Gap(f"Your check was never measured {where}."))
        elif len(seen) > 1:
            found.append(Gap(f"Your check gave contradicting results {where}; "
                             "change the check and measure again."))
        else:
            (said[state],) = seen
            if state in needed and said[state] is not needed[state]:
                found.append(Gap(f'Your check said "{_word(said[state])}" {where}; '
                                 f'it must say "{_word(needed[state])}" there.'))
    if found := found or record_gaps(proposal, events, evidence):
        return found
    for state, actions in states.items():
        present = measure(actions)
        if present is None:
            return [Gap(f"The environment could not measure the symptom {STATES[state]}.", True)]
        if present is not said[state]:
            return [Gap(f'Your check said "{_word(said[state])}" {STATES[state]}; '
                        f'the environment measured "{_word(present)}" there.', True)]
    return []


def earned(accepted: Proposal | None, result: Any, open_gaps: Sequence[Gap] | None,
           truth: str) -> bool:
    """The reward rule. `result`: the gate's measurements for `accepted`. `open_gaps`: the gap
    list of this very proposal, None if there is none."""
    return (accepted is not None and accepted.verdict.definite
            and result is not None and result.accepted
            and any(c.code.value == "HYPOTHESIS" and c.passed for c in result.checks)
            and accepted.verdict.value == truth
            and open_gaps is not None and not open_gaps)


# --- one task ---------------------------------------------------------------------


class NoCopy(Exception):
    """Not even an untouched copy could be measured."""


class RootProofEnv:
    """One task at a time. `folder` gets the records. The seed is an argument, not part of the
    suite, so it does not stand in anything the kit or an agent sees."""

    actions = (IDLE,)

    def __init__(self, folder: Path, seed: int) -> None:
        self._folder, self._seed = folder, seed
        self.end: dict[str, Any] | None = None
        self._lab = self._tools = None

    # the kit's interface

    def reset(self, spec: Mapping[str, Any]) -> tuple[dict, dict]:
        self.level = spec["level"]
        self._started, self._used = time.monotonic(), 0
        self._registered: dict[str, Any] = {}
        self._check: Any = None
        self._own: dict[str, bool | None] = {}
        self._gaps: list[Gap] | None = None
        self._refusals: list[str] = []
        self._folder.mkdir(parents=True)
        self._events, self._gate_file, self._raw, self._messages = (
            RunRecord(self._folder / f"{n}.jsonl") for n in ("events", "gate", "raw", "messages"))
        try:
            self._lab, self._case = prepare(
                variant(self.level, self._seed),
                lambda line: self._events.append("seeding", {"problem": line}))
        except Exception as error:
            self._finish("void", f"no installation: {type(error).__name__}: {error}")
            shown = self._show({"type": "end"})
            self._shut()
            return {}, shown
        self._budget = Budget(EXPERIMENTS, PROPOSALS)
        self._tools = ArmToolbox(
            lab=self._lab, case=self._case, budget=self._budget, form_repairs=FORM_REPAIRS,
            gate=CodeGate(self._lab, SafeRecord(self._gate_file), workers=3),
            events=self._events, raw=self._raw)
        case = to_json(self._case)
        del case["case_id"]
        self._started = time.monotonic()  # the agent's time, without ours for the seeding
        return {}, self._show({
            "type": "task", "instructions": instructions(), "case": case,
            "tools": tool_definitions(),
            "limits": {"actions": MAX_ACTIONS, "experiments": EXPERIMENTS, "proposals": PROPOSALS,
                       "form_repairs": FORM_REPAIRS, "seconds_per_answer": ANSWER_S,
                       "seconds_per_task": TASK_S}})

    def step(self, state: dict, action: str) -> tuple[dict, dict, float, bool, dict]:
        if self.end is None:
            self._used += 1
            self._note("agent", action if len(action) <= KEPT_CHARS else {
                "start": action[:1000], "characters": len(action)})
            result: Any = {}
            try:
                if self._late():  # nothing is run for an answer that came too late
                    self._finish("fail", "no time left")
                else:
                    result = self._act(action)
            except (RunAborted, NoCopy) as fault:
                self._fault(str(fault))
            except Exception as error:  # caused by the message: the agent's own failure
                self._finish("fail", f"error: {type(error).__name__}: {error}")
            if self.end is None:
                self._after()
            shown = {"type": "end"} if self.end else {
                "type": "result", "result": result, "actions_left": MAX_ACTIONS - self._used}
            if self.end and result:
                shown["result"] = result
            shown = self._show(shown)
            self._shut()
        else:
            shown = {"type": "end"}
        passed = bool(self.end and self.end["outcome"] == "pass")
        return {}, shown, float(passed), self.end is not None, {"reached": passed}

    def optimal_action(self, observation: Mapping[str, Any]) -> str:
        """The kit's "reference" agent. It only idles, so it cannot give a solution away."""
        return IDLE

    def close(self, reason: str = "the agent stopped") -> None:
        """The kit never closes an environment. A task still open is the agent's failure."""
        if self.end is None and self._folder.exists():
            self._finish("fail", reason)
            self._shut()

    # inside

    def _act(self, action: str) -> dict[str, Any]:
        try:
            tool, arguments = parse_action(action)
        except Unreadable as problem:
            return {"error": f"unreadable action: {problem}"}
        arguments = decode_bodies(arguments)
        if tool == "propose_verdict":
            arguments = self._filled(arguments)
            if refusal := self._refusal(arguments):
                return refusal
        result = self._tools.call(tool, arguments)
        if isinstance(arguments, dict):
            self._remember(tool, arguments, result)
        return result

    def _filled(self, arguments: Any) -> Any:
        """As for our own agent: what was registered need not be written again."""
        if isinstance(arguments, dict) and isinstance(arguments.get("proposal"), dict):
            arguments = arguments["proposal"]
        if not isinstance(arguments, dict) or arguments.get("verdict") == "NOT_PROVEN":
            return arguments
        given = arguments.get("hypotheses") or []
        if not isinstance(given, list) or not all(isinstance(h, dict) for h in given):
            return arguments
        given = [h for h in given if set(h) != {"id"}]
        for name in (arguments.get("chosen_id"), arguments.get("rival_id")):
            if isinstance(name, str) and name in self._registered \
                    and name not in [h.get("id") for h in given]:
                given.append(self._registered[name])
        filled = {**arguments, "hypotheses": given}
        if not filled.get("symptom_check") and self._check:
            filled["symptom_check"] = self._check
        return filled

    def _refusal(self, arguments: Any) -> dict[str, Any] | None:
        """A firm proposal goes to the gate only without gaps. One that cannot be read, or that
        breaks the rules of form, goes to the tools, which say what is wrong with it."""
        self._gaps = None
        try:
            proposal = read_arguments("propose_verdict", arguments)["proposal"]
        except (ValueError, TypeError):
            return None
        if not proposal.verdict.definite or proposal.problems(self._case):
            return None
        self._gaps = gaps(proposal, read_record(self._folder / "events.jsonl"),
                          self._case.open_page, self._measured, self._tools._ledger)
        if not self._gaps:
            return None
        texts = [g.text for g in self._gaps]
        self._refusals += texts
        spends = any(g.spends for g in self._gaps)
        if spends:
            self._budget.spend_proposal()
        self._events.append("evidence_refusal", {
            "verdict": proposal.verdict, "gaps": texts, "spent": spends})
        return {"accepted": False, "failed": ["EVIDENCE"], "messages": texts,
                "proposals_left": self._budget.proposals_left}

    def _remember(self, tool: str, arguments: dict[str, Any], result: dict[str, Any]) -> None:
        known = result.get("hypothesis_status") or {}
        new = arguments.get("hypotheses")
        for hypothesis in new if isinstance(new, list) else ():
            name = hypothesis.get("id") if isinstance(hypothesis, dict) else None
            if isinstance(name, str) and name in known:
                self._registered.setdefault(name, hypothesis)
        if tool == "check_symptom" and result.get("symptom_present") is not None:
            self._check = arguments["check"]

    def _measured(self, actions: Sequence[Action]) -> bool | None:
        """The world's own measurement, once per state. None: it could not be made although an
        untouched copy can be measured."""
        key = json.dumps(to_json(tuple(actions)), sort_keys=True)
        if key not in self._own:
            present, trouble = None, ""
            for _ in range(MEASURE_ATTEMPTS):
                try:
                    present = self._probe(actions)
                    break
                except Exception as error:
                    trouble = f"{type(error).__name__}: {error}"
            self._events.append("own_measurement", {
                "actions": tuple(actions), "symptom_present": present, "trouble": trouble})
            if present is None and not self._untouched_works():
                raise NoCopy(trouble)
            self._own[key] = present
        return self._own[key]

    def _probe(self, actions: Sequence[Action]) -> bool:
        with self._lab.fresh_copy() as copy:
            for action in actions:
                reply = copy.apply(action)
                if reply is not None and not 200 <= reply.status < 300:
                    raise RuntimeError(f"an action was refused: HTTP {reply.status}")
            return self._lab.world.probe(copy, self._lab.refs).symptom_present

    def _untouched_works(self) -> bool:
        try:
            self._probe(())
            return True
        except Exception:
            return False

    def _fault(self, detail: str) -> None:
        """RULES.md, "Faults": only if an untouched copy fails too, nobody is to blame."""
        if self._untouched_works():
            self._finish("fail", f"the agent's own request broke the measurement: {detail}")
        else:
            self._finish("void", detail)

    def _late(self) -> bool:
        return time.monotonic() - self._started > TASK_S

    def _after(self) -> None:
        tools = self._tools
        if self._late():  # before the result: a win after the time is none
            self._finish("fail", "no time left")
        elif tools.finished or self._budget.proposals_left == 0:
            if earned(tools.accepted, tools.accepted_result, self._gaps, TASKS[self.level].verdict):
                self._finish("pass", "right verdict, proven")
            elif tools.accepted is None:
                self._finish("fail", "no proposal left")
            elif not tools.accepted.verdict.definite:
                self._finish("fail", "NOT_PROVEN")
            else:
                self._finish("fail", "the gate accepted a verdict that is not the known one")
        elif self._used >= MAX_ACTIONS:
            self._finish("fail", "no action left")

    def _finish(self, outcome: str, reason: str) -> None:
        """Write the end, stop everything. The seed is left out: the round may still go on."""
        tools = self._tools
        accepted = tools.accepted if tools else None
        self.end = {
            "level": self.level, "outcome": outcome, "reward": float(outcome == "pass"),
            "reason": reason[:500], "verdict": accepted and accepted.verdict.value,
            "refused_for_evidence": self._refusals, "actions": self._used,
            "counts": tools.counts if tools else {},
            "seconds": round(time.monotonic() - self._started, 1)}
        if self._lab:
            self._lab.close()
        self._events.append("end", self.end)
        _write(self._folder / "end.json", self.end)

    def _shut(self) -> None:
        if self.end is not None:
            for record in (self._events, self._gate_file, self._raw, self._messages):
                record.close()

    def _note(self, sender: str, message: Any) -> None:
        SafeRecord(self._messages).append(sender, message)

    def _show(self, observation: dict[str, Any]) -> dict[str, Any]:
        """Exactly this goes to the agent."""
        self._note("environment", observation)
        return observation


def _write(path: Path, value: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(value, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
