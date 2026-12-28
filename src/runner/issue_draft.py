"""A draft for the maintainers of the application, written by code from one finished run.

    PYTHONPATH=src python -m runner.issue_draft runs/stage4/main/<run folder>

It is for a person, who checks it and looks for duplicates before filing. Nothing is sent,
and neither the agent nor the gate ever sees it. Only an accepted verdict names a fault, and
only if a newer version was part of the solution. Everything else becomes a triage note or an
"unresolved" note. A field that the record does not hold is left out.

Not copied: the model's hypotheses, explanations, descriptions and drafts. Its requests are
shown only if the gate itself sent them and saw the problem before the solution and not after.
Text of the installation stands in code spans, where Markdown, mentions and links are inert.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from core.compare import ABSENT, diff, is_derived
from core.logic import CheckError, _select
from core.types import Action, ActionKind, ApiCall, Case, CheckCode, Durability
from runner.reply import (
    MAX_EFFECTS, _LASTING, _MEASURED, Names, _belongs, _column, _effects, _new_value, _order, _owner, _place, _steps,
    field_words, single_changes,
)

BUG, SETTING, BOTH = "SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES"
MAX_TEXT = 300
# Words that the application itself uses for a view; safe to repeat.
VIEW_WORDS = {"list", "gantt", "table", "kanban", "manual", "none", "filter"}
NOTE = ("> **Draft, not filed.** Written by code from the record of one run. A person must check it and "
        "search the tracker for duplicates before filing it. Delete this note afterwards.")
NO_DRAFT = "No draft: the record is incomplete"
# Failed check -> why the proposal was turned down. The first match in this order counts.
REFUSED = {
    "FORM": "it was incomplete or contradicted itself",
    "HYPOTHESIS": "the investigator's own experiments did not back it",
    "SYMPTOM_BEFORE": "the untouched copies did not all show the problem",
    "ACTIONS": "one of its steps did not succeed",
    "SYMPTOM_AFTER": "the problem was still there",
    "GOAL": "the customer still could not do what they wanted",
    "HEALTHY": "an unrelated example stopped working",
    "DATA": "it changed customer data, or a setting that it did not name",
    "OTHER_TIMES": "it failed at another time of the day",
    "RULE": "a rule of the application, such as a limit, no longer held",
    "MINIMAL": "it contained something that is not needed",
    "RIVAL": "the change it was compared with failed or changed nothing",
}
UNFIT = "the control experiments did not fit it"
OPS = {"eq": "equals", "ne": "is not", "lt": "is below", "gt": "is above", "contains": "contains",
       "not_contains": "does not contain", "len_eq": "has this length:"}


# --- reading a stored run ----------------------------------------------------------

def _load(path: Path) -> Any:
    """One whole file of the record: an object, or the events of a .jsonl file. ValueError if any of it is
    damaged. `read_events` is not used, because it stops at a broken line without a word."""
    if not path.exists():
        raise ValueError(f"{path.name} is missing")
    try:
        text = path.read_text(encoding="utf-8")
        if path.suffix != ".jsonl":
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError
            return data
        *lines, rest = text.split("\n")
        events = [json.loads(line) for line in lines]
    except ValueError:  # not UTF-8, not JSON or not an object
        raise ValueError(f"{path.name} is empty or broken") from None
    if rest or not all(isinstance(e, dict) and e.get("seq") == n and isinstance(e.get("type"), str)
                       and isinstance(e.get("data"), dict) for n, e in enumerate(events)):
        raise ValueError(f"{path.name} has missing or damaged lines")
    return events


def _check(run: Mapping[str, Any]) -> None:
    """ValueError unless the files of a run are whole and tell the same story."""
    result, events, gate = run["result"], run["events"], run["gate"]
    replay = run["replay"]
    if not isinstance(result.get("status"), str) or not isinstance(result.get("verdict"), (str, type(None))):
        raise ValueError("result.json is empty or broken")
    if not isinstance(replay.get("installed_version"), str) or not replay["installed_version"].strip():
        raise ValueError("replay.json does not name the installed version")
    if not events or events[0]["type"] != "start" or events[-1]["type"] != "end":
        raise ValueError("events.jsonl has missing or damaged lines")
    if replay.get("case_id") != events[0]["data"].get("case_id") or any(
            replay.get(k) != result.get(k) or events[-1]["data"].get(k) != result.get(k)
            for k in ("status", "verdict")):
        raise ValueError("replay.json, events.jsonl and result.json disagree on the case or outcome")
    for event in gate:
        if event["type"] == "gate_copy" and event["data"].get("trial") == "version":
            if event["data"]["actions"][0]["value"] == replay["installed_version"]:
                raise ValueError("replay.json names the compared version as the installed one")
    if next((e["data"].get("text") for e in events if e["type"] == "reply"), None) != result.get("reply"):
        raise ValueError("result.json and events.jsonl hold different replies")
    if next((e["data"].get("gate") for e in events if e["type"] == "gate_used"), None) != "CodeGate":
        if events[0]["data"].get("arm") != "k2" and result.get("verdict") in (BUG, SETTING, BOTH):
            raise ValueError("events.jsonl has no code gate for this verdict")
        return  # an arm without this gate has no decisions to compare
    decided = [e["data"].get("result") for e in gate if e["type"] == "gate_result"]
    begun = sum(e["type"] == "gate_start" for e in gate)
    if (decided != [e["data"].get("result") for e in events if e["type"] == "gate"]
            or [e["data"].get("accepted") for e in gate if e["type"] == "gate_result"] !=
               [e["data"].get("accepted") for e in events if e["type"] == "gate"]):
        raise ValueError("gate.jsonl and events.jsonl hold different decisions of the gate")
    # A run that broke off inside the gate has a last proposal without a decision.
    if begun != len(decided) and (result["status"] == "completed" or begun != len(decided) + 1
                                  or result.get("gate_copies") != sum(e["type"] == "gate_copy" for e in gate)):
        raise ValueError("gate.jsonl has missing or damaged lines")
    last = next((e["data"] for e in reversed(gate) if e["type"] == "gate_result"), {})
    accepted = last["result"].get("proposed") if last.get("accepted") is True else None
    if accepted and (not last["result"].get("checks") or
                     not all(c["passed"] is True for c in last["result"]["checks"])):
        raise ValueError("gate.jsonl does not show every check passing")
    if accepted != (result["verdict"] if result.get("verdict") in (BUG, SETTING, BOTH) else None):
        raise ValueError("the verdict in result.json is not the last decision in gate.jsonl")


def read_run(folder: Path) -> dict[str, Any]:
    """The records of a finished run. If the playbook decided a routed run, the measurements are in the
    playbook's own folder beside it. If the record is not complete, only "problem" is returned."""
    try:
        result = _load(folder / "result.json")
        if result.get("decided_by") == "playbook":
            if not isinstance(result.get("playbook_run"), str):
                raise ValueError("result.json does not name the run of the playbook")
            routed = _load(folder / "events.jsonl")
            folder = folder.parent / Path(result["playbook_run"]).name
            source = _load(folder / "result.json")
            if (len(routed) != 2 or [e["type"] for e in routed] != ["start", "end"]
                    or routed[0]["data"].get("route") != {"playbook_run": folder.name, "playbook_decided": True}
                    or any(routed[1]["data"].get(k) != result.get(k)
                           for k in ("status", "verdict", "decided_by", "playbook_run"))
                    or any(source.get(k) != result.get(k) for k in ("status", "verdict", "reply"))):
                raise ValueError("the routed run does not match its playbook")
        run = {"result": result, "events": _load(folder / "events.jsonl"),
               "gate": _load(folder / "gate.jsonl"), "replay": _load(folder / "replay.json")}
        _check(run)
        if result.get("decided_by") == "playbook" and (
                run["events"][0]["data"].get("arm") != "k1"
                or routed[0]["data"].get("case_id") != run["replay"]["case_id"]):
            raise ValueError("the routed run does not name the same case as the playbook")
        return run
    except ValueError as error:
        return {"problem": str(error)}
    except (KeyError, IndexError, TypeError, AttributeError):
        return {"problem": "a record has an unexpected format"}


