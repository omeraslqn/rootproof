"""The five tools in the function-tool format of `llm.LLMClient.chat`.

These schemas are also the validator: `parsing.read_arguments` reads a model's
request by walking them, so what the model is told and what is accepted cannot
drift apart. Part of the frozen prompt: the runner hashes it.

Keywords used: type, properties, required, enum, items, minItems, minimum,
pattern, anyOf (always alone in its schema). Gemini documents these for function
parameters, but not additionalProperties, so TOLD says that in words. Four rules
do not fit into a schema and stand in descriptions: no '..' in a path, a step
number that exists, at most one VERSION, a body that is not empty for a write.
"""

from __future__ import annotations

from typing import Any

from core.logic import BULKY_FIELDS
from core.types import Op


def _object(properties: dict[str, Any], required: list[str], description: str = "") -> dict:
    schema = {"type": "object", "properties": properties, "required": required}
    return {**schema, "description": description} if description else schema


def _list(items: dict, description: str = "", at_least: int = 0) -> dict:
    schema: dict[str, Any] = {"type": "array", "items": items}
    if at_least:
        schema["minItems"] = at_least
    return {**schema, "description": description} if description else schema


def _one_of(*values: str) -> dict:
    return {"type": "string", "enum": list(values)}


_TEXT = {"type": "string"}
PATH = {"type": "string", "pattern": r'^(/|/?[!"$-.0-~][!"$-~]*)$', "description":
        "Path relative to the API root, percent-encoded, without '..'. The leading '/' may be "
        "left out."}
_BODY = {"type": "object", "description":
         "JSON request body with every field to send. POST, PUT and PATCH need one that is not "
         "empty; leave it out for GET and DELETE."}
_VERDICT = _one_of("SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES", "NOT_PROVEN")
_WRITES = ("POST", "PUT", "PATCH", "DELETE")

_CALL = _object({"method": _one_of("GET", *_WRITES), "path": PATH, "body": _BODY},
                ["method", "path"])
_CHANGE = _object({"method": _one_of(*_WRITES), "path": PATH, "body": _BODY},
                  ["method", "path"])
CALLS = (_CALL, _CHANGE)
_API = _object({"kind": _one_of("API"), "call": _CHANGE}, ["kind", "call"])
_SETTING = _object({"kind": _one_of("SERVER_SETTING"), "name": _TEXT, "value": _TEXT},
                   ["kind", "name", "value"])
_VERSION = _object({"kind": _one_of("VERSION"), "value": _TEXT}, ["kind", "value"])
_RESTART = _object({"kind": _one_of("RESTART")}, ["kind"])
_CONFIG = {"anyOf": [_API, _SETTING]}

CONDITION_PATH = {"type": "string", "pattern": r"^(status|body(\.[^.]+)*)$", "description":
                  "'status', 'body', or 'body.' plus dot-separated keys, list indexes or '*'. "
                  "The body is exactly as in the case and in tool results. The case and long "
                  "results leave out these fields, which can be tested all the same: "
                  + ", ".join(sorted(BULKY_FIELDS)) + "."}
CHECK = _object({
    "description": _TEXT,
    "steps": _list(_CALL, "Calls made in order on the copy.", at_least=1),
    "present_when": _list(_object({
        "step": {"type": "integer", "minimum": 0, "description":
                 "0-based number of an existing entry in steps."},
        "path": CONDITION_PATH,
        "op": _one_of(*(op.value for op in Op)),
        "value": {"description": "Expected value: text, number, true, false or null."},
    }, ["step", "path", "op", "value"]), "The symptom is present when all of these hold.",
        at_least=1),
}, ["description", "steps", "present_when"])
REMEDY = _object(
    {"actions": _list({"anyOf": [_API, _SETTING, _VERSION]}, "At most one VERSION.", at_least=1)},
    ["actions"], "What would cure the symptom if this hypothesis were true.")
_HYPOTHESIS = _object({
    "id": _TEXT, "statement": _TEXT, "implies": _VERDICT, "remedy": REMEDY,
    "replaces": {"type": "string", "description": "Id of the hypothesis this one revises."},
}, ["id", "statement", "implies", "remedy"])
_HYPOTHESES = _list(_HYPOTHESIS, "New hypotheses to register before the result is known.")
_PREDICTIONS = _list(_object({
    "hypothesis_id": _TEXT, "expects_symptom": {"type": "boolean"},
}, ["hypothesis_id", "expects_symptom"]),
    "What each hypothesis expects: is the symptom still there after this experiment?")
_READS = _list(PATH, "Paths to GET after the actions and before the check.")

TOLD = " Fields that are not listed are refused."

_TOOLS = {
    "read_state": ("GET one path from an untouched copy. Free.",
                   _object({"path": PATH}, ["path"])),
    "check_symptom": (
        "Run a symptom check on an untouched copy. Later experiments use the last check that "
        "could be evaluated. Costs one experiment. A request that is wrong in itself, or whose "
        "condition paths do not exist in what you were already shown, is turned back before "
        "anything runs: it registers nothing and is not charged, a limited number of times per "
        "run. If a measurement fails, it is repeated once on a fresh copy at no cost; repeated "
        "says so. If that fails too, measurement_failed is true: this or any other experiment "
        "is then no evidence, changes no hypothesis and stays charged. The results of a check count "
        "once it has said present on the untouched copy and absent in some experiment; check_note "
        "says what is missing. If it said absent only because an action wrote the very value it "
        "reads, a result against a hypothesis is inconclusive. Results belong to that check: after a change of check, to_test_again "
        "lists the experiments to repeat for each hypothesis.",
        _object({"check": CHECK, "hypotheses": _HYPOTHESES}, ["check"])),
    "try_actions": (
        "Apply API and SERVER_SETTING actions to a fresh copy, then run the symptom check. "
        "reads.data_changes lists every user data field that differs after the actions. "
        "Needs a check that worked in check_symptom. Costs one experiment.",
        _object({"actions": _list(_CONFIG), "hypotheses": _HYPOTHESES,
                 "predictions": _PREDICTIONS, "reads": _READS}, ["actions"])),
    "try_version_or_restart": (
        "Apply config_actions to a fresh copy, then one VERSION or RESTART step, then run the "
        "symptom check. Needs a check that worked in check_symptom. Costs one experiment.",
        _object({"step": {"anyOf": [_VERSION, _RESTART]}, "config_actions": _list(_CONFIG),
                 "hypotheses": _HYPOTHESES, "predictions": _PREDICTIONS, "reads": _READS},
                ["step"])),
    "propose_verdict": (
        "Send a verdict to the gate. Costs one proposal. NOT_PROVEN ends the run.",
        _object({"verdict": _VERDICT, "hypotheses": _HYPOTHESES, "chosen_id": _TEXT,
                 "rival_id": _TEXT, "symptom_check": CHECK, "draft_reply": _TEXT}, ["verdict"])),
}


def tool_definitions() -> list[dict[str, Any]]:
    return [
        {"type": "function",
         "function": {"name": name, "description": description + TOLD, "parameters": parameters}}
        for name, (description, parameters) in _TOOLS.items()
    ]


def parameters(name: str) -> dict[str, Any]:
    return _TOOLS[name][1]
