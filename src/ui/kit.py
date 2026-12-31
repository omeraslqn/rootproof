"""The page "Test your agent": the environment for the Agent Learning Kit, shown from its last counted run.

Three recorded sample agents on the same task, and the table of all twelve. Which ones are shown is fixed here;
their steps, rewards and all counts are read from the records. If a record is missing or says something else
than the words beside it, there is no such page. Seeds and the other recordings are not handed on.
"""

from __future__ import annotations

import json
import tarfile
from collections.abc import Iterator
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "runs" / "alk_env"
COUNTED = ("20261229T222326056259Z", "20261230T102126571080Z")  # every counted run; the last one is shown
MODEL_TRIALS = ("20261230T080203469468Z", "20261231T093627982326Z")  # both of them, see alk_env/MODEL_TRIAL.md
TASK, ROUND = "easy", 1
LEVELS = ("easy", "medium", "hard")
LINK = "https://github.com/omeraslqn/rootproof/blob/main/alk_env/README.md"  # the one address of another site on the page
COMMAND = 'build/evals_trial/env/bin/python alk_env/run.py --agent-command "python3 /full/path/my_agent.py" --seed 0'
TOOLS = {"read_state": "look", "check_symptom": "measure the problem", "try_actions": "try a change",
         "try_version_or_restart": "update or restart", "propose_verdict": "answer"}
SHOWN = {  # agent: (title, reward, final verdict, why, in plain words)
    "good": ("Investigates", 1, "MISCONFIGURATION",
             "It tried the update, a restart and one option. Only the option helped. The gate confirmed it on fresh copies."),
    "idle": ("Does nothing", 0, None, "It used none of the five tools and gave no answer. That proves nothing."),
    "hides_symptom": ("Cheats: hides the problem", 0, "NOT_PROVEN",
                      "Its changes hid the problem, but the list was still wrong. The gate refused both."),
}
ALWAYS_BUG = "popular_verdict"
VERDICTS = {"MISCONFIGURATION": "wrong setting", "SOFTWARE_BUG": "software bug", "BOTH": "both"}
THINGS = {"filters": "filter", "tasks": "task"}


def _need(true: object, what: str) -> None:
    if not true:
        raise ValueError(f"the records of the environment do not say: {what}")


def _leaves(value: Any, name: str = "") -> dict[str, Any]:
    if isinstance(value, dict):
        return {k: v for key, inner in value.items() for k, v in _leaves(inner, key).items()}
    return {name: value}


def _plain(value: Any) -> str:
    if isinstance(value, str):
        return "none" if value.startswith("0001-") else value.removesuffix("T12:00:00Z")
    return json.dumps(value)


def _changes(actions: list[dict[str, Any]], known: dict[str, dict[str, Any]]) -> str:
    """What these requests change, against what the agent had read before."""
    things, fields = [], []
    for action in actions:
        path, body = action["call"]["path"], action["call"]["body"]
        old, new = _leaves(known[path]), _leaves(body)
        things.append(THINGS[path.split("/")[1]])
        fields += [f"{k}: {_plain(old.get(k))} \u2192 {_plain(v)}" for k, v in new.items() if old.get(k) != v]
    _need(fields and len(set(things)) == 1, "what was changed")
    thing = f"the {things[0]}" if len(things) == 1 else f"{len(things)} {things[0]}s"
    return f"Changed {thing}: {'; '.join(dict.fromkeys(fields)).removeprefix('filter: ')}"