def _action(data: Mapping[str, Any]) -> Action:
    call = data.get("call")
    return Action(ActionKind(data["kind"]), call and ApiCall(call["method"], call["path"], call["body"]),
                  data.get("name"), data.get("value"))


def _key(actions: Iterable[Action]) -> tuple[str, ...]:
    """Equal changes, equal key: the gate measures them once, under any trial name."""
    ordered = sorted(actions, key=lambda a: a.kind is ActionKind.VERSION)  # as the gate does
    return tuple(a.signature for a in ordered)


class _Run:
    """What the gate recorded, ready for use."""

    def __init__(self, run: Mapping[str, Any]) -> None:
        self.result = run.get("result") or {}
        self.rounds: list[dict[str, Any]] = []  # one for each proposal
        self.dumps: dict[str, dict[str, Any]] = {}
        for event in run.get("gate") or ():
            kind, data = event["type"], event["data"]
            if kind == "gate_start":
                self.rounds.append({"proposal": data["proposal"], "copies": [], "result": None})
            elif kind == "gate_dump":
                self.dumps[data["dump"]] = data["values"]
            elif kind == "gate_copy" and self.rounds:
                self.rounds[-1]["copies"].append(data)
            elif kind == "gate_result" and self.rounds:
                self.rounds[-1]["result"] = data
        copies = [c for r in self.rounds for c in r["copies"]]
        self.failed = sum(bool(c.get("measurement_failed")) for c in copies)
        self.probes: dict[tuple[str, ...], list[Mapping[str, Any]]] = {}
        self.sample: dict[tuple[str, ...], Mapping[str, Any]] = {}
        self.state: Mapping[str, Any] = {}  # the untouched installation
        self.newer = None
        for copy in copies:
            if copy["trial"] == "version":
                self.newer = copy["actions"][0]["value"]
            if not copy.get("probe") or copy.get("clock"):
                continue
            key = _key(map(_action, copy["actions"]))
            self.probes.setdefault(key, []).append(copy["probe"])
            self.sample.setdefault(key, copy)
            self.state = self.state or self.dumps.get(copy.get("before"), {})
        self.names = Names({})
        for key, value in self.state.items():
            if (hit := re.search(r"(\w+)\[(-?\d+)\]\.title$", key)) and isinstance(value, str):
                self.names.titles[hit[1], int(hit[2])] = value
                if hit[1] == "filter":  # the API shows saved filter f as project -f - 1
                    self.names.titles.setdefault(("project", -int(hit[2]) - 1), value)
        last = self.rounds[-1] if self.rounds else None
        proven = last and last["result"] and last["result"]["accepted"] \
            and last["result"]["result"]["proposed"] == self.result.get("verdict") in (BUG, SETTING, BOTH)
        self.accepted = last if proven else None
        self.installed = (run.get("replay") or {}).get("installed_version")
        start = next((e["data"] for e in run.get("events") or () if e["type"] == "start"), {})
        self.clock = start.get("clock")
        said = re.match(r'About your report: "([^"]*)"\n', self.result.get("reply") or "")
        self.complaint = _code(said[1]) + (" (shortened)" if said[1].endswith("...") else "") if said else None

    def remedy(self, proposal: Mapping[str, Any], which: str) -> list[Action]:
        ideas = {h["id"]: h for h in proposal.get("hypotheses") or ()}
        idea = ideas.get(proposal.get(which))
        return [_action(a) for a in idea["remedy"]["actions"]] if idea else []

    def all(self, actions: Iterable[Action], symptom: bool) -> bool:
        """Whether every measured copy with these actions showed (or did not show) the problem."""
        probes = self.probes.get(_key(actions)) or []
        return bool(probes) and all(p["symptom_present"] is symptom for p in probes)

    def between(self, one: Iterable[Action], other: Iterable[Action]) -> Mapping[str, Any]:
        """How two changed copies differed from each other."""
        ends = [self.dumps.get((self.sample.get(_key(a)) or {}).get("after")) for a in (one, other)]
        return diff(*ends) if None not in ends else {}

    def changes(self, actions: Iterable[Action]) -> Mapping[str, Any]:
        """What these actions changed on a copy."""
        copy = self.sample.get(_key(actions)) or {}
        before, after = (self.dumps.get(copy.get(k)) for k in ("before", "after"))
        return diff(before, after) if before is not None and after is not None else {}

    def told(self, actions: Sequence[Action], accepted: Mapping[str, Any] | None = None) -> list[str]:
        """Everything these actions changed on a copy, in the words of the customer's reply.
        `accepted`: the changes of the whole accepted solution, for a part of it whose own copy
        is not on record. The gate has shown that all its steps are needed."""
        measured = self.changes(actions)
        changes = measured or accepted or {}
        case = Case("", "", self.installed or "", (self.newer,) if self.newer else (), "")
        steps, others = [], [a for a in actions if a.kind is not ActionKind.SERVER_SETTING]
        for a in actions:
            if a.kind is ActionKind.SERVER_SETTING and re.fullmatch(r"[a-z_.]{1,60}", a.name):
                value = _new_value(a.name, a.value)
                steps.append(f'Change the server setting "{a.name}"' + (f" to {value}." if value else "."))
        told, silent = _steps(case, self.names, others, changes)
        steps += [t.replace(" (the new text is not repeated here; it is in the reviewer's record)",
                            " (the new value is not repeated here)") for t in told]
        side = self._side_effects({k: c for k, c in measured.items()
                                   if not is_derived(k) and not any(_belongs(a, k, c) for a in others)})
        count = len(steps) + len(side)
        if silent:
            steps.append(f"Requests that changed nothing they named: {silent}.")
        if side:
            steps.append(f"The same attempt also did this, without naming it: {'; '.join(side)}.")
        if accepted is None and count > 1:
            steps.append("Several things changed at once, so the result cannot be put down to one of them.")
        return [_md(t) for t in steps]

    def _side_effects(self, changes: Mapping[str, Any]) -> list[str]:
        """Changes that no request named. A thing that came or went is said once, not field by field."""
        said, moved = [], {}
        for key, (old, new) in changes.items():
            owner = _owner(key)
            if _order(key):
                said.append(f"the order of the {_owner(key + '.')[-2][0]}s changed")
            elif ABSENT in (old, new) and owner:
                things = moved.setdefault((new == ABSENT, owner[-1][0], tuple(owner[:-1])), {})
                things.setdefault(owner[-1][1], set()).add(key.rpartition(".")[2])
            else:
                thing = self.names(*owner[-1]) + _place(self.names, owner[:-1]) if owner else "the user profile"
                for name, was, now in single_changes(key.rpartition(".")[2], old, new):
                    was, now = (f'"{v}"' if isinstance(v, str) and v in VIEW_WORDS
                                else _column(self.names, name, v) or _new_value(name, v) for v in (was, now))
                    said.append(f"changed {field_words(name)} of {thing}"
                                + (f" from {was} to {now}" if was and now else ""))
        for (gone, kind, owner), things in moved.items():
            # A view that is no board any more answers with tasks where its columns were.
            word = "task" if kind == "column" and any("done" in fields for fields in things.values()) else kind
            where = f" of {self.names(*owner[-1])}{_place(self.names, owner[:-1])}" if owner else ""
            many = f"{len(things)} {word}{'' if len(things) == 1 else 's'}"
            said.append(f"removed {many}{where}" if gone else f"added {many}{where}" if word == kind
                        else f"listed {many} where the columns were{where}")
        return list(dict.fromkeys(said))


