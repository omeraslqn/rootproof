"""The first screen: one complaint in two installations, a wrong fix that the gate refused, and one run of the agent.

Which recordings are shown is fixed here; every statement and number is read from their
records. If one of them is missing or says something else, there is no such screen.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from runner.batch import read_events

from .view import build

BUG, SETTING = "k1_case-qvte_r1_20261223T181815476180Z", "k1_case-hzmo_r1_20261223T182641760069Z"
REFUSED = "k4_case-qvte_r2_20261223T190859136639Z"
AGENT = "k4_case-wmgo_r2_20261226T113048917277Z"


def _copies(folder: Path, trial: str) -> list[dict[str, Any]]:
    """The copies of the last gate round that were treated in this way."""
    found: list[dict[str, Any]] = []
    for event in read_events(folder / "gate.jsonl"):
        if event["type"] == "gate_start":
            found = []
        elif event["type"] == "gate_copy" and event["data"]["trial"] == trial and event["data"].get("probe"):
            found.append(event["data"])
    return found


def _gone(copies: list[dict[str, Any]]) -> dict[str, int]:
    return {"gone": sum(not c["probe"]["symptom_present"] for c in copies), "copies": len(copies)}


def _board(folder: Path, column: int) -> list[dict[str, Any]]:
    """The board with this column as the untouched installation stored it, no filter applied."""
    for event in read_events(folder / "raw.jsonl"):
        for request in event["data"].get("requests") or ():
            answer = request["response"]
            if request["method"] == "GET" and "?" not in request["path"] and isinstance(answer, list) \
                    and any(isinstance(c, Mapping) and c.get("id") == column and "limit" in c for c in answer):
                return [{"name": c["title"], "limit": c["limit"], "asked": c["id"] == column,
                         "cards": [{"title": t["title"], "finished": t["done"]} for t in c.get("tasks") or ()]}
                        for c in answer]
    raise LookupError("the board is not in the record")


def _side(found: Mapping[str, Any]) -> dict[str, Any]:
    folder = found["playbook"]
    outcome = build(folder, None)["outcome"]
    seen = _copies(folder, "baseline")[0]["probe"]["details"]
    return {"run": found["id"], "case_id": found["case_id"], "verdict": outcome["verdict"], "name": outcome["name"],
            "meaning": outcome["meaning"],
            "board": _board(folder, seen["column"]), "limit": seen["symptom"]["limit"],
            "shown": seen["symptom"]["shown_before"], "stored": seen["limit_rule"]["steps"][0]["held"],
            "update": _gone(_copies(folder, "version")),
            "fix": [t for t in outcome["evidence"]["fix"] if not t.endswith("not needed)")],
            "settings_changed": len(outcome["evidence"]["changes"])}


def _refused(found: Mapping[str, Any]) -> dict[str, Any]:
    folder = found["agent"]
    result = [e for e in read_events(folder / "gate.jsonl") if e["type"] == "gate_result"][-1]["data"]
    copies = _copies(folder, "remedy")
    rules = [c["probe"]["details"]["limit_rule"] for c in copies]
    if result["accepted"] or any(c["probe"]["rule_intact"] for c in copies):
        raise LookupError("this claim was not refused for the rule it breaks")
    return {"run": found["id"], "case_id": found["case_id"], "verdict": found["verdict"], **_gone(copies),
            "limit": rules[0]["settings_original"]["limit"], "new_limit": rules[0]["settings_now"]["limit"],
            "held": min(r["real_cards_at_end"] for r in rules)}


def _handed_over(found: Mapping[str, Any]) -> dict[str, Any]:
    """A run in which the playbook proved nothing and the gate then accepted the agent's answer."""
    alone = build(found["playbook"], None)["outcome"]["verdict"]
    result = [e for e in read_events(found["agent"] / "gate.jsonl") if e["type"] == "gate_result"][-1]["data"]
    if alone != "NOT_PROVEN" or not result["accepted"]:
        raise LookupError("in this run the agent did not go on where the playbook stopped")
    return {"run": found["id"], "case_id": found["case_id"], "verdict": found["verdict"]}


def _right(recordings: Mapping[str, Mapping[str, Any]], side: Mapping[str, Any], arm: str) -> dict[str, int]:
    """In how many recorded runs of the same trial this arm reached the verdict of this side."""
    batch = recordings[side["run"]]["batch"]
    names = [r["verdict"] for r in recordings.values()
             if (r["case_id"], r["batch"], r["arms"]) == (side["case_id"], batch, arm)]
    return {"right": names.count(side["name"]), "runs": len(names),
            "not_proven": names.count("Not proven")}


def opening(recordings: Mapping[str, Mapping[str, Any]], complaints: Mapping[str, str],
            check: Callable[[Mapping[str, Any]], Any]) -> dict[str, Any] | None:
    """Raises if `check` refuses one of the four recordings, or if one says something else."""
    by_run = {name.partition(".")[2]: found for name, found in recordings.items()}
    if not {BUG, SETTING, REFUSED, AGENT} <= by_run.keys():
        return None
    for name in (BUG, SETTING, REFUSED, AGENT):
        check(by_run[name])
    sides = [_side(by_run[BUG]), _side(by_run[SETTING])]
    if len({complaints[s["case_id"]] for s in sides}) != 1:
        raise LookupError("the two installations do not share one complaint")
    for side in sides:
        side["playbook"] = _right(recordings, side, "playbook only")
        side["agent"] = _right(recordings, side, "agent only")
    return {"complaint": complaints[sides[0]["case_id"]], "sides": sides, "refused": _refused(by_run[REFUSED]),
            "agent": _handed_over(by_run[AGENT])}
