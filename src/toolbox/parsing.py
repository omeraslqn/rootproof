"""Turn a model's JSON request into core objects, or say exactly what is wrong.

Every message names the field, the kind of mistake and the allowed form. It may
repeat a key from the path of a condition, which the arm wrote itself. It never
repeats a value, reports anything the application answered, or proposes a value
of its own. Two spellings are accepted beside the schema: a path
without its leading '/', and null for a field that is left out.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import unquote

from core.logic import BULKY_FIELDS, CheckError, _select
from core.record import from_json
from core.types import (
    Action, ApiResponse, Condition, Hypothesis, Op, Prediction, Proposal, SymptomCheck,
)

from .definitions import CALLS, CHECK, CONDITION_PATH, PATH, REMEDY, parameters

MAX_PROBLEMS = 6  # listed in one message
NEED_BODY = ("POST", "PUT", "PATCH")
# Fields without which the real API refuses the request, for the requests in the API
# reference (measured: runs/stageB/tests/required_fields.txt).
NEED_FIELDS = [(methods, re.compile(path + "/?"), fields) for methods, path, fields in (
    ("PUT", r"/projects", ("title",)), ("POST", r"/projects/[^/]+", ("title",)),
    ("POST", r"/projects/[^/]+/views/[^/]+", ("title",)),
    ("PUT", r"/projects/[^/]+/views/[^/]+/buckets", ("title",)),
    ("POST", r"/projects/[^/]+/views/[^/]+/buckets/[^/]+", ("title",)),
    ("POST", r"/projects/[^/]+/views/[^/]+/buckets/[^/]+/tasks", ("task_id",)),
    ("PUT", r"/projects/[^/]+/tasks", ("title",)),
    ("PUT", r"/filters", ("title", "filters")), ("POST", r"/filters/[^/]+", ("title", "filters")),
)]
_TYPES = {"string": str, "integer": int, "boolean": bool, "array": (list, tuple),
          "object": Mapping}
_NAMES = {"string": "text", "integer": "a whole number", "boolean": "true or false",
          "array": "a list", "object": "a JSON object"}

_H, _P, _R = tuple[Hypothesis, ...], tuple[Prediction, ...], tuple[str, ...]
_KINDS: dict[str, dict[str, Any]] = {
    "read_state": {"path": str},
    "check_symptom": {"check": SymptomCheck, "hypotheses": _H},
    "try_actions": {
        "actions": tuple[Action, ...], "hypotheses": _H, "predictions": _P, "reads": _R},
    "try_version_or_restart": {
        "step": Action, "config_actions": tuple[Action, ...], "hypotheses": _H,
        "predictions": _P, "reads": _R},
}


def read_arguments(name: str, arguments: Any) -> dict[str, Any]:
    """Keyword arguments for the tool. Raises ValueError with every problem."""
    if not isinstance(arguments, Mapping):
        raise ValueError(f"the arguments: received {kind_of(arguments)}, allowed: a JSON object")
    if name == "propose_verdict" and isinstance(arguments.get("proposal"), Mapping):
        arguments = arguments["proposal"]
    problems: list[str] = []
    clean = _read(parameters(name), arguments, "", problems)
    if problems:
        more = len(problems) - MAX_PROBLEMS
        raise ValueError("; ".join(problems[:MAX_PROBLEMS])
                         + (f"; and {more} more" if more > 0 else ""))
    if name == "propose_verdict":
        return {"proposal": from_json(Proposal, clean)}
    return {k: from_json(_KINDS[name][k], v) for k, v in clean.items()}


def kind_of(value: Any) -> str:
    """What sort of value it is, never the value itself."""
    if isinstance(value, bool):
        return "true or false"
    for kind, text in ((str, "text"), (int, "a whole number"), (float, "a number"),
                       (Mapping, "a JSON object"), ((list, tuple), "a list")):
        if isinstance(value, kind):
            return text
    return "null" if value is None else "something else"


def with_slash(path: Any) -> Any:
    return f"/{path}" if isinstance(path, str) and path and not path.startswith("/") else path


def path_problem(path: Any) -> str | None:
    """What an API path must look like, for typed and JSON requests."""
    if isinstance(path, str) and re.fullmatch(PATH["pattern"], path) \
            and ".." not in unquote(path.split("?")[0]):
        return None
    return ("wrong form, allowed: a path relative to the API root with spaces, '#' and special "
            "characters percent-encoded, without '//' at the start and without '..'")


def check_problems(check: SymptomCheck) -> list[str]:
    """Condition paths that no response could ever satisfy."""
    return [f"present_when[{i}].path: {CONDITION_FORM}" for i, c in enumerate(check.present_when)
            if not re.fullmatch(CONDITION_PATH["pattern"], c.path)]


CONDITION_FORM = ("wrong form, allowed: 'status', 'body', or 'body.' plus dot-separated keys, "
                  "list indexes or '*'")


def _read(schema: Mapping[str, Any], value: Any, where: str, problems: list[str]) -> Any:
    """The value in its normal form. Problems are added to the list."""
    here = where or "the request"
    if "anyOf" in schema:  # the variants differ in the values of `kind`
        kinds = [k for v in schema["anyOf"] for k in v["properties"]["kind"]["enum"]]
        kind = value.get("kind") if isinstance(value, Mapping) else None
        if kind not in kinds:
            if not isinstance(value, Mapping):
                problems.append(f"{here}: received {kind_of(value)}, allowed: a JSON object")
            else:
                got = "unknown value" if "kind" in value else "missing"
                problems.append(f"{_join(where, 'kind')}: {got}, allowed: {', '.join(kinds)}")
            return value
        schema = next(v for v in schema["anyOf"] if kind in v["properties"]["kind"]["enum"])
    kind = schema.get("type")
    if kind is None:
        return value
    if not isinstance(value, _TYPES[kind]) or (kind == "integer" and isinstance(value, bool)):
        problems.append(f"{here}: received {kind_of(value)}, allowed: {_NAMES[kind]}")
        return value
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{here}: unknown value, allowed: {', '.join(schema['enum'])}")
    if schema is PATH:
        value = with_slash(value)
        if problem := path_problem(value):
            problems.append(f"{here}: {problem}")
    if schema is CONDITION_PATH and not re.fullmatch(schema["pattern"], value):
        problems.append(f"{here}: {CONDITION_FORM}")
    if kind == "integer" and value < schema.get("minimum", value):
        problems.append(f"{here}: out of range, allowed: {schema['minimum']} or more")
    if kind == "array":
        if len(value) < schema.get("minItems", 0):
            problems.append(f"{here}: an empty list, allowed: at least "
                            f"{schema['minItems']} entry")
        return [_read(schema["items"], v, f"{where}[{i}]", problems)
                for i, v in enumerate(value)]
    if kind == "object" and "properties" in schema:
        value = _read_object(schema, value, where, problems)
        before = len(problems)
        if schema is CHECK:
            _check_steps(value, where, problems)
        elif any(schema is call for call in CALLS):
            # Not left to the server: an empty body can also succeed and reset fields.
            if value.get("method") in NEED_BODY and value.get("body") in (None, {}):
                problems.append(f"{_join(where, 'body')}: missing or empty, but required for "
                                f"{', '.join(NEED_BODY)}: a JSON object with every field to send")
            else:
                for name in _missing_fields(value):
                    problems.append(f"{_join(where, 'body')}.{name}: missing, but this request "
                                    "needs it")
        elif schema is REMEDY and isinstance(value.get("actions"), list):
            versions = sum(isinstance(a, Mapping) and a.get("kind") == "VERSION"
                           for a in value["actions"])
            if versions > 1 and before == len(problems):
                problems.append(f"{_join(where, 'actions')}: too many VERSION actions, "
                                "allowed: at most 1")
    return value


def _read_object(schema: Mapping[str, Any], value: Mapping, where: str,
                 problems: list[str]) -> dict[str, Any]:
    fields, required = schema["properties"], schema["required"]
    clean = {}
    for name, item in value.items():
        if item is None and name not in required:
            continue
        if name not in fields:
            kind = fields.get("kind", {}).get("enum")
            of = f" with kind {kind[0]}" if kind else ""
            problems.append(f"{_join(where, name)}: an unknown field, allowed{of}: "
                            f"{', '.join(fields)}")
        else:
            clean[name] = _read(fields[name], item, _join(where, name), problems)
    for name in required:
        if name not in value:
            problems.append(f"{_join(where, name)}: missing, but required")
    return clean


def _missing_fields(call: Mapping) -> list[str]:
    path, body = call.get("path"), call.get("body")
    if not isinstance(path, str) or not isinstance(body, Mapping):
        return []  # reported already
    path = unquote(path.split("?")[0])
    return [f for method, form, fields in NEED_FIELDS
            if call.get("method") == method and form.fullmatch(path)
            for f in fields if body.get(f) is None]


def _check_steps(check: Mapping, where: str, problems: list[str]) -> None:
    steps, conditions = check.get("steps"), check.get("present_when")
    if not isinstance(steps, list) or not steps or not isinstance(conditions, list):
        return
    for i, condition in enumerate(conditions):
        number = condition.get("step") if isinstance(condition, Mapping) else None
        if type(number) is int and number >= len(steps):
            problems.append(f"{_join(where, 'present_when')}[{i}].step: out of range, "
                            f"allowed: 0 to {len(steps) - 1}")


def _join(where: str, name: Any) -> str:
    return f"{where}.{name}" if where else str(name)


# --- why a check cannot be evaluated ----------------------------------------------
# Only the position in the path the arm wrote itself and the kind of value there.

def unreadable_in_state(check: SymptomCheck, known: Mapping[str, Any]) -> str | None:
    """Why a new check cannot work on the untouched installation, as far as the
    arm has already been shown it. `known`: path -> body it saw. Answers that
    were not shown, and all answers after a state-changing step, are left open."""
    for i, condition in enumerate(check.present_when):
        steps = check.steps[: condition.step + 1]
        if any(s.method != "GET" for s in steps) or steps[-1].path not in known:
            continue
        if problem := _follow(condition.path, known[steps[-1].path], filtered=True):
            return (f"present_when[{i}].path: cannot be followed in the state you were already "
                    f"shown for the path of steps[{condition.step}]: {problem}")
        if problem := _wrong_kind(condition, known[steps[-1].path]):
            return f"present_when[{i}]: {problem}"
    return None


def unreadable(check: SymptomCheck, responses: Sequence[ApiResponse],
               untouched: bool = True) -> str | None:
    """The same for a check that ran. The responses stand next to it in the result.

    After a change (`untouched` False) a successful answer may be of another kind:
    a cure can turn an error object into a list. The comparison made sense on the
    untouched copy, or the check would not be in use, so its answer stands."""
    for i, condition in enumerate(check.present_when):
        response = responses[condition.step]
        if problem := _follow(condition.path, response.body):
            return f"present_when[{i}].path: cannot be followed in the response: {problem}"
        if (untouched or not 200 <= response.status < 300) and (
                problem := _wrong_kind(condition, response.body)):
            return f"present_when[{i}]: {problem}"
    return None


NOT_COMPARABLE = "present_when: the operator cannot compare the value found with the expected one"


def _wrong_kind(condition: Condition, body: Any) -> str | None:
    """Why a condition gives the same answer whatever the values are: it compares
    different kinds of values, such as a text with the objects of a list. An empty
    list and null fit everything, because they say nothing about the kind."""
    root, *keys = condition.path.split(".")
    if isinstance(body, Mapping) and body.get("truncated"):
        return None
    try:
        found = _select(body, keys) if root == "body" else 0  # a status is a number
    except CheckError:
        return None  # a field left out of what is shown, or reported by the caller
    op, wanted = condition.op, condition.value
    if op in (Op.EQ, Op.NE) and not _comparable(found, wanted):
        return (f"{op.value} compares {kind_of(wanted)} with {kind_of(found)}, so it gives the "
                "same answer whatever the values are, allowed: a value of the same kind"
                + (", or a path to one field" if isinstance(found, (list, Mapping)) else ""))
    if op is Op.LEN_EQ and (isinstance(wanted, bool) or not isinstance(wanted, int)):
        return f"len_eq compares a length with {kind_of(wanted)}, allowed: a whole number"
    if op in (Op.CONTAINS, Op.NOT_CONTAINS) and isinstance(found, list) and found \
            and not any(_comparable(item, wanted) for item in found):
        kinds = " or ".join(dict.fromkeys(kind_of(item) for item in found))
        return (f"{op.value} looks for {kind_of(wanted)} in a list whose entries are each {kinds}, "
                "so it gives the same answer whatever the values are, allowed: a value of the "
                "same kind, or a path that ends in the field to compare, such as "
                "body.*.<field>, with a single '*'")
    return None


def _comparable(one: Any, two: Any) -> bool:
    if one is None or two is None:
        return True
    return any(isinstance(one, kind) and isinstance(two, kind)
               for kind in (str, (int, float), Mapping, (list, tuple)))


def _follow(path: str, body: Any, filtered: bool = False) -> str | None:
    root, *keys = path.split(".")
    if root != "body" or (filtered and isinstance(body, Mapping) and body.get("truncated")):
        return None
    values = [body]
    for number, key in enumerate(keys, 1):
        following = []
        for value in values:
            if key == "*":
                if value is None:
                    continue
                if isinstance(value, list):
                    following += value
                    continue
            else:
                try:
                    following.append(value[int(key)] if isinstance(value, list) else value[key])
                    continue
                except (KeyError, IndexError, TypeError, ValueError):
                    if filtered and key in BULKY_FIELDS and isinstance(value, Mapping):
                        continue  # left out of what is shown, so nothing is known
            return (f"part {number} after 'body' ('{key}') does not exist, allowed there: "
                    f"{_allowed(value)}")
        values = following
    return None


def _allowed(value: Any) -> str:
    if isinstance(value, Mapping):
        return ("an existing key of an object. A key that the answer leaves out cannot be "
                "tested, also not for being empty")
    if isinstance(value, list):
        return "an existing index of a list, or '*'"
    return "nothing, the path must end before it"