# --- safe Markdown -------------------------------------------------------------------

def _line(text: str) -> str:
    """One line without control, invisible or direction-changing characters."""
    return " ".join("".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in text).split())


def _code(text: Any) -> str:
    """Text on one line in a code span that it cannot leave."""
    plain = _line(str(text))
    plain = plain if len(plain) <= MAX_TEXT else plain[:MAX_TEXT] + " [shortened]"
    if not plain:
        return "(empty)"
    fence = "`" * (max(map(len, re.findall("`+", plain)), default=0) + 1)
    pad = " " if "`" in plain else ""
    return f"{fence}{pad}{plain}{pad}{fence}"


def _md(sentence: str) -> str:
    """In sentences of `runner.reply` all text of the installation is in double quotes. The
    rest addresses the customer, but the maintainer is not the customer."""
    return re.sub(r'"([^"]*)"|\byour\b', lambda m: "the" if m[1] is None else _code(m[1]), sentence)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


# --- parts of the draft ----------------------------------------------------------------

def _row(run: _Run, label: str, actions: Iterable[Action]) -> list[str]:
    probes = run.probes.get(_key(actions))
    if not probes:
        return []
    return [f"| {label} | {len(probes)} | {sum(p['symptom_present'] for p in probes)} "
            f"| {sum(p['goal_achieved'] for p in probes)} |"]


