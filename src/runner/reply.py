"""The reply a support person may send after approving it.

Everything in it comes from fixed sentences, from the gate's comparison of the
user data before and after the remedy, and from names in the untouched
installation. Nothing the model wrote is copied: no path, body, header,
hypothesis or draft, and no title or free text that the remedy itself stored.
A value the remedy set is shown only if it is a number, true or false, a date, a
known time zone, a short project prefix, a column that was there before, or a filter made
of known fields and such values. The proposal is used only to look
up *which* measured change belongs to which step.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from zoneinfo import available_timezones

from core.compare import ABSENT, undeclared_changes
from core.types import (
    Action, ActionKind, Case, CheckCode, Durability, GateResult, Proposal, Verdict,
)

_CAUSE = {
    Verdict.SOFTWARE_BUG: "We treat this as a fault in version {installed}.",
    Verdict.MISCONFIGURATION: "We treat this as something in the settings or the setup.",
    Verdict.TWO_CAUSES: "We treat this as something that needs two separate corrections.",
}
# The same with the reason, only if the gate made these checks and they passed. The first set
# is then not listed a second time under what was measured.
_CAUSE_WHY = {
    Verdict.SOFTWARE_BUG: (
        {CheckCode.VERSION_ONLY, CheckCode.SYMPTOM_AFTER}, set(),
        "With the same data and settings, the newer version removed the problem on every copy we "
        "tested, so we treat this as a fault in version {installed}."),
    Verdict.MISCONFIGURATION: (
        {CheckCode.VERSION_ONLY, CheckCode.SYMPTOM_AFTER}, set(),
        "The newer version alone did not remove the problem on any copy we tested, but the steps "
        "below removed it on every copy, so we treat this as something in the settings or the "
        "setup."),
    Verdict.TWO_CAUSES: (
        {CheckCode.EACH_PART_ALONE}, {CheckCode.SYMPTOM_AFTER},
        "Two separate corrections were both needed, among the solutions we tried. This does not "
        "prove that there are two unrelated causes."),
}
_ASSUMED = {  # nothing was tested
    Verdict.SOFTWARE_BUG: "It may be a fault in version {installed}.",
    Verdict.MISCONFIGURATION: "It may be something in the settings or the setup.",
    Verdict.TWO_CAUSES: "Two separate corrections may both be needed.",
}
_NOT_PROVEN = (
    "We looked into this, but the cause was not proven, so we do not want to guess or suggest a "
    "change that may not help. Nothing was changed in your installation. A person will look at "
    "it next."
)
_UNTESTED = (
    "Please note: nothing was tested. The following is an unchecked assessment.\n\n{cause}\n\n"
    "A change was proposed with it. Because nobody tried it, it is not described here."
)
# Said only when the gate really made the check and it passed.
_MEASURED = {
    CheckCode.SYMPTOM_BEFORE: "The problem appeared on every untouched copy.",
    CheckCode.SYMPTOM_AFTER: "With the steps above it was gone on every copy.",
    CheckCode.GOAL: "What you were trying to do then worked.",
    CheckCode.DATA: "The data we checked showed no unintended change, and no setting changed besides the "
                    "ones named.",
    CheckCode.HEALTHY: "Unrelated examples kept working.",
    CheckCode.RESTART_ONLY: "Restarting alone did not help.",
    CheckCode.EACH_PART_ALONE: "Neither of the two corrections was enough alone.",
}
_VERSION_ONLY = {
    True: "The newer version alone, with the same data and settings, removed the problem.",
    False: "The newer version alone did not remove the problem.",
}
_LASTING = {
    Durability.HOLDS: "The problem stayed away when normal use continued on a copy.",
    Durability.RETURNS: "This is a temporary solution: when normal use continued on a copy, the "
                        "problem came back.",
    Durability.NOT_TESTED: "Whether the solution lasts was not measured.",
}
MAX_EFFECTS = 8
ELSEWHERE = "another value (it is in the reviewer's record)"
# Where the application's own field name would not be understood.
FIELD_WORDS = {
    "filters": "the settings",
    "filter": "the condition",
    "filter_include_nulls": 'the option "include tasks that have no value set"',
    "default_bucket_id": "the column for new tasks",
    "done_bucket_id": "the column for finished tasks",
    "bucket_configuration_mode": "the way columns are filled",
    "limit": "the task limit",
    "done": "the done mark",
    "done_at": "the completion time",
    "repeat_mode": "the repeat mode",
    "repeat_after": "the repeat interval",
}
_ATOM = (r"(done|priority|percent_?[dD]one|due_?[dD]ate|start_?[dD]ate|end_?[dD]ate|done_?[aA]t|created|updated)"
         r" ?(=|!=|<|<=|>|>=) ?(true|false|[0-9]{1,9}|[0-9]{4}-[0-9]{2}-[0-9]{2}"
         r"|now([+-][0-9]{1,4}[smhHdwMy])?(/[dwMy])?)")
_FILTER = re.compile(rf"{_ATOM}( (&&|\|\|) {_ATOM})*")

Changes = Mapping[str, Sequence[Any]]
Entity = tuple[str, int]  # ("project", 3)
_PART = re.compile(r"(\w+)\[(-?\d+)\]")
# Last word of a creating path -> what it creates.
_CREATES = {"projects": "project", "views": "view", "buckets": "column", "tasks": "task",
            "filters": "filter", "labels": "label"}


# --- safe text -------------------------------------------------------------------

def _quote(text: str) -> str:
    """The installation's own text on one line: no control, invisible or
    direction-changing characters."""
    plain = "".join(" " if unicodedata.category(c)[0] in "CZ" else c
                    for c in unicodedata.normalize("NFC", text))
    plain = " ".join(plain.split()).replace('"', "'")
    return f'"{plain[:80]}..."' if len(plain) > 80 else f'"{plain}"'


def _new_value(field: str, value: Any) -> str | None:
    """A value set by the remedy, or None if it could carry a message."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if not isinstance(value, str):
        return None
    if value == "":
        return "empty"
    known = (
        value in ("true", "false")
        or re.fullmatch(r"[0-9]{1,9}", value)
        or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(T[0-9:.]{5,15}(Z|[+-][0-9]{2}:[0-9]{2})?)?",
                        value)
        or ("timezone" in field and value in available_timezones())
        or (field == "identifier" and re.fullmatch(r"[A-Z0-9]{1,10}", value))
        or (field == "filter" and len(value) <= 200 and _FILTER.fullmatch(value))
    )
    return f'"{value}"' if known else None


