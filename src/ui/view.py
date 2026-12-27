"""Turn the records of one run into what the page shows.

Everything returned here is read from `events.jsonl`, `gate.jsonl`, `raw.jsonl` (only for
the names of things) and `trace_checks.jsonl` of the run. Nothing is estimated, and what
is not in a record is left out. The model's own draft reply is never returned: it is not
checked and may describe things that nobody did.

A step has a title (what was done) and a result (what happened), both one plain line.
Everything else about it is in `lines` and `raw`, which the page folds away.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from core.compare import ABSENT, is_derived
from runner.batch import read_events
from runner.reply import Names, field_words, single_changes

MAX_RAW = 4_000  # characters of one raw answer

TOOLS = {
    "check_symptom": "look for the problem",
    "try_actions": "try a change",
    "try_version_or_restart": "try a version or a restart",
    "read_state": "read data",
    "propose_verdict": "propose a verdict",
}
VERDICTS = {
    "SOFTWARE_BUG": ("Software bug", "Updating alone removed the problem on every copy tested, "
                     "so we treat it as a fault in the installed version."),
    "MISCONFIGURATION": ("Misconfiguration", "Updating alone did not remove the problem, but the tested fix did, "
                         "so we treat it as something in the settings or the setup."),
    "TWO_CAUSES": ("Two causes", "Two separate corrections were both needed, among the fixes that were tried. "
                   "This does not prove two independent root causes."),
    "NOT_PROVEN": ("Not proven", "No cause passed the tests, so none is named and no change is recommended."),
}
BROKE_OFF = "The run broke off for a technical reason. This says nothing about the complaint."
NO_RESULT = {  # end status -> name and text; anything else broke off
    "interrupted": ("Stopped", "The run was stopped before it was finished, so there is no verdict and no reply."),
    "quota": ("No result", "The free model requests ran out in the middle of the run. This says nothing about the complaint."),
    "llm_error": ("No result", "The model service did not answer, so the run ended. This says nothing about the complaint."),
    "llm_refused": ("No result", "The model service refused the requests, so the run ended. This says nothing about the complaint."),
}
# What has to be true, and what is said when it is not.
CHECKS = {
    "MEASUREMENT": ("The gate could measure its copies", "a measurement failed twice"),
    "FORM": ("The claim is complete and can be tested", "the claim was incomplete or contradicted itself"),
    "HYPOTHESIS": ("The investigator had tested exactly this claim before",
                   "the investigator's own experiments do not back this claim"),
    "SYMPTOM_BEFORE": ("The problem shows on every untouched copy",
                       "the problem did not show on every untouched copy"),
    "RIVAL": ("A rival fix was tried for comparison",
              "the rival fix failed or changed nothing, so it was no real comparison"),
    "ACTIONS": ("Every step of the fix works", "a step of the fix did not work"),
    "GOAL": ("The customer can do what they wanted", "the customer still could not do what they wanted"),
    "SYMPTOM_AFTER": ("The problem is gone on every fixed copy", "the problem was still there after the fix"),
    "OTHER_TIMES": ("The fix also works at other times of the day", "the fix failed at another time of the day"),
    "HEALTHY": ("The selected healthy examples still work", "a healthy example that worked before broke"),
    "DATA": ("No unintended change was seen in the monitored customer data, and only the named settings changed",
             "the fix changed customer data or a setting it did not name"),
    "MINIMAL": ("The fix contains nothing that is not needed", "the fix contained something that is not needed"),
    "RULE": ("The application's own rule, such as a limit or a repeat, still holds",
             "a rule of the application, such as a limit or a repeat, no longer held"),
    "RESTART_ONLY": ("A restart alone does not help", "the problem did not stay after a restart alone"),
    "VERSION_ONLY": ("Updating alone does not help", "the problem did not stay after updating alone"),
    "PARTS": ("The fix is one single correction", "the fix is not one single correction of the claimed kind"),
    "EACH_PART_ALONE": ("Neither correction is enough alone", "one correction may be enough alone"),
    "RIVAL_SUFFICIENT": ("The rival fix alone is not enough", "the rival fix alone may be enough"),
    "FACTS": ("The changed setting was wrong for this customer and is right now",
              "it was not shown that the changed setting was wrong for this customer"),
    "VERDICT": ("The control experiments fit the verdict", "the control experiments do not fit the verdict"),
}
# The same check asks for something else under another verdict.
CHECKS_FOR = {
    ("VERSION_ONLY", "SOFTWARE_BUG"): ("Updating alone removes the problem", "updating alone did not remove the problem"),
    ("PARTS", "TWO_CAUSES"): ("There are exactly two separate corrections", "there are not exactly two separate corrections"),
}
# Parts of the gate's note on HYPOTHESIS -> plain reason. The first match counts.
UNBACKED = (
    ("was refuted", "the investigator's own experiments speak against this claim"),
    ("differs from the registered", "this is not the claim that the investigator had tested"),
    ("exactly the remedy", "the investigator had not tested exactly this fix"),
    ("never tested", "the investigator had not tested this claim"),
    ("no result that counts", "the investigator had no usable test of this claim"),
)
# Parts of the reason why nothing ran, or why there is no answer -> plain reason.
NOT_RUN = (
    ("malformed request", "the request was not in the right form"),
    ("already registered with other content", "it reused the name of an earlier idea for a different one"),
    ("no symptom check yet", "it had not yet defined how to recognise the problem"),
    ("already has this value", "the setting already has this value"),
)
NO_ANSWER = (
    ("cannot be evaluated", "the investigator's own way of recognising the problem did not work here"),
    ("did not succeed", "the application refused the change"),
)
TRIALS = {
    "baseline": "untouched", "restart": "restarted only", "version": "newer version only",
    "remedy": "with the fix", "rival": "with the rival fix", "without_some": "fix with a step left out",
    "without_change": "fix with one change left out", "swapped": "fix with a step swapped",
    "bare_creation": "fix with fewer fields", "runs_alone": "one step alone", "part": "one correction alone",
    "needed": "needed steps only", "recurs": "used on after the fix", "lasting": "lasting fix",
    "arm_check_before": "investigator's own check before the fix",
    "arm_check_after": "investigator's own check after the fix",
}
LASTING = {
    "HOLDS": "The problem stayed away when the copy was used on.",
    "RETURNS": "Only a temporary fix: the problem came back when the copy was used on.",
    "NOT_TESTED": "Whether the fix lasts was not measured.",
}
KINDS = {"filter": "saved filter"}  # other things keep their name
SILENT = ("The {who} is not told which control failed. Otherwise it could fit its next answer to the gate "
          "instead of to the facts.")
_SEEN = re.compile(r"symptom=(True|False) goal=(True|False) rule=(True|False) healthy=(True|False)")


# --- names ------------------------------------------------------------------------

@lru_cache(maxsize=64)
def _titles(folder: Path, sizes: tuple[int, ...]) -> dict[tuple[str, int], str]:
    """Titles of tasks, columns and so on, as the application answered. The first one counts,
    which is that of an untouched copy. `sizes` makes a grown record be read again."""
    found: dict[tuple[str, int], str] = {}
    for event in read_events(folder / "gate.jsonl"):
        if event["type"] == "gate_dump":
            for key, value in event["data"]["values"].items():
                if (hit := re.search(r"(\w+)\[(-?\d+)\]\.title$", key)) and isinstance(value, str):
                    found.setdefault((hit[1], int(hit[2])), value)
    for event in read_events(folder / "raw.jsonl"):
        for request in event["data"].get("requests") or ():
            if request.get("method") == "GET" and request.get("status") == 200:
                path = request["path"].split("?")[0].rstrip("/")
                try:
                    answer = Names({path: request["response"]}).titles
                except (KeyError, TypeError):  # not the usual shape, so it names nothing
                    continue
                for key, title in answer.items():
                    found.setdefault(key, title)
    return found


def names_of(folder: Path) -> Names:
    names, files = Names({}), (folder / "gate.jsonl", folder / "raw.jsonl")
    names.titles = _titles(folder, tuple(f.stat().st_size if f.exists() else 0 for f in files))
    return names


def _thing(names: Names, kind: str, number: Any) -> str:
    title, word = names.titles.get((kind, int(number))), KINDS.get(kind, kind)
    return f"the {word} \u201c{title}\u201d" if title else f"a {word}"


# --- words ------------------------------------------------------------------------

def action_text(action: Mapping[str, Any], names: Names) -> str:
    kind, call = action["kind"], action.get("call")
    if kind == "VERSION":
        return f"update to version {action['value']}"
    if kind == "RESTART":
        return "restart"
    if kind == "SERVER_SETTING":
        return f"set the server setting {action['name']} to {action['value']}"
    path = call["path"].split("?")[0].rstrip("/")
    body = call.get("body") if isinstance(call.get("body"), Mapping) else {}
    ids = re.findall(r"/(-?\d+)(?=/|$)", path)
    shape = f"{call['method']} " + re.sub(r"/-?\d+(?=/|$)", "/N", path)
    if shape == "POST /projects/N/views/N/buckets/N/tasks" and isinstance(body.get("task_id"), int):
        return f"move {_thing(names, 'task', body['task_id'])} to {_thing(names, 'column', ids[2])}"
    if shape == "POST /user/settings/general":
        return "change the user's profile settings"
    if shape == "POST /tasks/N/position":
        return f"move {_thing(names, 'task', ids[0])} to another place"
    kinds = {"POST /filters/N": "filter", "POST /projects/N": "project", "POST /projects/N/views/N": "view",
             "POST /projects/N/views/N/buckets/N": "column", "POST /tasks/N": "task"}
    if shape in kinds:
        return f"change {_thing(names, kinds[shape], ids[-1])}"
    return f"send the request {call['method']} {path}"


def _listed(texts: Iterable[str], most: int = 3) -> str:
    texts = list(dict.fromkeys(texts))
    more = f"; and {len(texts) - most} more" if len(texts) > most else ""
    return "; ".join(texts[:most]) + more


def value_text(field: str, value: Any, names: Names) -> str:
    if isinstance(value, bool):
        return "on" if value else "off"
    if field.endswith("_bucket_id") and isinstance(value, int):
        title = names.titles.get(("column", value))
        return f"\u201c{title}\u201d" if title else "no column" if value == 0 else "another column"
    if value is None or value == "":
        return "not set" if value is None else "empty"
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 120 else f"{text[:120]}..."


def change_rows(key: str, old: Any, new: Any, names: Names) -> list[dict[str, str]]:
    """A measured change in words: one row for each single setting."""
    owner = re.findall(r"(\w+)\[(-?\d+)\]", key.rpartition(".")[0])
    field = key.rpartition(".")[2]
    if ABSENT in (old, new):
        kind = KINDS.get(owner[-1][0], owner[-1][0]) if owner else "thing"
        return [{"what": f"a new {kind}" if old == ABSENT else _thing(names, *owner[-1]) if owner else kind,
                 "old": "not there" if old == ABSENT else "there",
                 "new": "created" if old == ABSENT else "removed", "field": key}]
    where = _thing(names, *owner[-1]) if owner else "the user's profile"
    return [{"what": f"{field_words(name)} of {where}", "old": value_text(name, was, names),
             "new": value_text(name, now, names), "field": key if name == field else f"{key}.{name}"}
            for name, was, now in single_changes(field, old, new)]


def _measured_changes(result: Mapping[str, Any], names: Names) -> tuple[list[str], list[dict[str, str]]]:
    """What the application really changed, from the comparison made by the toolbox:
    in short, and in full where the values are long."""
    found = (result.get("reads") or {}).get("data_changes")
    rows = [row for c in (found if isinstance(found, list) else ())
            if not is_derived(c["field"]) and ".before[" not in c["field"]
            for row in change_rows(c["field"], c["before"], c["after"], names)]
    short, full = [], []
    for r in rows:
        if r["new"] in ("created", "removed"):
            short.append(f"{r['what']} is {'gone' if r['new'] == 'removed' else r['new']}")
        elif len(r["old"] + r["new"]) <= 40:
            short.append(f"set {r['what']} from {r['old']} to {r['new']}")
        else:
            short.append(f"change {r['what']}")
            full.append({"label": "Changed", "text": f"{r['what']}: {r['old']} -> {r['new']}"})
    return short, full


def _condition(condition: Mapping[str, Any]) -> str:
    op = {"eq": "equals", "ne": "is not", "lt": "is below", "gt": "is above", "contains": "contains",
          "not_contains": "does not contain", "len_eq": "has length"}.get(condition["op"], condition["op"])
    return f"{condition['path']} {op} {json.dumps(condition['value'], ensure_ascii=False)}"


def detail_text(detail: str) -> str:
    """The gate's note on several copies as counts; any other note unchanged."""
    seen = _SEEN.findall(detail)
    if not seen or len(seen) != len(detail.split(" | ")):
        return detail
    total = len(seen)
    problem, goal, _, healthy = (sum(copy[i] == "True" for copy in seen) for i in range(4))
    return (f"problem seen on {problem} of {total} copies, customer's goal reached on {goal} of {total}, "
            f"the healthy examples still worked on {healthy} of {total}")