def _table(run: _Run, extra: Iterable[tuple[str, Sequence[Action]]] = ()) -> list[str]:
    old = run.installed or "installed version"
    rows = _row(run, f"{old}, untouched", ()) + _row(run, f"{old}, only restarted", [Action.restart()])
    if run.newer:
        rows += _row(run, f"{run.newer}, same data and settings", [Action.version(run.newer)])
    for label, actions in extra:
        rows += _row(run, label, actions)
    return ["", "### Measured", "", "| Fresh copies running | Copies | Problem seen | Customer reached the goal |",
            "|---|---|---|---|", *rows] if rows else []


def _result_words(run: _Run, actions: Iterable[Action]) -> str:
    probes = run.probes.get(_key(actions)) or []
    total = len(probes)
    seen, goal, healthy, rule = (sum(p[k] for p in probes) for k in (
        "symptom_present", "goal_achieved", "healthy_ok", "rule_intact"))
    text = f"problem seen on {seen} of {total} copies, goal reached on {goal} of {total}"
    if healthy < total:
        text += f", unrelated examples failed on {total - healthy} of {total}"
    if rule < total:
        text += f", a rule of the application did not hold on {total - rule} of {total}"
    return text


def _also_tried(run: _Run) -> list[str]:
    lines, shown = [], [_key(())] + ([_key([Action.version(run.newer)])] if run.newer else [])  # in the table
    shown += [_key(run.remedy(one["proposal"], "chosen_id")) for one in run.rounds]  # told below or above
    for one in run.rounds:
        rival = run.remedy(one["proposal"], "rival_id")
        if run.probes.get(_key(rival)) and _key(rival) not in shown:
            shown.append(_key(rival))
            told = " ".join(run.told(rival))
            lines.append(f"- For comparison: {told} Result: {_result_words(run, rival)}.")
    for one in run.rounds:
        if one is run.accepted or not one["result"]:
            continue
        failed = {c["code"] for c in one["result"]["result"]["checks"] if not c["passed"]}
        why = "; ".join(text for code, text in REFUSED.items() if code in failed) or UNFIT
        actions = run.remedy(one["proposal"], "chosen_id")
        if "MEASUREMENT" in failed:
            lines.append("- One proposed solution could not be judged, because copies could not be measured.")
        elif failed & {"FORM", "HYPOTHESIS"}:
            lines.append(f"- One proposed solution was turned down before it was measured. Reason: {why}.")
        elif actions and run.probes.get(_key(actions)):
            told = " ".join(run.told(actions))
            lines.append(f"- Tried as the whole solution and turned down: {told} "
                         f"Result: {_result_words(run, actions)}. Reason: {why}.")
        else:
            lines.append(f"- One proposed solution gave no usable result. Reason: {why}.")
    if lines and not run.accepted:
        lines = ["None of these is a proven cause.", "", *lines]
    return ["", "### Also tried", "", *lines] if lines else []