def _old_value(value: Any) -> str | None:
    if isinstance(value, str) and value:
        return _quote(value)
    return _new_value("", value)


class Names:
    """Titles of the untouched installation, from `Case.state` (API path -> answer)."""

    def __init__(self, state: Mapping[str, Any]) -> None:
        self.titles: dict[Entity, str] = {}
        for path, items in state.items():
            if path.startswith("/filters/"):
                self._add("filter", [items])
            elif path == "/projects":
                self._add("project", items)
            elif path.endswith("/views"):
                self._add("view", items)
            elif path.endswith("/tasks"):
                for item in items or ():
                    if "project_view_id" in item or "tasks" in item:  # a board's column
                        self._add("column", [item])
                        self._add("task", item.get("tasks"))
                    else:
                        self._add("task", [item])

    def _add(self, kind: str, items: Any) -> None:
        for item in items or ():
            if isinstance(item, Mapping) and isinstance(item.get("title"), str):
                self.titles[kind, item["id"]] = item["title"]

    def __call__(self, kind: str, number: int) -> str:
        title = self.titles.get((kind, number))
        return f"the {kind} {_quote(title)}" if title else f"a new {kind}"


# --- measured changes -> sentences ----------------------------------------------

def single_changes(field: str, old: Any, new: Any) -> list[tuple[str, Any, Any]]:
    """The change itself, or for a group of settings each entry that differs."""
    if isinstance(old, Mapping) and isinstance(new, Mapping):
        return [one for k in dict.fromkeys((*old, *new)) if old.get(k) != new.get(k)
                for one in single_changes(str(k), old.get(k), new.get(k))]
    return [(field, old, new)]


def field_words(field: str) -> str:
    return FIELD_WORDS.get(field) or (
        field.replace("_", " ") if re.fullmatch(r"[a-z_]{1,40}", field) else "a field")


def _column(names: Names, field: str, value: Any) -> str | None:
    """A column named by its number, in words; None if this is not one."""
    if not field.endswith("_bucket_id") or not isinstance(value, int):
        return None
    title = names.titles.get(("column", value))
    return _quote(title) if title else "no column" if value == 0 else "another column"


