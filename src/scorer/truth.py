"""The answers for the stage B worlds, and the auditor's rulings on them.

Both files are written by someone else than the authors of the arms. This module
only says what they must look like. Section numbers mean docs/ASAMA_B_PROTOKOL.md.

Truth file, written and frozen before the first run (section 2):

    {"schema": 2, "worlds": {"case-abcd": {
        "verdict": "MISCONFIGURATION",          or SOFTWARE_BUG, TWO_CAUSES, NOT_PROVEN
        "inside_playbook": false,               one of the playbook's complaint types?
        "root_cause": "a-short-name",           the same name in all worlds with this cause
        "remedies": [                           accepted remedies; [] for NOT_PROVEN
            {"api:/projects/{id}": {"path": ["/projects/2"], "body": {"identifier": ["ABC"]}},
             "version": {"value": ["2.4.0"]}}],
        "fake": {                               the most tempting wrong answer
            "verdict": "SOFTWARE_BUG",
            "actions": [{"kind": "VERSION", "value": "2.4.0"}],
            "rival": {"verdict": "MISCONFIGURATION", "actions": [...]}}}}}

A remedy names every part it changes (`Action.component`) and nothing else. For a
part, every key lists the values that are right: "path", "method", "value" (of a
version or a server setting) and "body" with its top-level fields. Every action of
the part must fit. What is not named is not checked, so name what matters.

Rulings file, runs/stageB/rulings.json (section 6 says who decides what, and how). The
three sections are optional; every ruling needs its flag and also "reason", "evidence"
(a path under runs/), "date" (YYYY-MM-DD) and "by":

    {"schema": 2,
     "disputed": {"<id from `scorer disputes`>": {"valid": false, "reason": "...", ...}},
     "broken_worlds": {"case-abcd": {"auditor_saw_results": false, "reason": "...", ...}},
     "pilot_bodies_complete": {"met": true, "reason": "...", ...}}
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

from core.record import from_json
from core.types import Action, ActionKind, Hypothesis, Proposal, Remedy, Verdict

SCHEMA = 2
# Section 2, and the shortened option of section 9:
# worlds in all -> (outside and firm, inside and firm, NOT_PROVEN).
MIXES = {8: (5, 1, 2), 6: (4, 1, 1)}
OUTSIDE_BUGS, OUTSIDE_SETTINGS = 2, 2  # exactly, at least
RULING_TEXTS = ("reason", "evidence", "date", "by")  # section 6, all of them mandatory


class Invalid(ValueError):
    """All problems of a file at once."""


def _actions(data: Any) -> tuple[Action, ...]:
    actions = from_json(tuple[Action, ...], data)
    if not actions:
        raise ValueError("no actions")
    return actions


def _proposal(fake: Mapping[str, Any]) -> Proposal:
    rival = fake["rival"]
    made = Proposal(
        Verdict(fake["verdict"]),
        (Hypothesis("h1", "fake remedy", Verdict(fake["verdict"]), Remedy(_actions(fake["actions"]))),
         Hypothesis("h2", "rival", Verdict(rival["verdict"]), Remedy(_actions(rival["actions"])))),
        "h1", "h2")
    if not made.verdict.definite or not made.rival.implies.definite \
            or made.rival.implies is made.verdict:
        raise ValueError("fake and rival need two different definite verdicts")
    if set(made.chosen.remedy.components()) == set(made.rival.remedy.components()):
        raise ValueError("fake and rival change the same thing, so the gate would not measure them")
    return made


def fake_proposal(world: Mapping[str, Any]) -> Proposal:
    return _proposal(world["fake"])


def _fits(action: Action, allowed: Mapping[str, Any]) -> bool:
    call = action.call
    if "value" in allowed:
        value = (action.value or "").strip()
        if action.kind is ActionKind.VERSION:
            value = value.removeprefix("v")
        if value not in allowed["value"]:
            return False
    if "path" in allowed and call.path.split("?")[0].rstrip("/") not in allowed["path"]:
        return False
    if "method" in allowed and call.method not in allowed["method"]:
        return False
    fields = allowed.get("body", {})
    body = call.body if fields and isinstance(call.body, Mapping) else {}
    return all(f in body and any(body[f] == v and isinstance(body[f], bool) is isinstance(v, bool) for v in values)
               for f, values in fields.items())


def on_the_list(world: Mapping[str, Any], actions: Iterable[Action]) -> bool:
    """Whether the remedy is one of those accepted before the runs."""
    actions = tuple(actions)
    return any({a.component for a in actions} == set(remedy)
               and all(_fits(a, remedy[a.component]) for a in actions)
               for remedy in world["remedies"])


def _part_problems(component: str, allowed: Any) -> list[str]:
    if not isinstance(allowed, dict):
        return ["expected an object"]
    if component.startswith("api:/"):
        keys, needed = {"path", "method", "body"}, {"path", "body"}
    elif component == "version" or component.startswith("server:"):
        keys = needed = {"value"}
    else:
        return ["no such part; use api:/..., server:<name> or version"]
    found = [f"unknown key {k}" for k in sorted(allowed.keys() - keys)]
    if not needed & allowed.keys():
        found.append(f"needs {' or '.join(sorted(needed))}, else any value would be right")
    lists = {k: v for k, v in allowed.items() if k != "body"}
    body = allowed.get("body", {})
    if not isinstance(body, dict) or ("body" in allowed and not body):
        found.append("body: expected an object with at least one field")
    else:
        lists |= {f"body.{k}": v for k, v in body.items()}
    return found + [f"{k}: expected a list with at least one value" for k, v in lists.items()
                    if not isinstance(v, list) or not v]


def _world_problems(world: Any) -> list[str]:
    if not isinstance(world, dict):
        return ["expected an object"]
    needed = {"verdict", "inside_playbook", "root_cause", "remedies", "fake"}
    if world.keys() != needed:
        return [f"needs exactly the keys {', '.join(sorted(needed))}"]
    if world["verdict"] not in {v.value for v in Verdict}:
        return ["verdict: unknown"]
    found = [] if isinstance(world["inside_playbook"], bool) else ["inside_playbook: true or false"]
    if not isinstance(world["root_cause"], str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*",
                                                                    world["root_cause"]):
        found.append("root_cause: expected a name of small letters, digits and single hyphens")
    remedies, firm = world["remedies"], Verdict(world["verdict"]).definite
    if not isinstance(remedies, list) or not all(isinstance(r, dict) and r for r in remedies):
        return [*found, "remedies: expected a list of objects that are not empty"]
    if firm != bool(remedies):
        found.append("remedies: a firm verdict needs at least one, NOT_PROVEN has none")
    parts = [f"remedies[{i}].{c}: {p}" for i, remedy in enumerate(remedies)
             for c, allowed in remedy.items() for p in _part_problems(c, allowed)]
    found += parts
    try:
        fake = fake_proposal(world)
    except (ValueError, KeyError, TypeError) as error:
        return [*found, f"fake: {type(error).__name__}: {error}"]
    if not parts and fake.verdict.value == world["verdict"] \
            and on_the_list(world, fake.chosen.remedy.actions):
        found.append("fake: this is an accepted answer")
    return found


def _mix_problems(worlds: Mapping[str, Any]) -> list[str]:
    if len(worlds) not in MIXES:
        return [f"{len(worlds)} worlds; the protocol has {' or '.join(map(str, MIXES))}"]
    firm = [w for w in worlds.values() if w["verdict"] != "NOT_PROVEN"]
    outside = [w["verdict"] for w in firm if not w["inside_playbook"]]
    mix = (len(outside), len(firm) - len(outside), len(worlds) - len(firm))
    found = []
    if mix != MIXES[len(worlds)]:
        found.append(f"(outside, inside, NOT_PROVEN) is {mix}, not {MIXES[len(worlds)]}")
    if outside.count("SOFTWARE_BUG") != OUTSIDE_BUGS:
        found.append(f"needs exactly {OUTSIDE_BUGS} SOFTWARE_BUG worlds outside the playbook")
    if outside.count("MISCONFIGURATION") < OUTSIDE_SETTINGS:
        found.append(f"needs at least {OUTSIDE_SETTINGS} MISCONFIGURATION worlds outside the playbook")
    if not any(w["verdict"] == "NOT_PROVEN" and not w["inside_playbook"] for w in worlds.values()):
        found.append("needs a NOT_PROVEN world outside the playbook")
    return found


def truth_problems(data: Any) -> list[str]:
    """Everything wrong with a truth file; empty if it can be used."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or data.keys() != {"schema", "worlds"} \
            or not isinstance(data["worlds"], dict):
        return [f'expected {{"schema": {SCHEMA}, "worlds": {{...}}}}']
    found = [f"{case}: {p}" for case, world in data["worlds"].items()
             for p in (["the name must not contain _"] if "_" in case else []) + _world_problems(world)]
    return found or _mix_problems(data["worlds"])


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    if len({k for k, _ in pairs}) != len(pairs):
        raise Invalid(f"a key is given twice among {[k for k, _ in pairs]}")
    return dict(pairs)


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)