def _without_accounts(value: Any) -> Any:
    """A request body without null fields and without account objects."""
    if isinstance(value, Mapping):
        return {k: _without_accounts(v) for k, v in value.items() if v is not None
                and "username" not in k and not (isinstance(v, Mapping) and "username" in v)}
    if isinstance(value, list):
        return [_without_accounts(v) for v in value if not (isinstance(v, Mapping) and "username" in v)]
    return value


def _value(condition: Mapping[str, Any], steps: Sequence[Mapping[str, Any]]) -> str:
    """What the application answered at the place that the condition looks at."""
    step = steps[condition["step"]]
    root, *keys = condition["path"].split(".")
    return _json(step["status"] if root == "status" else _select(step["body"], keys))


def _requests(run: _Run) -> tuple[str, list[str]]:
    """The requests that show the problem, and the answers before and after. Empty unless the
    gate saw the difference itself."""
    check = run.accepted["proposal"].get("symptom_check")
    copies = {c["trial"]: c for c in reversed(run.accepted["copies"]) if c["trial"].startswith("arm_check")}
    before, after = copies.get("arm_check_before") or {}, copies.get("arm_check_after") or {}
    if not check or before.get("symptom_present") is not True or after.get("symptom_present") is not False:
        return "", []
    sent = [f"{n}. {s['method']} {s['path']}" + (
        f"  {_json(_without_accounts(s['body']))}" if s.get("body") is not None else "")
        for n, s in enumerate(check["steps"], 1)]
    sent = [_line(line) for line in sent]
    lines = []
    try:
        for c in check["present_when"]:
            lines.append(
                f"- Answer to request {c['step'] + 1}, {_code(c['path'])}: {_code(_value(c, before['steps']))} on the "
                f"untouched copy, {_code(_value(c, after['steps']))} on the copy with the solution. The problem "
                f"counts as seen if it {OPS[c['op']]} {_code(_json(c['value']))}.")
    except (CheckError, KeyError, IndexError):  # an old or unusual record
        return "", []
    return "\n".join(sent), lines


def _span(numbers: Sequence[int]) -> str:
    """Task numbers in short: 1 to 25, 30."""
    parts: list[list[int]] = []
    for n in numbers:
        if parts and n == parts[-1][-1] + 1:
            parts[-1].append(n)
        else:
            parts.append([n])
    return ", ".join(f"{p[0]} to {p[-1]}" if len(p) > 2 else ", ".join(map(str, p)) for p in parts)