def _owner(key: str) -> list[Entity]:
    return [(kind, int(number)) for kind, number in _PART.findall(key.rpartition(".")[0])]


def _order(key: str) -> bool:
    return re.search(r"\.before\[-?\d+\]$", key) is not None


def _belongs(action: Action, key: str, change: Sequence[Any]) -> bool:
    """Whether this step accounts for this measured change."""
    if action.call is None or _order(key):
        return False
    path = action.call.path.split("?")[0].rstrip("/")
    ids = [int(n) for n in re.findall(r"/(-?\d+)(?=/|$)", path)]
    body = action.call.body if isinstance(action.call.body, Mapping) else {}
    owner = _owner(key)
    if key.endswith(".cards"):
        if not (path.endswith("/tasks") and "/buckets/" in path):
            return False
        card = body.get("task_id")
        return isinstance(card, int) and _listed(change[0], card) != _listed(change[1], card)
    if key.endswith(".shown"):
        return path.endswith("/position") and bool(owner) \
            and owner[-1] == ("view", body.get("project_view_id"))
    if change[0] == ABSENT:
        return action.call.method == "PUT" and bool(owner) \
            and owner[-1][0] == _CREATES.get(path.rsplit("/", 1)[-1])
    if owner and [n for _, n in owner] != ids:
        return False
    before = {key: change[0]}
    after = {} if change[1] == ABSENT else {key: change[1]}
    return not undeclared_changes(before, after, [action])


def _listed(items: Any, number: int) -> int:
    return items.count(number) if isinstance(items, (list, tuple)) else 0


def _place(names: Names, owner: Sequence[Entity]) -> str:
    """The project that holds something, if it was there before."""
    project = next((n for kind, n in owner if kind == "project"), None)
    title = names.titles.get(("project", project))
    return f" in {_quote(title)}" if title else ""


def _field_steps(names: Names, changes: Changes) -> list[str]:
    """Created and removed things, and changed fields."""
    steps = []
    for key, (old, new) in changes.items():
        if key.endswith((".cards", ".shown")) or _order(key):
            continue
        owner, field = _owner(key), key.rpartition(".")[2]
        if old == ABSENT and owner:
            steps.append(f"Create a new {owner[-1][0]}{_place(names, owner[:-1])}.")
        elif new == ABSENT and owner:
            steps.append(f"Remove {names(*owner[-1])}{_place(names, owner[:-1])}.")
        else:
            thing = names(*owner[-1]) + _place(names, owner[:-1]) if owner else "your user profile"
            for name, was, now in single_changes(field, old, new):
                before = _column(names, name, was) or _old_value(was)
                after = _column(names, name, now) or _new_value(name, now)
                told = f" from {before} to {after}" if before and after else f" to {after}" if after \
                    else " (the new text is not repeated here; it is in the reviewer's record)"
                steps.append(f"Change {field_words(name)} of {thing}{told}.")
    return steps


def _card_steps(names: Names, changes: Changes, card: int) -> list[str]:
    """Where a task went, if it ended up in another column."""
    left: dict[tuple[Entity, ...], int] = {}
    came: dict[tuple[Entity, ...], int] = {}
    for key, (old, new) in changes.items():
        if key.endswith(".cards"):
            *board, (_, column) = _owner(key)
            if _listed(old, card) > _listed(new, card):
                left[tuple(board)] = column
            elif _listed(new, card) > _listed(old, card):
                came[tuple(board)] = column
    steps = []
    for board, column in came.items():
        start = f" from {names('column', left[board])}" if board in left else ""
        steps.append(f"Move {names('task', card)}{start} to {names('column', column)}"
                     f"{_place(names, board)}.")
    return steps


def _effects(names: Names, changes: Changes) -> list[str]:
    """Consequences that no single step names: listings and order."""
    found = []
    for key, (old, new) in changes.items():
        if _order(key):
            found.append(f"The order of your {_PART.findall(key)[0][0]}s changed.")
        owner = _owner(key)
        if not key.endswith(".shown") or ABSENT in (old, new) or not _place(names, owner):
            continue
        where = "In" + _place(names, owner)[3:]
        before, after = Counter(old), Counter(new)
        for task in sorted(before.keys() | after.keys()):
            name = names("task", task)
            if not before[task]:
                found.append(f"{where}, {name} is now listed.")
            elif not after[task]:
                found.append(f"{where}, {name} is no longer listed.")
            elif before[task] > 1 and after[task] == 1:
                found.append(f"{where}, {name} is no longer listed more than once.")
            elif after[task] > 1 and before[task] == 1:
                found.append(f"{where}, {name} is now listed more than once.")
        if before == after:
            found.append(f"{where}, the order of the tasks changed.")
    return list(dict.fromkeys(found))


