"""Turn the records of one run into what the page shows.

Everything returned here is read from `events.jsonl`, `gate.jsonl` and
`trace_checks.jsonl` of the run. Nothing is estimated, and what is not in a record is
left out. The model's own draft reply is never returned: it is not checked and may
describe things that nobody did.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from core.compare import is_derived
from runner.batch import read_events

MAX_RAW = 4_000  # characters of one raw answer

TOOLS = {
    "check_symptom": "Reproduce the problem",
    "try_actions": "Try a change",
    "try_version_or_restart": "Try a version or a restart",
    "read_state": "Read data",
    "propose_verdict": "Propose a verdict",
}
VERDICTS = {
    "SOFTWARE_BUG": ("Software bug", "A fault in the installed version. The customer set nothing up wrongly."),
    "MISCONFIGURATION": ("Misconfiguration", "A setting or the way something is set up. A newer version alone does not help."),
    "TWO_CAUSES": ("Two causes", "Two separate causes. Both have to be corrected; neither correction is enough alone."),
    "NOT_PROVEN": ("Not proven", "No claim passed the gate, so no cause is named and no change is recommended."),
}
# Worded as requirements, so that "passed" and "refused" both read correctly.
CHECKS = {
    "MEASUREMENT": "The gate could measure its copies",
    "FORM": "The claim is complete and can be tested",
    "HYPOTHESIS": "The claim is backed by predictions recorded before the experiments",
    "SYMPTOM_BEFORE": "The problem shows on every untouched copy",
    "RIVAL": "The rival fix is a real alternative that was tried",
    "ACTIONS": "Every step of the fix succeeds",
    "GOAL": "The customer can do what they wanted",
    "SYMPTOM_AFTER": "The problem is gone on every fixed copy",
    "OTHER_TIMES": "The fix also works at other times of the day",
    "HEALTHY": "Unrelated examples that worked before still work",
    "DATA": "Customer content is untouched and no unnamed setting changed",
    "MINIMAL": "The fix contains nothing that is not needed",
    "RULE": "The application still enforces its rules",
    "RESTART_ONLY": "A restart alone does not help",
    "VERSION_ONLY": "The newer version alone behaves as this verdict requires",
    "PARTS": "The number of separate corrections fits the verdict",
    "EACH_PART_ALONE": "Neither correction is enough alone",
    "RIVAL_SUFFICIENT": "The rival fix is not enough",
    "FACTS": "The changed setting was wrong for this customer and is right now",
    "VERDICT": "The controls support this verdict",
}
TRIALS = {
    "baseline": "Untouched", "restart": "Restart only", "version": "Newer version only",
    "remedy": "With the fix", "rival": "With the rival fix", "without_some": "Fix with a step left out",
    "without_change": "Fix with one change left out", "swapped": "Fix with a step swapped",
    "bare_creation": "Fix with fewer fields", "runs_alone": "One step alone", "part": "One correction alone",
    "needed": "Needed steps only", "recurs": "Normal use continued after the fix",
    "lasting": "Lasting fix", "arm_check_before": "Investigator's own check, before",
    "arm_check_after": "Investigator's own check, after",
}
RIVALS = {
    "NO_EFFECT": "It was tried and the problem stayed.",
    "WORKAROUND": "It was tried. The problem was hidden, but this was not a clean cure or not needed for one.",
    "ALTERNATIVE": "It was tried and also cured the problem cleanly.",
    "UNSTABLE": "It was tried and the copies did not agree.",
}
LASTING = {
    "HOLDS": "The problem stayed away when normal use continued on a copy.",
    "RETURNS": "The problem came back when normal use continued on a copy: a temporary fix.",
    "NOT_TESTED": "Whether the fix lasts was not measured.",
}
# (method, path with ids as {}) -> words. Anything else is shown as the plain request.
_REQUESTS = (
    ("POST", r"/filters/(-?\d+)", "Edit saved filter {}"),
    ("POST", r"/projects/(-?\d+)", "Edit project {}"),
    ("POST", r"/projects/(-?\d+)/views/(-?\d+)", "Edit view {1} of project {0}"),
    ("POST", r"/projects/(-?\d+)/views/(-?\d+)/buckets/(-?\d+)", "Edit column {2} of project {0}"),
    ("POST", r"/tasks/(-?\d+)", "Edit task {}"),
    ("POST", r"/tasks/(-?\d+)/position", "Move task {} to another place"),
    ("POST", r"/user/settings/general", "Edit the user's profile settings"),
)
_SEEN = re.compile(r"symptom=(True|False) goal=(True|False) rule=(True|False) healthy=(True|False)")


# --- words ------------------------------------------------------------------------

def action_text(action: Mapping[str, Any]) -> str:
    kind, call = action["kind"], action.get("call")
    if kind == "VERSION":
        return f"Start the same data with version {action['value']}"
    if kind == "RESTART":
        return "Restart, change nothing"
    if kind == "SERVER_SETTING":
        return f"Set the server setting {action['name']} to {action['value']}"
    path = call["path"].split("?")[0].rstrip("/")
    body = call.get("body") if isinstance(call.get("body"), Mapping) else {}
    if call["method"] == "POST" and "task_id" in body and (
            found := re.fullmatch(r"/projects/-?\d+/views/-?\d+/buckets/(-?\d+)/tasks", path)):
        return f"Move task {body['task_id']} to column {found[1]}"
    for method, pattern, words in _REQUESTS:
        if call["method"] == method and (found := re.fullmatch(pattern, path)):
            return words.format(*found.groups())
    return f"Send {call['method']} {path}"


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
    return (f"problem present on {problem} of {total} copies, goal reached on {goal} of {total}, "
            f"healthy examples fine on {healthy} of {total}")


def _raw(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
    return text if len(text) <= MAX_RAW else \
        f"{text[:MAX_RAW]}\n[cut here: {len(text)} characters in the record]"


def verdict_name(verdict: str | None) -> str:
    return VERDICTS[verdict][0] if verdict in VERDICTS else "a verdict that could not be read"


# --- the steps of one run folder ------------------------------------------------------

def _seconds(first: str, later: str) -> float:
    return round((datetime.fromisoformat(later) - datetime.fromisoformat(first)).total_seconds(), 1)


class _Steps:
    """Builds the list of steps of one folder, in the order of its events."""

    def __init__(self, folder: Path, stage: str) -> None:
        self.stage = stage
        self.events = read_events(folder / "events.jsonl")
        self.gates = _gate_rounds(folder)
        self.items: list[dict[str, Any]] = []
        self.known: dict[str, dict[str, Any]] = {}  # hypotheses by id
        self.status: dict[str, str] = {}
        self._rounds = iter(self.gates)
        self._open: dict[str, Any] | None = None  # experiment without a result yet
        self._ideas: list[dict[str, Any]] = []  # that came with it
        self._judged: dict[str, Any] | None = None
        for event in self.events:
            if handler := getattr(self, f"_on_{event['type']}", None):
                handler(event, event["data"])
        if self._judged and self._judged["status"] == "running":
            self._measuring(self._judged)

    def _add(self, event: Mapping[str, Any], kind: str, title: str, status: str = "plain",
             **more: Any) -> dict[str, Any]:
        item = {"id": f"{self.stage}-{event['seq']}", "stage": self.stage, "kind": kind,
                "title": title, "status": status,
                "at": _seconds(self.events[0]["ts"], event["ts"]), "lines": [], "raw": [], **more}
        self.items.append(item)
        return item

    def _on_read(self, event: Any, data: Any) -> None:
        last = self.items[-1] if self.items else None
        if not last or last["kind"] != "read":
            last = self._add(event, "read", "", paths=[])
        response = data.get("response") or {}
        path = data["path"] if isinstance(data["path"], str) else json.dumps(data["path"])
        state = f"HTTP {response['status']}" if response.get("status") else "not read"
        last["paths"].append(f"{path} ({state})")
        count = len(last["paths"])
        last["title"] = f"Read the untouched copy: {count} {'request' if count == 1 else 'requests'}"
        last["raw"] = [{"label": "Requests", "text": "\n".join(last["paths"])}]

    def _on_llm(self, event: Any, data: Any) -> None:
        calls = ", ".join(TOOLS.get(c, str(c)) for c in data.get("tool_calls") or ())
        item = self._add(event, "model", f"Model call {data['turn']}: " + (
            f"chose \"{calls}\"" if calls else "chose no tool"))
        tokens = (data.get("tokens") or {}).get("total")
        item["meta"] = f"{data['seconds']} s" + (f", {tokens:,} tokens" if tokens else "")
        for failed in data.get("failed_attempts") or ():
            item["lines"].append({"label": "Service error", "tone": "warn",
                                  "text": f"{failed.get('trouble')}, tried again after {failed.get('pause_s')} s"})
        if data.get("error"):
            item["status"] = "error"
            item["lines"].append({"label": "Error", "text": str(data["error"]), "tone": "warn"})

    def _on_prediction(self, event: Any, data: Any) -> None:
        item = self._add(event, "experiment", TOOLS.get(data["tool"], data["tool"]), "running",
                         number=data["experiment_id"])
        lines = item["lines"]
        actions = data["actions"] if isinstance(data["actions"], list) else []
        if "malformed" not in data:
            for text in [action_text(a) for a in actions] or ["Nothing, the copy is untouched"]:
                lines.append({"label": "Changed", "text": text})
            for guess in data["predictions"] or ():
                expects = "problem stays" if guess["expects_symptom"] else "problem gone"
                lines.append({"label": "Predicted", "text": f"{guess['hypothesis_id']}: {expects}"})
        if data["tool"] == "check_symptom" and data.get("check"):
            check = data["check"]
            lines.append({"label": "Looks for", "text": check["description"], "words": self._author})
            item["raw"].append({"label": "How the problem is recognised", "text": "\n".join(
                [f"{s['method']} {s['path']}" for s in check["steps"]]
                + [f"present when step {c['step'] + 1}: {_condition(c)}" for c in check["present_when"]])})
        if actions:
            item["raw"].append({"label": "Exact change", "text": _raw(actions)})
        self._open, self._ideas = item, data["hypotheses"] if isinstance(data["hypotheses"], list) else []

    @property
    def _author(self) -> str:
        return "agent" if self.stage == "agent" else "playbook"

    def _on_experiment(self, event: Any, data: Any) -> None:
        item, result = self._open, data["result"]
        if item is None:
            return
        self._open = None
        present, touched = result["symptom_present"], bool(result["actions"])
        item["meta"] = f"{data['seconds']} s"
        turned_back = "Nothing was run or registered" in (result["error"] or "")
        if turned_back:
            item["status"], text = "turned_back", "Nothing was run. The request was turned back."
            for line in item["lines"]:
                if line["label"] == "Changed":
                    line["label"] = "Asked for"
        elif present is None:
            item["status"], text = "unclear", "No answer from this experiment."
        elif present:
            item["status"] = "present"
            text = "The problem is still there." if touched else "The problem is there."
        else:
            item["status"] = "absent"
            text = "The problem is gone." if touched else "The problem was not seen."
        item["lines"].append({"label": "Measured", "text": text, "tone": item["status"]})
        if not turned_back:  # only now are its ideas on record
            self.known |= {h["id"]: h for h in self._ideas}
        if result["error"]:
            item["lines"].append({"label": "Reason", "text": result["error"]})
        for name, status in (result["hypothesis_status"] or {}).items():
            if self.status.get(name) != status and name in self.known:
                self.status[name] = status
                item["lines"].append({
                    "label": f"Idea {name}", "text": self.known[name]["statement"],
                    "badge": status.lower(), "words": self._author})
        if result.get("check_responses"):
            item["raw"].append({"label": "Answer of the application", "text": _raw(result["check_responses"])})

    def _on_measurement_failed(self, event: Any, data: Any) -> None:
        item = self._add(event, "notice", "A measurement failed" + (
            " and was repeated on another copy" if data["repeated"] else ""), "error")
        item["lines"].append({"label": "Reason", "text": str(data["trouble"])})

    def _on_fault(self, event: Any, data: Any) -> None:
        self._add(event, "notice", "A copy did not start", "error")["lines"].append(
            {"label": "Reason", "text": str(data["detail"])})

    def _on_refused(self, event: Any, data: Any) -> None:
        self._add(event, "notice", f"{TOOLS.get(data['tool'], 'Model call')}: not allowed any more", "error")[
            "lines"].append({"label": "Reason", "text": str(data["reason"])})

    def _on_abort(self, event: Any, data: Any) -> None:
        self._add(event, "notice", "The run was stopped", "error")["lines"].append(
            {"label": "Reason", "text": str(data["detail"])})

    def _on_proposal(self, event: Any, data: Any) -> None:
        proposal = data.get("proposal")
        proposal = proposal if isinstance(proposal, Mapping) else {}
        verdict = proposal.get("verdict") or data.get("claimed_verdict")
        item = self._add(event, "proposal", f"Proposal {data['number']}: {verdict_name(verdict)}")
        if data.get("problem"):
            item["lines"].append({"label": "Problem", "text": str(data["problem"])})
        ideas = {h["id"]: h for h in proposal.get("hypotheses") or ()}
        for label, key in (("Claim", "chosen_id"), ("Rival", "rival_id")):
            if idea := ideas.get(proposal.get(key)):
                item["lines"].append({"label": label, "text": idea["statement"], "words": self._author})
                item["lines"].append({"label": "Fix" if label == "Claim" else "Rival fix", "text": "; ".join(
                    action_text(a) for a in idea["remedy"]["actions"])})
        if verdict in VERDICTS and verdict != "NOT_PROVEN" and proposal:
            self._judged = self._add(event, "gate", "The gate repeats this on its own fresh copies", "running",
                                     checks=[], copies=[])
            self._judged["id"] += "-gate"

    def _measuring(self, item: dict[str, Any]) -> None:
        if (found := next(self._rounds, None)) is not None:
            item["copies"] = _copy_counts(found["copies"])
            item["measured"] = len(found["copies"])

    def _on_gate(self, event: Any, data: Any) -> None:
        item, result = self._judged, data["result"]
        if item is None:
            return
        self._measuring(item)
        item["status"] = "accepted" if data["accepted"] else "refused"
        item["title"] = "The gate accepted the proposal" if data["accepted"] else "The gate refused the proposal"
        if any(c["code"] == "MEASUREMENT" and not c["passed"] for c in result["checks"]):
            item["status"], item["title"] = "error", "The gate could not measure this, so it decided nothing"
        item["meta"] = f"{data['seconds']} s"
        item["checks"] = [{"code": c["code"], "text": CHECKS.get(c["code"], c["code"]), "passed": c["passed"],
                           "detail": "" if c["passed"] else detail_text(c["detail"])} for c in result["checks"]]

    def _on_gate_feedback(self, event: Any, data: Any) -> None:
        feedback, item = data["feedback"], self._judged
        self._judged = None
        if feedback["accepted"]:
            return
        if item is None or item["status"] == "running":  # refused for its form, before any copy
            if item is None:
                item = self._add(event, "gate", "", "refused", checks=[], copies=[])
            item["title"], item["status"] = "The proposal was refused before any measurement", "refused"
        for message in feedback["messages"]:
            item["lines"].append({"label": "Told the agent" if self.stage == "agent" else "Reason",
                                  "text": message})
        left = feedback["proposals_left"]
        item["lines"].append({"label": "Left", "text": f"{left} more {'proposal' if left == 1 else 'proposals'}"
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


def _copy_counts(copies: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for copy in copies:
        counts[copy["trial"]] = counts.get(copy["trial"], 0) + 1
    return [{"text": TRIALS.get(name, name), "count": count} for name, count in counts.items()]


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
    names: dict[str, str] = {}
    for copy in (c for r in steps.gates for c in r["copies"]):
        if copy.get("probe") and not copy.get("clock"):
            key = _key(copy["actions"])
            measured.setdefault(key, []).append(copy["probe"])
            names.setdefault(copy["trial"], key)
    columns = []
    for name, key in (("Untouched", _key(())), ("Restart only", names.get("restart")),
                      ("Newer version only", names.get("version")),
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
    before, after = measured.get(_key(())), measured.get(_key(chosen["remedy"]["actions"]))
    return {
        "columns": [{k: v for k, v in c.items() if k != "key"} for c in columns],
        "before": _raw(before[0].get("details")) if before else None,
        "after": _raw(after[0].get("details")) if after else None,
        "changes": [c for field, change in (result["remedy_changes"] or {}).items()
                    if not is_derived(field) for c in _changed(field, *change)],
        "listings": [c for field, change in (result["remedy_changes"] or {}).items()
                     if is_derived(field) for c in _changed(field, *change)],
        "checks": sum(c["passed"] for c in result["checks"]),
        "copies": sum(len(r["copies"]) for r in steps.gates),
        "fix": [action_text(a) + (" (also tried, not needed)" if a in result["spare_actions"] else "")
                for a in chosen["remedy"]["actions"]],
        "explanation": chosen["statement"], "rival": rival["statement"],
        "rival_fix": [action_text(a) for a in rival["remedy"]["actions"]],
        "rival_outcome": RIVALS.get(result["rival_outcome"], "Its outcome is not recorded."),
        "lasting": LASTING.get(result["durability"], ""),
    }


def _changed(field: str, old: Any, new: Any) -> list[dict[str, str]]:
    """One row, or one for each differing entry of a group of settings."""
    if isinstance(old, Mapping) and isinstance(new, Mapping):
        return [row for k in dict.fromkeys((*old, *new)) if old.get(k) != new.get(k)
                for row in _changed(f"{field}.{k}", old.get(k), new.get(k))]
    return [{"field": field, "old": _short(old), "new": _short(new)}]


def _short(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text or "(empty)"
    return text if len(text) <= 300 else f"{text[:300]}..."


def _open_question(stages: Iterable[_Steps]) -> dict[str, Any]:
    """What a person can take over when nothing was proven."""
    ideas, refusals, ran, last = [], [], 0, None
    for steps in stages:
        for name, idea in steps.known.items():
            ideas.append({"text": idea["statement"], "status": steps.status.get(name, "OPEN").lower(),
                          "verdict": verdict_name(idea["implies"])})
        for item in steps.items:
            ran += item["kind"] == "experiment" and item["status"] in ("present", "absent", "unclear")
            if item["kind"] == "gate" and item["status"] == "refused":
                refusals += [c["text"] for c in item["checks"] if not c["passed"]]
            if item["kind"] == "proposal":
                last = item["title"]
    return {"ideas": ideas, "refusals": list(dict.fromkeys(refusals)), "experiments": ran,
            "withdrew": bool(last) and last.endswith(VERDICTS["NOT_PROVEN"][0])}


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
            "status": "accepted" if decided else "plain",
            "title": "The playbook's verdict passed the gate. The agent is not needed." if decided else
            "The playbook reached no definite verdict. The case goes to the agent."})
    items += second.items if second else []
    last = end or (first_end if second is None else None)
    stages = [s for s in (first, second) if s]
    out = {"items": items, "outcome": None, "usage": _usage(stages), "trace": _trace(agent, end)}
    if last is None:
        return out
    by = "playbook" if second is None or last.get("decided_by") == "playbook" else "agent"
    source = first if by == "playbook" else second
    if last["status"] != "completed" or last["verdict"] is None:
        out["outcome"] = {"kind": "no_result", "reason": str(last["reason"]), "status": last["status"]}
        return out
    name, meaning = VERDICTS[last["verdict"]]
    reply = next((e["data"]["text"] for s in reversed(stages) for e in s.events if e["type"] == "reply"), None)
    out["outcome"] = {
        "kind": "verdict", "verdict": last["verdict"], "name": name, "meaning": meaning, "by": by,
        "limit": _limit(last), "reply": reply,
        "evidence": evidence(source) if source and last["verdict"] != "NOT_PROVEN" else None,
        "open": _open_question(stages) if last["verdict"] == "NOT_PROVEN" else None}
    return out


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
    return {"id": trace["trace_id"], "target": trace["target"], "spans": len(trace["spans"]),
            "checked": bool(checks), "confirmed": bool(good),
            "checked_at": (good or (checks[-1] if checks else {})).get("checked_at")}