def _view(state: Mapping[str, Any], at: str, number: int, cards: dict[int, list[str]]) -> str:
    """One view with its columns. Notes in `cards` which column a task is in."""
    kind, own, mode = (state.get(f"{at}.{f}") for f in ("view_kind", "filter", "bucket_configuration_mode"))
    notes = [str(kind)] if kind in VIEW_WORDS else []
    if isinstance(own, Mapping) and own.get("filter"):
        notes.append(f"filter {_code(own['filter'])}")
    if mode in VIEW_WORDS and mode != ("manual" if kind == "kanban" else "none"):
        notes.append(f"columns filled by {mode}")
    columns = []
    for key, name in state.items():
        if not (hit := re.fullmatch(re.escape(at) + r"\.column\[(\d+)\]\.title", key)):
            continue
        column, more = int(hit[1]), []
        if limit := state.get(f"{at}.column[{column}].limit"):
            more.append(f"limit {limit}")
        for field, word in (("default_bucket_id", "for new tasks"), ("done_bucket_id", "for finished tasks")):
            more += [word] if state.get(f"{at}.{field}") == column else []
        columns.append(f"{column} {_code(name)}" + (f" ({', '.join(more)})" if more else ""))
        for card in dict.fromkeys(state.get(f"{at}.column[{column}].cards") or ()):
            cards.setdefault(card, []).append(str(column))
    notes += [f"columns {', '.join(columns)}"] if columns else []
    return f"{number} {_code(state.get(f'{at}.title', ''))}" + (f" ({'; '.join(notes)})" if notes else "")


def _task(state: Mapping[str, Any], number: int, columns: Sequence[str]) -> str:
    """Everything recorded about a task but its title, so that equal tasks share one line."""
    at, notes = f"task[{number}]", ["done"] if state.get(f"task[{number}].done") else []
    for field, word in (("priority", "priority"), ("due_date", "due"), ("start_date", "starts"),
                        ("end_date", "ends"), ("done_at", "done at"),
                        ("repeat_after", "repeats after seconds:"), ("repeat_mode", "repeat mode")):
        if (value := state.get(f"{at}.{field}")) and value != "not set":
            notes.append(f"{word} {_code(value)}")
    for kind, others in (state.get(f"{at}.related_tasks") or {}).items():
        if re.fullmatch("[a-z]{1,20}", kind) and all(isinstance(o, int) for o in others):
            notes.append(f"relation {_code(kind)} to task {', '.join(map(str, others))}")
    other = [f.replace("_", " ") for f in ("description", "reminders", "percent_done", "labels", "assignees",
                                           "attachments", "comments") if state.get(f"{at}.{f}")]
    notes += [f"also has {', '.join(other)} (not copied here)"] if other else []
    return "; ".join(notes + ([f"in column{'s' if len(columns) > 1 else ''} {', '.join(columns)}"] if columns else []))


def _start(run: _Run) -> list[str]:
    """All starting data on record: saved filters, projects with their views, and tasks."""
    state, lines = run.state, []
    if not state:
        return ["The record holds no starting data. So these steps are not enough to reproduce the problem."]
    if zone := state.get("user.settings.timezone"):
        lines.append(f"- Time zone in the user's profile: {_code(zone)}")
    if run.clock:
        lines.append(f"- Clock of the server at the start: {_code(run.clock)}")
    for key, value in state.items():
        if (hit := re.fullmatch(r"filter\[(\d+)\]\.filters", key)) and isinstance(value, Mapping):
            nulls = value.get("filter_include_nulls")
            lines.append(f"- Saved filter {hit[1]}, {_code(state.get(f'filter[{hit[1]}].title', ''))}, shown as "
                         f"project {-int(hit[1]) - 1}: {_code(value.get('filter') or '')}"
                         + (", including tasks that have no value set" if nulls else ""))
    cards: dict[int, list[str]] = {}
    tasks: dict[int, list[int]] = {}
    known = {int(h[1]) for k in state if (h := re.fullmatch(r"task\[(\d+)\]\.title", k))}
    for number in sorted(known):
        tasks.setdefault(state.get(f"task[{number}].project_id") or 0, []).append(number)
    views: dict[int, list[int]] = {}
    for key in state:
        if hit := re.fullmatch(r"project\[(-?\d+)\]\.view\[(\d+)\]\.title", key):
            views.setdefault(int(hit[1]), []).append(int(hit[2]))
    titled = {int(h[1]) for k in state if (h := re.fullmatch(r"project\[(-?\d+)\]\.title", k))}
    shown = {p: ", ".join(_view(state, f"project[{p}].view[{v}]", v, cards) for v in views[p]) for p in views}
    for project in sorted(titled | views.keys() | tasks.keys(), key=lambda p: (p < 0, abs(p))):
        at = f"project[{project}]"
        head = f"- Project {project}" + (f", {_code(state[f'{at}.title'])}" if project in titled else "")
        if prefix := state.get(f"{at}.identifier"):
            head += f", identifier {_code(prefix)}"
        if parent := state.get(f"{at}.parent_project_id"):
            head += f", inside project {parent}"
        head += ", archived" if state.get(f"{at}.is_archived") else ""
        own = tasks.get(project, [])
        if project > 0:
            head += f", {len(own)} task{'' if len(own) == 1 else 's'}"
        lines.append(head)
        lines += [f"  - Views: {shown[project]}"] if project in shown else []
        alike: dict[str, list[int]] = {}
        for number in own:
            alike.setdefault(_task(state, number, cards.get(number, ())), []).append(number)
        for notes, group in alike.items():
            word = "Task" if len(group) == 1 else f"{len(group)} tasks, numbers"
            lines.append(f"  - {word} {_span(group)}" + (f" ({notes})" if notes else "") + ": "
                         + ", ".join(_code(state[f"task[{n}].title"]) for n in group))
    lines += ["", "Views and columns that the application adds to every new project are listed too. Tasks were "
              "numbered in the order of their creation. Server settings are not in this part of the record."]
    lost = {n for k, v in state.items() if k.endswith((".shown", ".cards")) and isinstance(v, list)
            for n in v if isinstance(n, int)} - known
    lost |= {o for n in known for others in (state.get(f"task[{n}].related_tasks") or {}).values()
             for o in others if isinstance(o, int)} - known
    if lost or not known:
        what = f"task {_span(sorted(lost))}" if lost else "any task"
        return [*lines, "", f"**This data is incomplete:** the record says nothing about {what}. So it is not "
                "enough to reproduce the problem."]
    return [*lines, "", "These are all the projects, views and tasks in the record. It was not tested whether a new "
            "installation with only this data shows the problem."]