def _plain_reason(text: str, table: Iterable[tuple[str, str]], otherwise: str) -> str:
    return next((plain for part, plain in table if part in text), otherwise)


def check_texts(code: str, verdict: str, detail: str = "") -> tuple[str, str]:
    """What the check asks for, and what is said if it failed."""
    asks, failed = CHECKS_FOR.get((code, verdict)) or CHECKS.get(code) or (code, code)
    seen = _SEEN.findall(detail)
    gone = sum(copy[0] == "False" for copy in seen)
    if code == "SYMPTOM_BEFORE" and seen and not gone:
        return asks, "on an untouched copy, other things did not work either"
    if gone and code in ("RESTART_ONLY", "VERSION_ONLY") and (code, verdict) not in CHECKS_FOR:
        what = "a restart alone" if code == "RESTART_ONLY" else "updating alone"
        return asks, f"{what} also made the problem go away ({gone} of {len(seen)} copies)"
    return asks, _plain_reason(detail, UNBACKED, failed) if code == "HYPOTHESIS" else failed


def _raw(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
    return text if len(text) <= MAX_RAW else \
        f"{text[:MAX_RAW]}\n[cut here: {len(text)} characters in the record]"


def verdict_name(verdict: str | None) -> str:
    return VERDICTS[verdict][0] if verdict in VERDICTS else "a verdict that could not be read"


def _some(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


# --- the steps of one run folder ------------------------------------------------------

def _seconds(first: str, later: str) -> float:
    return round((datetime.fromisoformat(later) - datetime.fromisoformat(first)).total_seconds(), 1)


class _Steps:
    """Builds the list of steps of one folder, in the order of its events."""

    def __init__(self, folder: Path, stage: str) -> None:
        self.stage, self.who = stage, "agent" if stage == "agent" else "playbook"
        self.names = names_of(folder)
        self.events = read_events(folder / "events.jsonl")
        self.gates = _gate_rounds(folder)
        self.items: list[dict[str, Any]] = []
        self.known: dict[str, dict[str, Any]] = {}  # ideas by id
        self.status: dict[str, str] = {}
        self._calls: list[dict[str, Any]] = []  # model calls that led to the next step
        self._rounds = iter(self.gates)
        self._open: dict[str, Any] | None = None  # experiment without a result yet
        self._asked: dict[str, Any] = {}  # its request
        self._judged: dict[str, Any] | None = None
        for event in self.events:
            if handler := getattr(self, f"_on_{event['type']}", None):
                handler(event, event["data"])
        if self._judged and self._judged["status"] == "running":
            self._measuring(self._judged)
        self._compare()

    def _compare(self) -> None:
        """An investigator's own check can be wrong. Say so where the gate measured the very same change
        and every one of its copies showed the opposite."""
        measured: dict[str, list[bool]] = {}
        for copy in (c for r in self.gates for c in r["copies"]):
            if copy.get("probe") and not copy.get("clock"):
                measured.setdefault(_key(copy["actions"]), []).append(copy["probe"]["symptom_present"])
        for item in self.items:
            seen = measured.get(item.pop("change", None) or "", [])
            if seen and item["status"] in ("present", "absent") and (item["status"] == "present") not in seen:
                item["note"] = (f"This is the {self.who}'s own check. The gate measured the same on "
                                f"{len(seen)} fresh copies: the problem was {'there' if seen[0] else 'gone'} on all {len(seen)}.")

    def _add(self, event: Mapping[str, Any], kind: str, title: str, status: str = "plain",
             **more: Any) -> dict[str, Any]:
        item = {"id": f"{self.stage}-{event['seq']}", "stage": self.stage, "kind": kind,
                "title": title, "status": status, "result": None, "note": None,
                "at": _seconds(self.events[0]["ts"], event["ts"]), "lines": self._calls, "raw": [], **more}
        self._calls = []
        self.items.append(item)
        return item

    def _notice(self, event: Any, title: str, reason: Any) -> None:
        self._add(event, "notice", title, "error")["lines"].append({"label": "Reason", "text": str(reason)})

    def _on_read(self, event: Any, data: Any) -> None:
        last = self.items[-1] if self.items else None
        calls, self._calls = self._calls, []
        if not last or last["kind"] != "read":
            last = self._add(event, "read", "", paths=[])
        last["lines"] += calls
        response = data.get("response") or {}
        path = data["path"] if isinstance(data["path"], str) else json.dumps(data["path"])
        last["paths"].append(f"{path} (" + (f"HTTP {response['status']}" if response.get("status") else "not read") + ")")
        last["title"] = f"Read data from the untouched installation, {_some(len(last['paths']), 'request')}"
        last["raw"] = [{"label": "Requests", "text": "\n".join(last["paths"])}]

    def _on_llm(self, event: Any, data: Any) -> None:
        calls = ", ".join(TOOLS.get(c, str(c)) for c in data.get("tool_calls") or ())
        tokens = (data.get("tokens") or {}).get("total")
        self._calls = [*self._calls, {
            "label": f"Model call {data['turn']}", "text": f"{data['seconds']} s"
            + (f", {tokens:,} tokens" if tokens else "") + (f", chose to {calls}" if calls else "")}]
        if failed := data.get("failed_attempts"):
            kinds = ", ".join(dict.fromkeys(str(f.get("trouble")).split(":")[0][:40] for f in failed))
            self._notice(event, f"The free model service failed {_some(len(failed), 'time')} ({kinds})",
                         "; ".join(f"{f.get('trouble')}, waited {f.get('pause_s')} s" for f in failed))
        if data.get("error"):
            self._notice(event, "The model gave no answer", data["error"])
            self.items[-1]["id"] += "-error"
        elif "tool_calls" not in data:  # neither an answer nor an error: it was cut off
            self._notice(event, "The model call was interrupted", "the run was stopped before the model answered")
            self.items[-1]["id"] += "-cut"
        elif not calls:
            self._notice(event, "The model answered without choosing a step", "no tool was called")
            self.items[-1]["id"] += "-idle"

    def _on_prediction(self, event: Any, data: Any) -> None:
        actions = data["actions"] if isinstance(data["actions"], list) else []
        if "malformed" in data:
            title = f"Asked to {TOOLS.get(data['tool'], data['tool'])}"
        elif actions:
            title = f"On a copy: {_listed(action_text(a, self.names) for a in actions)}"
        else:
            title = "On an untouched copy: look for the problem"
        item = self._add(event, "experiment", title, "running")
        for guess in (data["predictions"] or ()) if "malformed" not in data else ():
            item["lines"].append({"label": "Predicted before", "text": f"{guess['hypothesis_id']}: " + (
                "the problem stays" if guess["expects_symptom"] else "the problem is gone")})
        if data["tool"] == "check_symptom" and data.get("check"):
            check = data["check"]
            item["lines"].append({"label": "Looks for", "text": check["description"], "words": self.who})
            item["raw"].append({"label": "How the problem is recognised", "text": "\n".join(
                [f"{s['method']} {s['path']}" for s in check["steps"]]
                + [f"present when step {c['step'] + 1}: {_condition(c)}" for c in check["present_when"]])})
        if actions:
            item["raw"].append({"label": "Exact change", "text": _raw(actions)})
        self._open, self._asked = item, data

    def _on_experiment(self, event: Any, data: Any) -> None:
        item, result = self._open, data["result"]
        if item is None:
            return
        self._open = None
        error, present, actions = result["error"] or "", result["symptom_present"], result["actions"]
        turned_back = "Nothing was run or registered" in error
        if turned_back:
            item["status"] = "turned_back"
            item["title"] = item["title"].replace("On a copy: ", "Asked to ").replace(
                "On an untouched copy: ", "Asked to ")
            text = f"Not run: {_plain_reason(error, NOT_RUN, 'the request was not allowed')}."
        elif present is None:
            item["status"] = "unclear"
            text = f"No answer: {_plain_reason(error, NO_ANSWER, 'the measurement failed')}."
        elif present:
            item["status"], text = "present", "The problem is still there." if actions else "The problem is there."
        else:
            item["status"], text = "absent", "The problem is gone." if actions else "The problem was not seen."
        item["result"] = text
        if not turned_back:
            item["change"] = _key(actions)
            changed, full = _measured_changes(result, self.names)
            item["lines"] += full
            others = [action_text(a, self.names) for a in actions if a["kind"] != "API"]
            if changed:  # say what really changed instead of what was sent
                item["title"] = f"On a copy: {_listed([*changed, *others])}"
            if isinstance(self._asked["hypotheses"], list):  # only now are its ideas on record
                self.known |= {h["id"]: h for h in self._asked["hypotheses"]}
        if error:
            item["lines"].append({"label": "Full reason", "text": error})
        for name, status in (result["hypothesis_status"] or {}).items():
            if self.status.get(name) != status and name in self.known:
                self.status[name] = status
                item["lines"].append({
                    "label": f"Idea {name}", "text": self.known[name]["statement"],
                    "badge": status.lower(), "words": self.who})
        item["lines"].append({"label": "Time", "text": f"{data['seconds']} s"})
        if result.get("check_responses"):
            item["raw"].append({"label": "Answer of the application", "text": _raw(result["check_responses"])})

    def _on_measurement_failed(self, event: Any, data: Any) -> None:
        self._notice(event, "A measurement failed" + (
            " and was repeated on another copy" if data["repeated"] else ""), data["trouble"])

    def _on_fault(self, event: Any, data: Any) -> None:
        self._notice(event, "A copy did not start", data["detail"])

    def _on_refused(self, event: Any, data: Any) -> None:
        self._notice(event, f"Asked to {TOOLS.get(data['tool'], 'call the model')}, but none was left", data["reason"])

    def _on_unknown_tool(self, event: Any, data: Any) -> None:
        self._notice(event, "The agent asked for a tool that does not exist", data["name"])

    def _on_abort(self, event: Any, data: Any) -> None:
        self._notice(event, "The run broke off", data["detail"])

    def _on_proposal(self, event: Any, data: Any) -> None:
        proposal = data.get("proposal")
        proposal = proposal if isinstance(proposal, Mapping) else {}
        verdict = proposal.get("verdict") or data.get("claimed_verdict")
        claims = verdict != "NOT_PROVEN"
        item = self._add(event, "proposal", f"The {self.who} proposes: {verdict_name(verdict)}" if claims else
                         f"The {self.who} reports: not proven", claims=claims)
        if not claims:
            item["result"] = "It names no cause."
        if data.get("problem"):
            item["lines"].append({"label": "Problem", "text": str(data["problem"])})
        ideas = {h["id"]: h for h in proposal.get("hypotheses") or ()}
        for label, key in (("Claim", "chosen_id"), ("Rival idea", "rival_id")):
            if idea := ideas.get(proposal.get(key)):
                fix = _listed((action_text(a, self.names) for a in idea["remedy"]["actions"]), 9)
                if key == "chosen_id":
                    item["result"], item["words"] = idea["statement"], self.who
                else:
                    item["lines"].append({"label": label, "text": idea["statement"], "words": self.who})
                item["lines"].append({"label": "Fix" if key == "chosen_id" else "Rival fix", "text": fix})
        if claims and verdict in VERDICTS and proposal:
            self._judged = self._add(event, "gate", "The gate tests this claim on fresh copies of its own", "running",
                                     checks=[], reasons=[], verdict=verdict)
            self._judged["id"] += "-gate"

    def _measuring(self, item: dict[str, Any]) -> None:
        if (found := next(self._rounds, None)) is not None:
            copies = found["copies"]
            item["copies"] = len(copies)
            counts: dict[str, int] = {}
            for copy in copies:
                counts[copy["trial"]] = counts.get(copy["trial"], 0) + 1
            if copies:
                item["result"] = f"{_some(len(copies), 'copy').replace('copys', 'copies')} measured so far."
                item["lines"].append({"label": "Copies", "text": ", ".join(
                    f"{TRIALS.get(name, name)} {count}" for name, count in counts.items())})

    def _on_gate(self, event: Any, data: Any) -> None:
        item, result = self._judged, data["result"]
        if item is None:
            return
        self._measuring(item)
        copies = item.get("copies", 0)
        item["checks"] = []
        for c in result["checks"]:
            asks, failed = check_texts(c["code"], item["verdict"], c["detail"])
            item["checks"].append({"code": c["code"], "text": asks, "passed": c["passed"],
                                   "detail": "" if c["passed"] else detail_text(c["detail"])})
            if not c["passed"]:
                item["reasons"].append(failed)
        item["status"] = "accepted" if data["accepted"] else "refused"
        if data["accepted"]:
            item["title"] = "The gate accepts the claim"
            item["result"] = f"All {len(item['checks'])} checks passed, measured on {copies} fresh copies."
        elif any(c["code"] == "MEASUREMENT" and not c["passed"] for c in result["checks"]):
            item["status"], item["title"] = "error", "The gate could not measure this and decided nothing"
            item["result"] = None
        else:
            item["title"] = "The gate refuses the claim"
            item["result"] = f"Because {_listed(item['reasons'])}."
        item["lines"].append({"label": "Time", "text": f"{data['seconds']} s"})

    def _on_gate_feedback(self, event: Any, data: Any) -> None:
        feedback, item = data["feedback"], self._judged
        self._judged = None
        if feedback["accepted"]:
            return
        if item is None:
            item = self._add(event, "gate", "", checks=[], reasons=[])
        if item["status"] in ("plain", "running"):  # refused for its form, before any copy
            item["title"], item["status"] = "The gate refuses the claim", "refused"
            item["reasons"] = [CHECKS["FORM"][1]]
            item["result"] = f"Because {CHECKS['FORM'][1]}. Nothing was measured."
        failed = {c["code"] for c in item["checks"] if not c["passed"]}
        if failed - set(feedback["failed"]):
            item["note"] = SILENT.format(who=self.who)
        for message in feedback["messages"]:
            item["lines"].append({"label": f"Told the {self.who}", "text": message})
        item["lines"].append({"label": "Left", "text": _some(feedback["proposals_left"], "more proposal")
                              + (", this one was not counted" if data.get("refunded") else "")})


def _gate_rounds(folder: Path) -> list[dict[str, Any]]:
    """The copies the gate measured, one entry for each proposal it took up."""
    rounds: list[dict[str, Any]] = []
    for event in read_events(folder / "gate.jsonl"):
        if event["type"] == "gate_start":
            rounds.append({"proposal": event["data"]["proposal"], "copies": []})
        elif event["type"] == "gate_copy" and rounds:
            rounds[-1]["copies"].append(event["data"])
    return rounds


# --- the evidence behind an accepted verdict ----------------------------------------------

def _key(actions: Iterable[Mapping[str, Any]]) -> str:
    """The gate measures equal actions once, whatever the trial is called."""
    ordered = sorted(actions, key=lambda a: a["kind"] == "VERSION")  # as the gate orders them
    return json.dumps(ordered, sort_keys=True)


def evidence(steps: _Steps) -> dict[str, Any] | None:
    """What the gate measured for the accepted definite proposal, or None."""
    accepted = next((e["data"] for e in reversed(steps.events)
                     if e["type"] == "gate" and e["data"]["accepted"]), None)
    if accepted is None or not steps.gates:
        return None
    proposal, result = steps.gates[-1]["proposal"], accepted["result"]
    ideas = {h["id"]: h for h in proposal["hypotheses"]}
    chosen, rival = ideas[proposal["chosen_id"]], ideas[proposal["rival_id"]]
    measured: dict[str, list[Mapping[str, Any]]] = {}
    trials: dict[str, str] = {}
    for copy in (c for r in steps.gates for c in r["copies"]):
        if copy.get("probe") and not copy.get("clock"):
            key = _key(copy["actions"])
            measured.setdefault(key, []).append(copy["probe"])
            trials.setdefault(copy["trial"], key)
    columns = []
    for name, key in (("Untouched", _key(())), ("Restarted only", trials.get("restart")),
                      ("Updated only", trials.get("version")),
                      ("Rival fix", _key(rival["remedy"]["actions"])),
                      ("With the fix", _key(chosen["remedy"]["actions"]))):
        probes = measured.get(key) if key else None
        if not probes:
            continue
        same = next((c for c in columns if c["key"] == key), None)
        if same:  # for example the fix is the newer version
            same["name"] += f" = {name.lower()}"
            continue
        columns.append({"key": key, "name": name, "copies": len(probes),
                        "problem": sum(p["symptom_present"] for p in probes),
                        "goal": sum(p["goal_achieved"] for p in probes),
                        "healthy": sum(p["healthy_ok"] for p in probes)})
    names = steps.names
    changes = [row for field, change in (result["remedy_changes"] or {}).items()
               if not is_derived(field) for row in change_rows(field, *change, names)]
    before, after = measured.get(_key(())), measured.get(_key(chosen["remedy"]["actions"]))
    return {
        "columns": [{k: v for k, v in c.items() if k != "key"} for c in columns],
        "before": _raw(before[0].get("details")) if before else None,
        "after": _raw(after[0].get("details")) if after else None,
        "changes": changes,
        "checks": sum(c["passed"] for c in result["checks"]),
        "copies": sum(len(r["copies"]) for r in steps.gates),
        "fix": [action_text(a, names) + (" (also tried, not needed)" if a in result["spare_actions"] else "")
                for a in chosen["remedy"]["actions"]],
        "explanation": chosen["statement"], "rival": rival["statement"],
        "rival_fix": [action_text(a, names) for a in rival["remedy"]["actions"]],
        "rival_outcome": _rival_text(
            proposal["verdict"], measured.get(_key(rival["remedy"]["actions"])) or [],
            result["rival_outcome"]),
        "rival_result": _rival_result(measured.get(_key(rival["remedy"]["actions"])) or [], proposal["verdict"], result["rival_outcome"]),
        "lasting": LASTING.get(result["durability"], ""),
        "listings": [{"field": field, "old": _raw(old), "new": _raw(new)}
                     for field, (old, new) in (result["remedy_changes"] or {}).items() if is_derived(field)],
    }


def _rival_text(verdict: str, probes: list[Mapping[str, Any]], outcome: str | None) -> str:
    """What the gate saw on the copies with the rival fix."""
    seen = sum(p["symptom_present"] for p in probes)
    if not probes:
        return "Its result is not recorded."
    if seen == len(probes):
        return "We tried it too: the problem stayed."
    if seen:
        return f"We tried it too: the problem stayed on {seen} of {len(probes)} copies."
    harm = []
    if not all(p["goal_achieved"] for p in probes):
        harm.append("the customer still could not do what they wanted")
    if not all(p["healthy_ok"] for p in probes):
        harm.append("a healthy example that had worked broke")
    if not all(p["rule_intact"] for p in probes):
        harm.append("a rule of the application, such as a limit or a repeat, no longer held")
    if not harm and outcome == "WORKAROUND" and verdict != "SOFTWARE_BUG":
        harm.append("the fix changed customer data or a setting it did not name")
    if harm:
        return f"We tried it too: the problem went away, but {' and '.join(filter(None, (', '.join(harm[:-1]), harm[-1])))}."
    if verdict == "SOFTWARE_BUG":
        return "We tried it too: the problem went away as well. But updating alone is enough, so it is not needed."
    return "We tried it too: the problem went away as well."


def _rival_result(probes: list[Mapping[str, Any]], verdict: str, outcome: str | None) -> list[str]:
    """The same in two or three words, with the colour of the label."""
    text = _rival_text(verdict, probes, outcome)
    if not probes:
        return ["not recorded", ""]
    if "the problem stayed" in text:
        return ["tried, did not help" if text.endswith("the problem stayed.") else "tried, helped only sometimes", "bad"]
    return ["tried, not a clean fix", "bad"] if "went away, but" in text else ["tried, also worked", ""]


def _open_question(stages: Iterable[_Steps]) -> dict[str, Any]:
    """What a person can take over when nothing was proven."""
    ideas, refusals, claimed = [], [], False
    for steps in stages:
        for name, idea in steps.known.items():
            ideas.append({"text": idea["statement"], "status": steps.status.get(name, "OPEN").lower(),
                          "verdict": verdict_name(idea["implies"])})
        for item in steps.items:
            refusals += item.get("reasons") or []
            if item["kind"] == "proposal":
                claimed = item["claims"]
    return {"ideas": ideas, "refusals": list(dict.fromkeys(refusals)), "withdrew": not claimed,
            "experiments": sum(_ran(steps) for steps in stages)}


def _ran(steps: _Steps) -> int:
    return sum(i["kind"] == "experiment" and i["status"] in ("present", "absent", "unclear") for i in steps.items)


def _path(stages: Iterable[_Steps], by: str, verdict: str) -> list[str]:
    """The whole run in a few words, counted from its steps."""
    out = ["Complaint"]
    for steps in stages:
        who = steps.who.capitalize()
        if steps.who != by:
            out.append(f"{who}: no proof")
            continue
        out.append(f"{who}: {_some(_ran(steps), 'experiment')}")
        claims = sum(i["kind"] == "proposal" and i["claims"] for i in steps.items)
        out.append(_some(claims, "claim") if claims else "No claim")
        gate = [i["status"] for i in steps.items if i["kind"] == "gate"]
        counts = [f"{gate.count(s)} {word}" for s, word in (
            ("refused", "refused"), ("error", "not measurable"), ("accepted", "accepted")) if s in gate]
        if counts:
            out.append(f"Gate: {', '.join(counts)}")
    return [*out, verdict_name(verdict)]


# --- the whole run ----------------------------------------------------------------------------

def _end(steps: _Steps | None) -> dict[str, Any] | None:
    return steps.events[-1]["data"] if steps and steps.events and steps.events[-1]["type"] == "end" else None


def build(playbook: Path | None, agent: Path | None) -> dict[str, Any]:
    """Steps and outcome of the playbook run, the agent run, or both."""
    first = _Steps(playbook, "playbook") if playbook else None
    second = _Steps(agent, "agent") if agent else None
    items = list(first.items) if first else []
    first_end, end = _end(first), _end(second)
    route = (second.events[0]["data"].get("route") if second and second.events else None)
    if route:
        decided = route["playbook_decided"]
        items.append({
            "id": "hand-over", "stage": "router", "kind": "handover", "at": None, "lines": [], "raw": [],
            "result": None, "note": None,
            "status": "accepted" if decided else "plain",
            "title": "The playbook's claim passed the gate. The agent is not needed." if decided else
            ("The playbook proved nothing." if first is None or _ran(first) else
             "The playbook has no experiment that fits.") + " The agent takes over."})
    items += second.items if second else []
    last = end or (first_end if second is None else None)
    stages = [s for s in (first, second) if s]
    now = second or first
    out = {"items": items, "outcome": None, "now": _now(now) if now and _end(now) is None else None,
           "usage": _usage(stages), "trace": _trace(agent, end)}
    if last is None:
        return out
    by = "playbook" if second is None or last.get("decided_by") == "playbook" else "agent"
    source = first if by == "playbook" else second
    if last["status"] != "completed" or last["verdict"] is None:
        title, text = NO_RESULT.get(last["status"], ("No result", BROKE_OFF))
        out["outcome"] = {"kind": "no_result", "name": title, "text": text, "detail": str(last["reason"])}
        return out
    name, meaning = VERDICTS[last["verdict"]]
    reply = next((e["data"]["text"] for s in reversed(stages) for e in s.events if e["type"] == "reply"), None)
    out["outcome"] = {
        "kind": "verdict", "verdict": last["verdict"], "name": name, "meaning": meaning, "by": by,
        "limit": _limit(last), "reply": reply, "path": _path(stages if by == "agent" else stages[:1], by, last["verdict"]),
        "evidence": evidence(source) if source and last["verdict"] != "NOT_PROVEN" else None,
        "open": _open_question(stages) if last["verdict"] == "NOT_PROVEN" else None}
    return out


def _over(events: list[dict[str, Any]]) -> bool:
    """Whether the last event leaves nothing to ask the model for."""
    kind, data = (events[-1]["type"], events[-1]["data"]) if events else ("", {})
    return bool({
        "start": lambda: (data.get("route") or {}).get("playbook_decided"),
        "llm": lambda: data.get("error"),
        "refused": lambda: data["tool"] == "llm",
        "proposal": lambda: (data.get("proposal") or {}).get("verdict") == "NOT_PROVEN",
        "gate": lambda: data["accepted"],
        "gate_feedback": lambda: data["feedback"]["accepted"] or not data["feedback"]["proposals_left"],
        "abort": lambda: True, "reply": lambda: True}.get(kind, lambda: False)())


def _now(steps: _Steps) -> str:
    last = steps.items[-1] if steps.items else None
    if last and last["status"] == "running":
        return last["title"]
    if _over(steps.events):
        return "The investigation is over" if steps.who == "agent" else "The playbook has finished"
    if steps.who != "agent":
        return "The playbook is working"
    since = _seconds(steps.events[-1]["ts"], datetime.now(timezone.utc).isoformat()) if steps.events else 0
    return "Waiting for the model's answer" + (f", {since:.0f} s so far" if since >= 20 else "")


def _limit(end: Mapping[str, Any]) -> str | None:
    if end["verdict"] != "NOT_PROVEN":
        return None
    if end["llm"].get("cap_reached"):
        return "The agent used all the model calls it may make in one run."
    return None if end["reason"] == "arm finished" else str(end["reason"])


def _usage(stages: Iterable[_Steps]) -> dict[str, Any]:
    ends = [e for e in map(_end, stages) if e]
    return {"seconds": round(sum(e["seconds"] for e in ends), 1),
            "experiments": sum(e["counts"].get("experiments", 0) for e in ends),
            "gate_copies": sum(e["gate_copies"] or 0 for e in ends),
            # Stage 4 recorded only the number of calls.
            "model_calls": sum(e["llm"].get("model_calls", e["llm"].get("calls", 0)) for e in ends),
            "tokens": sum(e["llm"].get("total") or 0 for e in ends)} if ends else {}


def _trace(folder: Path | None, end: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The trace of the model stage. `confirmed` only if it was read back from the server."""
    trace = (end or {}).get("trace") or {}
    if not folder or not trace.get("trace_id") or trace.get("target") == "none":
        return None
    checks = read_events(folder / "trace_checks.jsonl")
    good = next((c for c in checks if c["confirmed"]), None)
    # Only runs started from the page record what the server said to the spans.
    sent = read_events(folder.parent / "trace_export.jsonl")
    return {"id": trace["trace_id"], "accepted": sum(e["spans"] for e in sent if e["accepted"]) if sent else None,
            "target": trace["target"], "spans": len(trace["spans"]),
            "checked": bool(checks), "confirmed": bool(good),
            "checked_at": (good or (checks[-1] if checks else {})).get("checked_at")}
