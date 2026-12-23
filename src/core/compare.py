"""Pure rules for the gate: remedy parts and before/after comparison.

Arms do not import this module.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from typing import Any

from .types import Action, ApiResponse, Remedy, Tag

ABSENT = "<absent>"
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
_STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)")


def _plain(value: Any) -> Any:
    """Compare instants, not time zones, and skip nested 'updated' stamps."""
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items() if k != "updated"}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, str) and _STAMP.fullmatch(value):
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.year > 1:  # year 1 means "not set" and cannot be converted
            return moment.astimezone(timezone.utc).isoformat()
        return "not set"
    return value


def flatten(key: str, item: Mapping[str, Any]) -> dict[str, Any]:
    """Every field of one object as {"key.field": value}, except IGNORED_FIELDS.

    `key` looks like "task[4]" or "project[1].view[2]". Use this in `World.dump`
    so that a field nobody thought of is compared instead of overlooked.
    """
    kind = key.rsplit(".", 1)[-1].split("[")[0]
    return {
        f"{key}.{name}": _plain(value)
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


def diff(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, list[Any]]:
    return {
        k: [before.get(k, ABSENT), after.get(k, ABSENT)]
        for k in sorted(before.keys() | after.keys())
        if before.get(k, ABSENT) != after.get(k, ABSENT)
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
    return {k: v for k, v in diff(before, after).items() if v[0] != ABSENT and is_content(k)}


def _names(body: Any) -> set[str]:
    if isinstance(body, Mapping):
        return set(body) | {n for v in body.values() for n in _names(v)}
    return {n for v in body for n in _names(v)} if isinstance(body, list) else set()


def _declares(action: Action, key: str, change: list[Any]) -> bool:
    if action.call is None:
        return False
    path = action.call.path.split("?")[0]
    path_ids = re.findall(r"/(-?\d+)(?=/|$)", path)
    key_ids = re.findall(r"\[(-?\d+)\]", key)
    if change[0] == ABSENT:
        return action.call.method == "PUT"
    if change[1] == ABSENT:
        return action.call.method == "DELETE" and key_ids[: len(path_ids)] == path_ids
    if key.startswith("user."):
        same_object = path.startswith("/user")
    else:
        same_object = path_ids == key_ids
    return same_object and key.rsplit(".", 1)[-1] in _names(action.call.body)


def undeclared_changes(
    before: Mapping[str, Any], after: Mapping[str, Any], actions: Sequence[Action]
) -> dict[str, list[Any]]:
    """Changes that no action names, such as a setting reset by omission.

    Compare dumps taken around the config actions only, before any version
    change, so that a migration is not blamed on the remedy.
    """
    return {
        k: change
        for k, change in diff(before, after).items()
        if not k.endswith(_DERIVED) and not any(_declares(a, k, change) for a in actions)
    }