def _reproduce(run: _Run, config: Sequence[Action], needed: Sequence[Action]) -> list[str]:
    """`config`: the part of the solution that is a setting, if there is one."""
    sent, answers = _requests(run)
    differences = run.between(config, needed)
    lines = ["Starting data:", "", *_start(run), ""] if run.state else [*_start(run), ""]
    also = " with the setting changed as described below" if config else ""
    old = f"version {run.installed}" if run.installed else "the installed version"
    new = f"version {run.newer}" if run.newer else "the newer version"
    if sent:
        fence = "`" * max([3, *(len(t) + 1 for t in re.findall("`+", sent))])
        lines += [f"Send these requests to a copy running {old}{also}, and to another fresh copy "
                  f"running {new}{also}.", "", f"{fence}text", sent, fence, "",
                  "Paths are relative to the API root. Null fields and account details are left out of the bodies.", ""]
        if not config:  # otherwise the recorded answers differ because of the setting too
            lines += answers
    else:
        lines.append("The gate confirmed no list of requests in this run, so a person has to add what to do with this "
                     "data.")
    if effects := _effects(run.names, differences):
        lines += ["", f"What the application listed in {new}, compared with {old}"
                  f"{', both' + also if config else ''}:", "", *(f"- {_md(e)}" for e in effects[:MAX_EFFECTS])]
    return ["", "### Steps to reproduce on a fresh copy", "", *lines]


def _not_measured(run: _Run, bug: bool) -> list[str]:
    lines = ["- Everything was measured through the API on throwaway copies with synthetic data, nothing in a browser."]
    if run.newer and run.installed:
        lines.append(f"- Only versions {run.installed} and {run.newer} were compared.")
    if bug:
        lines.append("- The source code was not examined, so this draft does not say which part of it is responsible.")
    if run.accepted and run.accepted["result"]["result"].get("durability") == "NOT_TESTED":
        lines.append(f"- {_LASTING[Durability.NOT_TESTED]}")
    if run.failed:
        lines.append(f"- Failed measurements, not counted above: {run.failed}.")
    return ["", "### Not measured", "", *lines]


def _checked(run: _Run, where: str) -> list[str]:
    result = run.accepted["result"]["result"]
    passed = {c["code"] for c in result["checks"] if c["passed"]}
    lines = [f"- {_MEASURED[code]}" for code in (CheckCode.HEALTHY, CheckCode.DATA) if code.value in passed]
    if "OTHER_TIMES" in passed:
        lines.append("- The result was the same at the other times of the day that were tried.")
    if result.get("durability") in ("HOLDS", "RETURNS"):
        lines.append(f"- {_LASTING[Durability(result['durability'])]}")
    return ["", f"{where}:", "", *lines] if lines else []


def _title(text: str, run: _Run, quote: bool = True) -> list[str]:
    return [NOTE, "", f"**Suggested title:** {text}" + (f": {run.complaint}" if quote and run.complaint else ""), ""]


def _report(run: _Run) -> list[str]:
    lines = ["### Report", "", f"In the customer's own wording: {run.complaint}"] if run.complaint else []
    if run.installed:
        lines += ["", f"Installed version: {run.installed}"
                  + (f". Compared with: {run.newer}." if run.newer else ".")]
    return lines