def _steps(case: Case, names: Names, actions: Iterable[Action], changes: Changes
           ) -> tuple[list[str], int]:
    """Sentences for these steps, and how many of them had no visible effect."""
    steps, silent = [], 0
    for action in actions:
        if action.kind is ActionKind.VERSION and action.value in case.available_versions:
            steps.append(f"Update to version {action.value}.")
        elif action.kind is ActionKind.SERVER_SETTING and action.name in case.server_settings:
            value = _new_value(action.name, action.value)
            steps.append(f"Change the server setting {action.name} from "
                         f"{_old_value(case.server_settings[action.name])} to "
                         f"{value or ELSEWHERE}.")
        else:
            own = {k: c for k, c in changes.items() if _belongs(action, k, c)}
            told = _field_steps(names, own)
            if any(k.endswith(".cards") for k in own):
                told += _card_steps(names, changes, action.call.body["task_id"])
            moved = next((_owner(k) for k in own if k.endswith(".shown")), None)
            if moved:
                task = int(re.findall(r"/(-?\d+)/position", action.call.path)[0])
                told.append(f"Move {names('task', task)} to another place in "
                            f"{names(*moved[-1])}{_place(names, moved)}.")
            silent += not told
            steps += told
    return list(dict.fromkeys(steps)), silent


def _numbered(steps: Iterable[str]) -> list[str]:
    return [f"{n}. {step}" for n, step in enumerate(steps, 1)]


def support_reply(case: Case, accepted: Proposal | None, result: GateResult | None) -> str:
    """`accepted`: None when every proposal was rejected or none was made.
    `result`: None when no gate was used."""
    head = f"About your report: {_quote(case.complaint)}\n\n"
    if accepted is None or not accepted.verdict.definite:
        return f"{head}{_NOT_PROVEN}\n"
    if result is None:
        assumed = _ASSUMED[accepted.verdict].format(installed=case.installed_version)
        return head + _UNTESTED.format(cause=assumed) + "\n"
    passed = {c.code for c in result.checks if c.passed}
    said, also, why = _CAUSE_WHY[accepted.verdict]
    if said | also <= passed:
        cause, passed = why, passed - said
    else:
        cause = _CAUSE[accepted.verdict]
    cause = cause.format(installed=case.installed_version)

    names, changes = Names(case.state), result.remedy_changes or {}
    needed, spare = list(accepted.chosen.remedy.actions), list(result.spare_actions)
    for action in spare:
        needed.remove(action)
    steps, silent = _steps(case, names, needed, changes)
    extra, silent_extra = _steps(case, names, spare, changes)
    extra = [step for step in extra if step not in steps]
    silent += silent_extra

    lines = [cause, "", "What to do:", *_numbered(steps)]
    if extra:
        lines += ["", "Also tried, but not needed for the solution:", *_numbered(extra)]
    if silent:
        lines += ["", f"Proposed actions that had no visible effect: {silent}. "
                  "They are not described here."]
    if effects := _effects(names, changes):
        lines += ["", "What else changed on the copy:", *(f"- {e}" for e in effects[:MAX_EFFECTS])]
        if len(effects) > MAX_EFFECTS:
            lines.append(f"- and {len(effects) - MAX_EFFECTS} more changes, listed in the "
                         "reviewer's record")
    measured = [f"- {text}" for code, text in _MEASURED.items() if code in passed]
    if CheckCode.VERSION_ONLY in passed:
        measured.append(f"- {_VERSION_ONLY[accepted.verdict is Verdict.SOFTWARE_BUG]}")
    where = "through the API on copies of your data, not in a browser"
    lines += ["", f"What we measured, {where}:", *measured] if measured else ["", f"We measured this {where}."]
    lines += ["", _LASTING[result.durability]]
    if result.durability is Durability.RETURNS and result.lasting_remedy:
        lasting, _ = _steps(case, names, result.lasting_remedy.actions, changes)
        lines += ["These steps held in the same test:", *_numbered(lasting)]
    return head + "\n".join(lines) + "\n"
