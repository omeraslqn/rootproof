"""Pure rules for the gate: remedy parts and before/after comparison.

Arms do not import this module.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from typing import Any
from urllib.parse import unquote

from .types import Action, ApiResponse, Remedy, Tag


class _Absent(str):
    """Written as plain text in a record, yet no text a user can type is this object."""

    def __reduce__(self) -> str:  # a copy is the same object
        return "ABSENT"


ABSENT = _Absent("<absent>")  # compare with `is`: a field may hold the same text
_DERIVED = (".cards", ".shown")

# The only fields a dump may leave out, as "kind.field" ("*" = any kind).
IGNORED_FIELDS = {
    "*.updated": "changes with every write",
    "*.max_permission": "depends on the request, not on data",
    "*.subscription": "known limit: stored user data (who follows what) that is not compared",
    "task.identifier": "follows from the project and the task number",
    "task.position": "placement; seen through the listings",
    "task.bucket_id": "placement; seen through the listings",
    "task.buckets": "placement; seen through the listings",
    "project.views": "dumped as its own entries",
    "project.position": "renumbered by the server; the worlds compare the relative order",
    "column.tasks": "dumped as its own entries",
    "column.count": "follows from the listing",
}
# Every field that holds a time in Vikunja's answers, at any depth. All other
# text is compared as it is; a time missing here shows up as a change.
TIME_FIELDS = {"created", "updated", "done_at", "due_date", "start_date", "end_date", "reminder"}
_FREE_FORM = "frontend_settings"  # stored for the client as sent, whatever its names
_STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?(Z|[+-]\d\d:\d\d)")
_UNSET = "0001-01-01T00:00:00Z"


def _instant(text: str) -> str:
    """The same moment in UTC, or the text itself if it is not a valid time."""
    if text == _UNSET:
        return "not set"
    if not _STAMP.fullmatch(text):
        return text
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(
            timezone.utc).isoformat()
    except (ValueError, OverflowError):
        return text


def _plain(name: str, value: Any) -> Any:
    """Compare instants, not time zones, and skip nested 'updated' stamps."""
    if name == _FREE_FORM:
        return value
    if isinstance(value, Mapping):
        return {k: _plain(k, v) for k, v in value.items()
                if not (k == "updated" and isinstance(v, str) and _STAMP.fullmatch(v))}
    if isinstance(value, list):
        return [_plain(name, v) for v in value]
    return _instant(value) if name in TIME_FIELDS and isinstance(value, str) else value


def flatten(key: str, item: Mapping[str, Any]) -> dict[str, Any]:
    """Every field of one object as {"key.field": value}, except IGNORED_FIELDS.

    `key` looks like "task[4]" or "project[1].view[2]". Use this in `World.dump`
    so that a field nobody thought of is compared instead of overlooked.
    """
    kind = key.rsplit(".", 1)[-1].split("[")[0]
    return {
        f"{key}.{name}": _plain(name, value)
        for name, value in item.items()
        if f"*.{name}" not in IGNORED_FIELDS and f"{kind}.{name}" not in IGNORED_FIELDS
    }


def succeeded(responses: Sequence[ApiResponse | None]) -> bool:
    """Every API action returned 2xx (None: not an API action). A trial where
    this is false is invalid: it says nothing about whether a remedy works."""
    return all(r is None or 200 <= r.status < 300 for r in responses)


def needed_actions(
    remedy: Remedy,
    failing: Callable[[tuple[Action, ...]], set[int]],
    cures: Callable[[tuple[Action, ...]], bool],
) -> tuple[Action, ...]:
    """Remove unneeded actions one by one until none can be removed.

    Count parts only on the result: a needless call that depends on another
    needless call would otherwise tie independent parts together.

    `failing(actions)` gives the positions of the actions that do not succeed
    on a fresh copy; `cures(actions)` whether all succeed, the symptom is gone
    and the goal is reached. An action goes together with the steps that fail
    once it is gone, so "make a mess, then clean it up" is removed too. Nothing
    is removed unless what is left still cures.
    """
    kept = tuple(sorted(remedy.actions, key=lambda a: a.tag is Tag.VERSION))
    i = len(kept) - 1  # backwards: later steps depend on earlier ones
    while i >= 0:
        rest = kept[:i] + kept[i + 1 :]
        bad = failing(rest) if rest else set()
        rest = tuple(a for j, a in enumerate(rest) if j not in bad)
        if rest and cures(rest):
            kept, i = rest, len(rest)  # start again: others may be unneeded now
        i -= 1
    return kept


def group_parts(
    remedy: Remedy, runs: Callable[[tuple[Action, ...]], bool]
) -> tuple[tuple[Action, ...], ...]:
    """Join components that cannot run on their own with what they depend on.

    `runs(actions)` reports whether all actions succeed on a fresh copy. A
    failing component joins the first earlier component that makes it run,
    otherwise everything before it. Pass a remedy reduced by `needed_actions`.
    """
    order = {id(a): i for i, a in enumerate(remedy.actions)}

    def in_order(actions: tuple[Action, ...]) -> tuple[Action, ...]:
        return tuple(sorted(actions, key=lambda a: order[id(a)]))

    parts: list[tuple[Action, ...]] = []
    for component in remedy.components().values():
        if runs(component) or not parts:
            parts.append(component)
            continue
        for i, part in enumerate(parts):
            if runs(in_order(part + component)):
                parts[i] = in_order(part + component)
                break
        else:
            parts = [in_order(sum(parts, ()) + component)]
    return tuple(parts)


def unchanged(before: Mapping[str, Any], after: Mapping[str, Any], key: str) -> bool:
    """Both or neither have the key, with an equal value. Equal also as JSON:
    for Python alone, true equals 1."""
    if key not in before or key not in after:
        return key not in before and key not in after
    a, b = before[key], after[key]
    return a == b and json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def diff(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, list[Any]]:
    """{key: [old, new]}, with ABSENT where only one side has the key."""
    return {
        k: [before.get(k, ABSENT), after.get(k, ABSENT)]
        for k in sorted(before.keys() | after.keys())
        if not unchanged(before, after, k)
    }


def field_name(key: str) -> str:
    """Dump key without ids, as an arm would know it: "project[3].view[1].title"
    becomes "view.title". "x[1].before[2]" (order) comes from "x.position"."""
    if order := re.fullmatch(r"(?:.*\.)?(\w+)\[-?\d+\]\.before\[-?\d+\]", key):
        return order[1] + ".position"
    return ".".join(re.sub(r"\[-?\d+\]", "", key).split(".")[-2:])


def content_changes(
    before: Mapping[str, Any], after: Mapping[str, Any], is_content: Callable[[str], bool]
) -> dict[str, list[Any]]:
    """Customer content that changed or disappeared. New entries are fine."""
    return {k: v for k, v in diff(before, after).items() if v[0] is not ABSENT and is_content(k)}


def _sets(action: Action, key: str) -> bool:
    """Whether the call writes to the very object that `key` belongs to."""
    if action.call is None or not isinstance(action.call.body, Mapping):
        return False
    path = action.call.path.split("?")[0]
    if key.startswith("user."):
        return path.startswith("/user")
    return _path_ids(path) == re.findall(r"\[(-?\d+)\]", key)


def _path_ids(path: str) -> list[str]:
    return re.findall(r"/(-?\d+)(?=/|$)", path)


def _same_name(a: str, b: str) -> bool:
    """The application ignores upper and lower case in field names."""
    return a.casefold() == b.casefold()


# What `PUT .../<name>` creates, as kinds of a dump key.
_CREATES = {"projects": "project", "tasks": "task", "views": "view", "buckets": "column",
            "labels": "label", "filters": "filter"}


def _creates(
    action: Action, response: ApiResponse | None, key: str, after: Mapping[str, Any]
) -> bool:
    """Whether the new entry `key` belongs to the object that this call says it
    created: the object itself, or what the server puts into it."""
    if action.call is None or action.call.method != "PUT" or response is None:
        return False
    if not isinstance(response.body, Mapping):
        return False
    kind = _CREATES.get(unquote(action.call.path.split("?")[0]).rstrip("/").rsplit("/", 1)[-1])
    made = {(kind, response.body.get("id"))}
    for copied in ("project", "task"):  # .../duplicate
        if isinstance(entry := response.body.get("duplicated_" + copied), Mapping):
            made.add((copied, entry.get("id")))
    # A saved filter is shown as a project with a negative number.
    made = {(k, n) for k, n in made if isinstance(n, int)}
    made |= {("project", -n - 1) for k, n in made if k == "filter"}
    # The order of two projects, "project[1].before[2]", belongs to both.
    owners = {("project" if k == "before" else k, int(n))
              for k, n in re.findall(r"(\w+)\[(-?\d+)\]", key)}
    owners |= {("project", after.get(f"task[{n}].project_id")) for k, n in owners if k == "task"}
    return bool(owners & made)


def declares(action: Action, key: str, change: list[Any]) -> bool:
    """Whether the call names this change of the object it writes to. For a new
    entry any PUT will do: only the answer tells what it created (`_creates`)."""
    if action.call is None:
        return False
    if change[0] is ABSENT:
        return action.call.method == "PUT"
    if change[1] is ABSENT:
        ids = _path_ids(action.call.path.split("?")[0])
        key_ids = re.findall(r"\[(-?\d+)\]", key)
        return action.call.method == "DELETE" and key_ids[: len(ids)] == ids
    name = key.rsplit(".", 1)[-1]
    return _sets(action, key) and any(_same_name(n, name) for n in action.call.body)


def with_field(actions: Sequence[Action], key: str, value: Any) -> tuple[Action, ...]:
    """The same actions, but every call that writes to the object of `key` sends
    `value` for that field, also if it left the field out. This is only an
    attempt: whether the field ends at `value` has to be measured."""
    name = key.rsplit(".", 1)[-1]
    return tuple(
        Action.api(a.call.method, a.call.path, {
            **{n: v for n, v in a.call.body.items() if not _same_name(n, name)}, name: value})
        if _sets(a, key) else a
        for a in actions)


def is_derived(key: str) -> bool:
    """What a view or column displays. It follows from the stored data."""
    return key.endswith(_DERIVED)


def undeclared_changes(
    before: Mapping[str, Any], after: Mapping[str, Any], actions: Sequence[Action],
    responses: Sequence[ApiResponse | None] | None = None,
) -> dict[str, list[Any]]:
    """Changes that no action names, such as a setting reset by omission. With
    the answers to the actions, a new entry must also belong to what one created.

    Compare dumps taken around the config actions only, before any version
    change, so that a migration is not blamed on the remedy.
    """
    def named(key: str, change: list[Any]) -> bool:
        if change[0] is ABSENT and responses is not None:
            return any(_creates(a, r, key, after)
                       for a, r in zip(actions, responses, strict=True))
        return any(declares(a, key, change) for a in actions)

    return {k: change for k, change in diff(before, after).items()
            if not is_derived(k) and not named(k, change)}