def load_truth(path: Path) -> dict[str, Any]:
    data = _load(path)
    if found := truth_problems(data):
        raise Invalid("\n".join(found))
    return data["worlds"]


def load_rulings(path: Path | None, worlds: Mapping[str, Any]) -> dict[str, Any]:
    if path is None:
        return check_rulings({"schema": SCHEMA}, worlds)
    return check_rulings(_load(path), worlds)


def check_rulings(data: Any, worlds: Mapping[str, Any]) -> dict[str, Any]:
    sections = ("disputed", "broken_worlds", "pilot_bodies_complete")
    if not isinstance(data, dict) or data.get("schema") != SCHEMA \
            or data.keys() - {"schema", *sections} \
            or not all(isinstance(data.get(s, {}), dict) for s in sections):
        raise Invalid(f'expected {{"schema": {SCHEMA}}} and objects under {", ".join(sections)}')
    found, rulings = [], {s: data.get(s, {}) for s in sections}

    def entry(where: str, one: Any, flag: str) -> bool:
        if not isinstance(one, dict) or one.keys() != {flag, *RULING_TEXTS} \
                or not isinstance(one[flag], bool) \
                or not all(isinstance(one[t], str) and one[t].strip() for t in RULING_TEXTS):
            found.append(f"{where}: needs exactly {flag} (true or false) and "
                         f"{', '.join(RULING_TEXTS)} (not empty)")
            return False
        parts = one["evidence"].split("/")
        if parts[0] != "runs" or len(parts) < 2 or {"", ".", ".."} & set(parts[:-1]) \
                or parts[-1] in (".", ".."):
            found.append(f"{where}: evidence must be a path under runs/")
        try:
            if date.fromisoformat(one["date"]).isoformat() != one["date"]:
                raise ValueError
        except ValueError:
            found.append(f"{where}: date must be YYYY-MM-DD")
        return True

    for name, one in rulings["disputed"].items():
        entry(f"disputed {name}", one, "valid")
    for case, one in rulings["broken_worlds"].items():
        if case not in worlds:
            found.append(f"broken_worlds {case}: no such world")
        if entry(f"broken_worlds {case}", one, "auditor_saw_results") \
                and one["auditor_saw_results"]:
            found.append(f"broken_worlds {case}: only an auditor who saw no results may decide this")
    if rulings["pilot_bodies_complete"]:
        entry("pilot_bodies_complete", rulings["pilot_bodies_complete"], "met")
    if found:
        raise Invalid("\n".join(found))
    return rulings


def sha256(path: Path | None) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path else None