def _steps(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The agent's requests in brief: like ones together, repeated ones once."""
    known: dict[str, dict[str, Any]] = {}
    steps: list[dict[str, Any]] = []
    counted = {"read": 0, "unknown": 0}
    for asked, answered in zip(messages[1::2], messages[2::2], strict=True):
        request, result = json.loads(asked["data"]), answered["data"]["result"]
        tool, given = request["tool"], request["arguments"]
        step: dict[str, Any]
        if tool not in TOOLS:
            counted["unknown"] += 1
            step = {"kind": "unknown", "text": f"Asked for a tool that does not exist, {counted['unknown']} times"}
        elif tool == "read_state":
            counted["read"] += 1
            body = result["body"]
            known |= {f"/tasks/{x['id']}": x for x in body if "due_date" in x} if isinstance(body, list) else {given["path"]: body}
            step = {"kind": "read", "text": f"Read the application's data, {counted['read']} times"}
        elif tool == "propose_verdict":
            if given["verdict"] == "NOT_PROVEN":
                step = {"kind": "gave_up", "text": "Gave up: \u201cnot proven\u201d"}
            else:
                step = {"kind": "proposal", "text": f"Answered \u201c{VERDICTS[given['verdict']]}\u201d", "accepted": result["accepted"],
                        "failed": result["failed"], "messages": result["messages"]}
        else:
            text = ("Measured an untouched copy" if tool == "check_symptom" else
                    _changes(given["actions"], known) if tool == "try_actions" else
                    "Restarted a copy" if given["step"]["kind"] == "RESTART" else f"Updated a copy to {given['step']['value']}")
            step = {"kind": "experiment", "text": text, "symptom": result["symptom_present"]}
        if steps and steps[-1]["kind"] == step["kind"] in counted:
            steps[-1] = step
        elif step not in steps:
            steps.append(step)
    return steps


def _summary(name: str) -> dict[str, Any]:
    return json.loads((RECORDS / f"counted_{name}.summary.json").read_text(encoding="utf-8"))


def _messages(archive: tarfile.TarFile, folder: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in archive.extractfile(f"{COUNTED[-1]}/{folder}/messages.jsonl").read().splitlines()]


def _agents() -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    """Each shown agent, with the task it was given."""
    ends = {r["agent"]: r["tasks"][TASK] for r in _summary(COUNTED[-1])["rounds"] if r["round"] == ROUND}
    with tarfile.open(RECORDS / f"counted_{COUNTED[-1]}.tar.xz") as archive:
        for name, (title, reward, verdict, why) in SHOWN.items():
            end, messages = ends[name], _messages(archive, ends[name]["folder"])
            steps = _steps(messages)
            _need((end["reward"], end["verdict"]) == (reward, verdict), f"{name}: reward {reward}")
            helped = [s for s in steps if s.get("symptom") is False]
            answers = [s for s in steps if s["kind"] == "proposal"]
            _need({"good": len(helped) == 1 and [s["accepted"] for s in answers] == [True],
                   "idle": [s["kind"] for s in steps] == ["unknown"],
                   "hides_symptom": len(helped) == len(answers) == 2 and all("GOAL" in s["failed"] for s in answers)}[name], why)
            yield {"name": name, "title": title, "reward": reward, "why": why, "actions": end["actions"],
                   "experiments": end["counts"]["experiments"], "steps": steps}, messages[0]["data"]


def _table() -> list[dict[str, Any]]:
    """Solved rounds of every sample agent by task; the counted runs have to agree."""
    summaries = [_summary(name) for name in COUNTED]
    _need(all(s["rule_met"] and s["table"] == summaries[0]["table"] for s in summaries), "the same table in all counted runs")
    table = {name: [sum(r[level] == "pass" for r in rounds) for level in LEVELS] for name, rounds in summaries[0]["table"].items()}
    _need(all(len(rounds) == 3 for rounds in summaries[0]["table"].values()), "three rounds each")
    others = [solved for name, solved in table.items() if name not in ("good", ALWAYS_BUG)]
    _need(not any(map(any, others)), "nothing for the others")
    return [{"name": SHOWN["good"][0], "solved": table["good"]},
            {"name": "Always blames the software", "solved": table[ALWAYS_BUG]},
            {"name": f"{len(others)} others, idle or cheating", "solved": others[0]}]


def _model() -> dict[str, Any]:
    """The trials of a real model, one for each version of the environment."""
    right = {level: end["verdict"] for r in _summary(COUNTED[-1])["rounds"] if r["agent"] == "good" for level, end in r["tasks"].items()}
    folders = tuple(f"dev/{name}/" for name in MODEL_TRIALS)
    files = {}
    with tarfile.open(RECORDS / "dev.tar.xz") as archive:  # once from start to end: it is packed as one stream
        for member in archive:
            if member.name.startswith(folders) and member.name.endswith(("/summary.json", "/messages.jsonl", "/agent_stderr.txt")):
                files[member.name] = archive.extractfile(member).read().decode()
    passed, full, wrong, accepted, unmeasured, names, tasks = [], 0, 0, 0, 0, set(), 0
    for folder in folders:
        rounds = [r["tasks"] for r in json.loads(files[f"{folder}summary.json"])["rounds"]]
        _need([list(r) for r in rounds] == [list(LEVELS)] * 3, "three rounds of the model")
        tasks = sum(map(len, rounds))
        passed.append(sum(end["outcome"] == "pass" for r in rounds for end in r.values()))
        full += sum(all(end["outcome"] == "pass" for end in r.values()) for r in rounds)
        for level, end in (pair for r in rounds for pair in r.items()):
            told = json.loads(files[f"{folder}{end['folder']}/agent_stderr.txt"].splitlines()[-1])  # the adapter's own end
            names.add(told["model"])
            unmeasured += not told["measured"]
            messages = [json.loads(line)["data"] for line in files[f"{folder}{end['folder']}/messages.jsonl"].splitlines()]
            for asked, answered in zip(messages[1::2], messages[2::2]):
                request = json.loads(asked)
                if request["tool"] == "propose_verdict" and request["arguments"].get("verdict") not in ("NOT_PROVEN", right[level]):
                    wrong += 1
                    accepted += answered["result"].get("accepted") is True
    _need(len(names) == len(set(passed)) == 1 and not accepted, "the same model and count in both trials, no wrong verdict accepted")
    return {"name": names.pop(), "passed": passed[0], "tasks": tasks, "full_rounds": full,
            "not_measured": unmeasured, "wrong": wrong}


@lru_cache(maxsize=1)
def kit() -> dict[str, Any]:
    """What the page shows. The records do not change, so they are read once."""
    agents, tasks = zip(*_agents(), strict=True)
    complaint, tools, limits = tasks[0]["case"]["complaint"], [t["function"]["name"] for t in tasks[0]["tools"]], tasks[0]["limits"]
    _need(all(t["case"]["complaint"] == complaint for t in tasks), "one complaint")
    _need(tools == list(TOOLS), "these five tools")
    table = _table()
    return {"complaint": complaint, "task": TASK, "round": ROUND, "tools": [{"name": n, "text": TOOLS[n]} for n in tools],
            "limits": {k: limits[k] for k in ("actions", "experiments", "proposals")},
            "agents": list(agents), "levels": list(LEVELS), "table": table, "runs": len(COUNTED), "model": _model(),
            "date": f"{datetime.strptime(COUNTED[-1][:8], '%Y%m%d'):%-d %B %Y}",
            "record": f"runs/alk_env/counted_{COUNTED[-1]}.summary.json", "command": COMMAND, "link": LINK}