# --- the draft ----------------------------------------------------------------------------

def issue_draft(records: Mapping[str, Any]) -> str:
    """English Markdown for the maintainers, from what `read_run` returns."""
    problem = records.get("problem")
    try:
        return f"{NO_DRAFT} ({problem}).\n" if problem else _draft(_Run(records))
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        # Whole lines, but not of the shape that the runner writes.
        return f"{NO_DRAFT} (a field is missing or has an unexpected form).\n"


def _draft(run: _Run) -> str:
    if run.accepted is None:
        return _unresolved(run)
    result = run.accepted["result"]["result"]
    needed = run.remedy(run.accepted["proposal"], "chosen_id")
    whole, spare = list(needed), [_action(a) for a in result.get("spare_actions") or ()]
    for action in spare:
        needed.remove(action)
    if not run.probes.get(_key(needed)):
        needed, spare = whole, []
    changes = result.get("remedy_changes") or {}
    config = [a for a in needed if a.kind is not ActionKind.VERSION]
    setting = run.told(config, changes) if config else []
    old, new = run.installed or "the installed version", run.newer or "the newer version"
    numbered = [f"{n}. {text}" for n, text in enumerate(setting, 1)]
    two = result["proposed"] == BOTH
    unknown = "How many copies showed this is not in the record."

    if len(config) == len(needed):  # no newer version in the solution, so no fault to report
        said = [f"The newer version alone did not remove the problem ({new})."] \
            if run.newer and run.all([Action.version(run.newer)], True) else []
        said += ["The changes below, in data or settings, removed it on the installed version."] \
            if run.all((), True) and run.all(needed, False) else [
                "The counts below do not all agree with the run's verdict."
                if run.probes.get(_key(needed)) else unknown]
        said += ["Two separate corrections were needed."] if two else []
        return _text([
            *_title("Triage note, not a bug report", run), *_report(run), "",
            f"**No software fault was shown.** {' '.join(said)}", "",
            "This note is meant for triage or for the documentation.",
            *_table(run, [(f"{old}, with the changes below", needed)]), *_checked(run, "With the changes below"),
            "", "### The changes", "", *numbered,
            *_also_tried(run), *_not_measured(run, False)])

    seen = run.all(config, True) and run.all(needed, False)
    alone = run.newer and run.all([Action.version(run.newer)], True)
    if not seen:
        title = f"Possible fault in {old}"
        known = run.probes.get(_key(needed)) and run.probes.get(_key(config))
        claim = f"The run's verdict was a fault in {old}. " + (
            "The counts below do not all agree with it." if known else unknown)
    elif config:
        # The customer's sentence is about the whole problem, so it is not the name of this part.
        title = f"Fault in {old} that remains after a setting is changed, and is gone in {new} with the same change"
        claim = (f"Two separate corrections were needed. This report is about one of them: with the setting below "
                 f"changed, the problem was still there in {old} and gone in {new}. The setting is not part of the "
                 "bug. The customer's wording is about the whole problem, not about this part alone.")
        if alone:
            title += f" ({new} alone did not remove the problem)"
            claim += f" With the setting unchanged, the problem was also there in {new}."
    else:
        title = f"Bug in {old}, not seen in {new}"
        claim = (f"With the same data and settings, the problem was there in {old} and gone in {new}. So the newer "
                 "version already removes it on these copies.")
    extra = [(f"{old}, setting changed as below", config),
             (f"{new}, setting changed as below", needed)] if config else []
    return _text([
        *_title(title, run, quote=not config), *_report(run), "", claim,
        *_table(run, extra), *_checked(run, "With both corrections" if config else "With the newer version"),
        *_reproduce(run, config, needed),
        *(["", "### The setting, a separate matter", "", *numbered] if config else []),
        *_also_tried(run), *_not_measured(run, True)])


def _unresolved(run: _Run) -> str:
    lines = [*_title("Unresolved, not a bug report", run), *_report(run), "",
             "**No cause was proven, so none is named here.**"]
    status = run.result.get("status")
    if status and status != "completed":
        lines += ["", "The run stopped early because of a technical failure, which says nothing about the report."]
    table = _table(run)
    if not table:
        lines += ["", "The record holds no usable measurement on fresh copies for this run."]
    return _text([*lines, *table, *_also_tried(run), *(_not_measured(run, False) if table else ())])


def _text(lines: Iterable[str]) -> str:
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m runner.issue_draft <folder of a finished run>")
    draft = issue_draft(read_run(Path(sys.argv[1])))
    if draft.startswith(NO_DRAFT):
        sys.exit(draft.strip())
    print(draft, end="")
