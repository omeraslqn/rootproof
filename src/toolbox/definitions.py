"""The five tools in the function-tool format of `llm.LLMClient.chat`.

The argument shapes are those of `core.types`, read strictly by `from_json`.
Part of the frozen prompt: the runner hashes it.
"""

from __future__ import annotations

from typing import Any

from core.types import Op


def _object(properties: dict[str, Any], required: list[str], description: str = "") -> dict:
    schema = {"type": "object", "properties": properties, "required": required}
    return {**schema, "description": description} if description else schema


def _list(items: dict, description: str = "") -> dict:
    schema = {"type": "array", "items": items}
    return {**schema, "description": description} if description else schema


_TEXT = {"type": "string"}
_NUMBER = {"type": "integer"}
_PATH = {"type": "string", "description": "Path relative to the API root, percent-encoded."}
_BODY = {"type": "object", "description": "JSON request body, if the call needs one."}
_VERDICT = {"type": "string", "enum": [
    "SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES", "NOT_PROVEN"]}

_CALL = _object({
    "method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]},
    "path": _PATH, "body": _BODY}, ["method", "path"])
_ACTION = _object({
    "kind": {"type": "string", "enum": ["API", "SERVER_SETTING", "VERSION", "RESTART"]},
    "call": {**_CALL, "description": "Only for API. Not GET."},
    "name": {"type": "string", "description": "Only for SERVER_SETTING."},
    "value": {"type": "string", "description": "Only for SERVER_SETTING and VERSION."},
}, ["kind"])
_CHECK = _object({
    "description": _TEXT,
    "steps": _list(_CALL, "Calls made in order on the copy."),
    "present_when": _list(_object({
        "step": {**_NUMBER, "description": "0-based step number."},
        "path": {"type": "string", "description":
                 "'status', 'body', or 'body.' plus dot-separated keys, list indexes or '*'."},
        "op": {"type": "string", "enum": [op.value for op in Op]},
        "value": {"description": "Expected value: text, number, true, false or null."},
    }, ["step", "path", "op", "value"]), "The symptom is present when all of these hold."),
}, ["description", "steps", "present_when"])
_HYPOTHESIS = _object({
    "id": _TEXT, "statement": _TEXT, "implies": _VERDICT,
    "remedy": _object({"actions": _list(_ACTION)}, ["actions"],
                      "What would cure the symptom if this hypothesis were true."),
    "replaces": {"type": "string", "description": "Id of the hypothesis this one revises."},
}, ["id", "statement", "implies", "remedy"])
_HYPOTHESES = _list(_HYPOTHESIS, "New hypotheses to register before the result is known.")
_PREDICTIONS = _list(_object({
    "hypothesis_id": _TEXT, "expects_symptom": {"type": "boolean"},
}, ["hypothesis_id", "expects_symptom"]),
    "What each hypothesis expects: is the symptom still there after this experiment?")
_READS = _list(_PATH, "Paths to GET after the actions and before the check.")

_TOOLS = {
    "read_state": ("GET one path from an untouched copy. Free.",
                   _object({"path": _PATH}, ["path"])),
    "check_symptom": (
        "Run a symptom check on an untouched copy. Later experiments use the last check that "
        "could be evaluated. Costs one experiment. If measurement_failed is true, this or any "
        "other experiment is no evidence; charged false means it was given back.",
        _object({"check": _CHECK, "hypotheses": _HYPOTHESES}, ["check"])),
    "try_actions": (
        "Apply API and SERVER_SETTING actions to a fresh copy, then run the symptom check. "
        "reads.data_changes lists every user data field that differs after the actions. "
        "Costs one experiment.",
        _object({"actions": _list(_ACTION), "hypotheses": _HYPOTHESES,
                 "predictions": _PREDICTIONS, "reads": _READS}, ["actions"])),
    "try_version_or_restart": (
        "Apply config_actions to a fresh copy, then one VERSION or RESTART step, then run the "
        "symptom check. Costs one experiment.",
        _object({"step": _ACTION, "config_actions": _list(_ACTION), "hypotheses": _HYPOTHESES,
                 "predictions": _PREDICTIONS, "reads": _READS}, ["step"])),
    "propose_verdict": (
        "Send a verdict to the gate. Costs one proposal. NOT_PROVEN ends the run.",
        _object({"verdict": _VERDICT, "hypotheses": _HYPOTHESES, "chosen_id": _TEXT,
                 "rival_id": _TEXT, "symptom_check": _CHECK, "draft_reply": _TEXT}, ["verdict"])),
}


def tool_definitions() -> list[dict[str, Any]]:
    return [
        {"type": "function",
         "function": {"name": name, "description": description, "parameters": parameters}}
        for name, (description, parameters) in _TOOLS.items()
    ]
