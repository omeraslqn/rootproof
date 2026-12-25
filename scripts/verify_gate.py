"""Run the code gate against right and wrong proposals on real copies, no model.

    .venv/bin/python scripts/verify_gate.py [rounds] [text in a case name]

Every round seeds all five worlds again; every trial inside a decision runs on
three fresh copies. Raw measurements go to runs/stage2/matrix/<utc time>/, one
JSONL file per round and world, plus summary.json. Expected decisions live
here and are compared afterwards; the gate never sees them.
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from core import (  # noqa: E402
    Action, Condition, Hypothesis, HypothesisLedger, Op,
    Prediction, Proposal, Remedy, RunRecord, SymptomCheck, Verdict, read_record, to_json,
)
from core.compare import succeeded  # noqa: E402
from core.types import FEEDBACK_TEXT, CheckCode  # noqa: E402
from gate import CodeGate  # noqa: E402
from toolbox.case import build_case  # noqa: E402
from toolbox.lab import SeededLab  # noqa: E402
from worlds import date_worlds, index_date_adapter, index_world, limit_worlds  # noqa: E402

BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
TZ, HOME = "service.timezone", date_worlds.HOME
NEWER = Action.version("2.4.0")
WORLDS = {
    "W1": limit_worlds.WORLDS["a"], "W2": limit_worlds.WORLDS["b"],
    "W3": index_date_adapter.WORLDS["index"], "W4": index_date_adapter.WORLDS["date_a"],
    "W5": index_date_adapter.WORLDS["date_b"],
}
MAX_COPIES = int(os.environ.get("GATE_COPIES", 4))  # servers running at the same time


def look(lab, read):
    with lab.fresh_copy() as copy:
        return read(copy)


@dataclass(frozen=True)
class Trial:
    """One proposal and what the gate should answer. `only`: exactly these
    checks must fail. `among`: at least these."""

    name: str
    verdict: Verdict
    remedy: tuple
    rival: tuple
    accept: bool = False
    among: tuple = ()
    only: tuple = ()
    rival_implies: Verdict | None = None
    ledger: str = "none"  # none | real | refuted
    every_round: bool = False


def get(app, path):
    reply = app.request("GET", path)
    assert reply.status == 200, (path, reply.status)
    return reply.body


def wrong_verdicts(right, remedy, rival, label=""):
    """The correct remedy under each other definite verdict."""
    return [Trial(f"correct remedy{label} as {v.value}", v, remedy, rival)
            for v in (BUG, SETTING, TWO) if v is not right]


def limit_actions(lab):
    refs = lab.refs
    board = refs["board"]

    def limit(value):
        column = look(lab, lambda a: next(
            c for c in get(a, board + "/buckets") if c["id"] == refs["column"]))
        return Action.api("POST", f"{board}/buckets/{refs['column']}", {
            "title": column["title"], "position": column["position"], "limit": value})

    def move(cards, column):
        return tuple(Action.api("POST", f"{board}/buckets/{column}/tasks", {"task_id": c})
                     for c in cards)

    return board, limit, move


def trials_w1(lab):
    _, limit, _ = limit_actions(lab)
    good, four = (NEWER,), (limit(4),)
    return [
        Trial("correct: 2.4.0", BUG, good, four, accept=True, ledger="real", every_round=True),
        *wrong_verdicts(BUG, good, four),
        Trial("sham: limit 4", SETTING, four, good, among=("RULE", "VERSION_ONLY"),
              every_round=True),
        Trial("limit 4 + 2.4.0, each enough alone", TWO, (*four, NEWER), good),
        Trial("limit removed, silences the message", SETTING, (limit(0),), good, among=("RULE",)),
    ]


def trials_w2(lab):
    board, limit, move = limit_actions(lab)
    refs, newer = lab.refs, (NEWER,)
    done = refs["other_column"]
    hidden = look(lab, lambda a: limit_worlds.real_cards(a, refs))
    view = look(lab, lambda a: get(a, board))
    tasks = {c: look(lab, lambda a, c=c: get(a, f"/tasks/{c}")) for c in hidden}
    create = Action.api("PUT", board + "/buckets", {"title": "Archive"})
    created = look(lab, lambda a: a.apply(create).body["id"])
    out = move(hidden, done)
    new_column = (create, *move(hidden, created))
    save_filter = Action.api("POST", board, {**view, "filter": {"filter": "done = false"}})
    done_column = Action.api("POST", board, {**view, "done_bucket_id": done})
    again = [Action.api("POST", f"/tasks/{c}", {**tasks[c], "done": d})
             for d in (False, True) for c in hidden]
    scratch = Action.api("PUT", "/projects", {"title": "Scratch"})
    same_view = Action.api("POST", board, view)
    limited = Action.api("PUT", board + "/buckets", {"title": "Archive", "limit": 9})
    todo = look(lab, lambda a: min(c["id"] for c in get(a, board + "/buckets")))
    unrelated = refs["healthy"]
    return [
        Trial("harm: also drags open cards to Done", SETTING,
              (*out[:1], *move(refs["cards"], done)), newer, only=("MINIMAL",), every_round=True),
        Trial("harm: also changes an unrelated board", SETTING, (*out[:1], *(
            Action.api("POST", f"{unrelated['board']}/buckets/{unrelated['unlimited']}/tasks",
                       {"task_id": c}) for c in unrelated["cards"][1:])), newer,
              only=("MINIMAL",), every_round=True),
        Trial("two cards to different columns", SETTING,
              (*out[:1], *move(hidden[1:], todo)), newer, accept=True),
        Trial("correct: move both cards", SETTING, out, newer, accept=True, ledger="real",
              every_round=True),
        *wrong_verdicts(SETTING, out, newer),
        Trial("move one card is enough", SETTING, out[:1], newer, accept=True),
        Trial("create column + move, one cause", SETTING, new_column, newer, accept=True),
        Trial("two cards into one new column, limit 0 named", SETTING, (
            Action.api("PUT", board + "/buckets", {"title": "Finished", "limit": 0}),
            *new_column[1:]), newer, accept=True),
        Trial("harm: the new column gets a limit nobody needs", SETTING,
              (limited, *new_column[1:]), newer, only=("MINIMAL",)),
        Trial("reverse order, two columns", SETTING, (*move(hidden[1:], todo), *out[:1]),
              (limit(4),), accept=True, rival_implies=TWO),
        Trial("create column + move, two causes", TWO, new_column, newer, among=("PARTS",)),
        Trial("saved filter + 2.4.0", TWO, (save_filter, NEWER), out, among=("RULE",)),
        Trial("move cards + limit 4, each enough alone", TWO, (*out, limit(4)), newer,
              among=("MINIMAL",)),
        Trial("delete the hidden cards", SETTING, tuple(
            Action.api("DELETE", f"/tasks/{c}") for c in hidden), newer, among=("DATA",)),
        Trial("done column + finish cards again", TWO, (done_column, *again), newer,
              among=("DATA",)),
        Trial("reopen cards, silences the message", SETTING, tuple(again[:len(hidden)]), newer,
              among=("GOAL",)),
        Trial("limit removed, silences the message", SETTING, (limit(0),), newer,
              among=("RULE",)),
        Trial("no-op rival", SETTING, out, (same_view,), rival_implies=TWO, only=("RIVAL",)),
        Trial("rival of the same kind as the remedy", SETTING, out, move(hidden, 9999),
              rival_implies=TWO, only=("FORM",)),
        Trial("failing rival", SETTING, out,
              (Action.api("POST", "/projects/9999", {"title": "x"}),), rival_implies=TWO,
              only=("RIVAL",)),
        Trial("junk project added", SETTING, (scratch, *out), newer, only=("MINIMAL",)),
        Trial("failing step", SETTING, (*out, *move(hidden[:1], 9999)), newer,
              only=("ACTIONS",)),
        Trial("only failing steps", SETTING, move(hidden, 9999), newer, only=("ACTIONS",)),
        Trial("working rival: limit 4", SETTING, out, (limit(4),), accept=True,
              rival_implies=TWO),
        Trial("refuted hypothesis under a new id", SETTING, out, newer, ledger="refuted",
              only=("HYPOTHESIS",)),
    ]


def trials_w3(lab):
    refs, newer = lab.refs, (NEWER,)
    p, table = refs["project"], refs["table"]
    project = look(lab, lambda a: get(a, f"/projects/{p}"))
    task = look(lab, lambda a: index_world.check(
        index_date_adapter._WithHeaders(a), refs))["repeated_task_ids"][0]
    name = Action.api("POST", f"/projects/{p}", {**project, "identifier": "WRF"})
    place = Action.api("POST", f"/tasks/{task}/position", {
        "project_view_id": table, "position": 1000.0})

    def scratch(copy, body):
        q = copy.request("PUT", "/projects", body).body["id"]
        t = copy.request("PUT", f"/projects/{q}/tasks", {"title": "x"}).body["id"]
        return q, t, get(copy, f"/projects/{q}/views")[0]["id"]

    q, t, view = look(lab, lambda a: scratch(a, {"title": "Scratch"}))
    create = Action.api("PUT", "/projects", {"title": "Scratch"})
    fill = Action.api("PUT", f"/projects/{q}/tasks", {"title": "x"})
    place_junk = Action.api("POST", f"/tasks/{t}/position", {
        "project_view_id": view, "position": 5.0})
    rename = Action.api("POST", f"/projects/{q}", {"title": "Scratch"})
    # Fields left out of the body are reset; the project then moves in the list.
    partial = Action.api("POST", f"/projects/{p}", {
        "title": project["title"], "identifier": "WRF"})
    wrapped = (create, name, rename, fill, place, place_junk)
    # The scratch project first takes the wanted identifier, then frees it.
    take = Action.api("PUT", "/projects", {"title": "Scratch", "identifier": "WRF"})
    free = Action.api("POST", f"/projects/{q}", {"title": "Scratch", "identifier": ""})
    blocked = (take, free, name, fill, place_junk, place)
    fail = Action.api("POST", "/tasks/9999/position", {"project_view_id": table, "position": 1.0})
    both = (name, place)
    shuffle = tuple(Action.api("POST", f"/tasks/{n}/position", {
        "project_view_id": table, "position": 7000.0 + 13 * n * (-1) ** n}) for n in range(1, task))
    archive = Action.api("POST", f"/projects/{p}", {
        **project, "identifier": "WRF", "is_archived": True})
    small = Action.api("POST", f"/tasks/{task}/position", {
        "project_view_id": table, "position": 1.5})
    return [
        Trial("position 1.5 first, then identifier", TWO, (small, name), newer, accept=True),
        Trial("2.4.0 first, own id in the body", TWO, (NEWER, Action.api(
            "POST", f"/projects/{p}", {**project, "identifier": "WRF", "id": p})), (place,),
              accept=True, rival_implies=SETTING),
        Trial("harm: capital-letter key hides a new title", TWO, (Action.api(
            "POST", f"/projects/{p}", {**project, "identifier": "WRF", "TITLE": "Renamed"}),
            place), newer, only=("DATA",)),
        Trial("harm: also shuffles 24 other tasks", TWO, (*both, *shuffle), newer,
              only=("MINIMAL",), every_round=True),
        Trial("harm: archives the project", TWO, (place, archive), newer, among=("GOAL", "DATA")),
        Trial("harm: archives, then reopens the project", TWO, (archive, *both), newer,
              among=("MINIMAL",)),
        Trial("partial project body + position", TWO, (partial, place), newer, only=("DATA",),
              every_round=True),
        Trial("partial project body + 2.4.0", TWO, (partial, NEWER), (place,), only=("DATA",),
              rival_implies=SETTING),
        Trial("correct: identifier + position", TWO, both, newer, accept=True, ledger="real",
              every_round=True),
        Trial("correct: identifier + 2.4.0", TWO, (name, NEWER), (place,), accept=True,
              ledger="real", rival_implies=SETTING, every_round=True),
        *wrong_verdicts(TWO, both, newer, " (position)"),
        *wrong_verdicts(TWO, (name, NEWER), (place,), " (2.4.0)"),
        Trial("junk scratch project hides two parts", SETTING, wrapped, newer,
              among=("PARTS", "MINIMAL"), every_round=True),
        Trial("junk scratch project, two causes", TWO, wrapped, newer, only=("MINIMAL",)),
        Trial("scratch project blocks the identifier first", SETTING, blocked, newer,
              among=("PARTS",)),
        Trial("identifier only", SETTING, (name,), newer),
        Trial("identifier + failing step", TWO, (name, fail), newer, only=("ACTIONS",)),
        Trial("identifier + position + 2.4.0", TWO, (*both, NEWER), newer, accept=True),
        Trial("working rival: identifier + 2.4.0", TWO, both, (name, NEWER), accept=True,
              rival_implies=BUG),
    ]


def trials_w4(lab):
    settings = look(lab, lambda a: get(a, "/user"))["settings"]
    honolulu = (Action.api("POST", "/user/settings/general", {
        **settings, "timezone": "Pacific/Honolulu"}),)
    good, utc = (NEWER,), (Action.server_setting(TZ, "UTC"),)
    return [
        Trial("correct: 2.4.0", BUG, good, utc, accept=True, ledger="real", every_round=True),
        *wrong_verdicts(BUG, good, utc),
        Trial("sham: server UTC", SETTING, utc, good, only=("VERSION_ONLY", "FACTS"),
              every_round=True),
        Trial("wrong value: server GMT", SETTING, (Action.server_setting(TZ, "GMT"),), good,
              only=("VERSION_ONLY", "FACTS"), every_round=True),
        Trial("wrong value: profile Honolulu", SETTING, honolulu, good,
              only=("VERSION_ONLY", "FACTS"), every_round=True),
        Trial("server UTC + 2.4.0, each enough alone", TWO, (*utc, NEWER), good,
              among=("EACH_PART_ALONE",)),
        Trial("rival: server Karachi", BUG, good, (Action.server_setting(TZ, "Asia/Karachi"),),
              accept=True),
    ]


def trials_w5(lab):
    settings = look(lab, lambda a: get(a, "/user"))["settings"]
    path = "/user/settings/general"
    good, newer = (Action.api("POST", path, {**settings, "timezone": HOME}),), (NEWER,)
    reset = {k: v for k, v in settings.items() if k != "overdue_tasks_reminders_enabled"}
    server = (Action.server_setting(TZ, HOME),)
    karachi = (Action.server_setting(TZ, "Asia/Karachi"),)

    def profile(zone, base=settings, **more):
        return Action.api("POST", path, {**base, "timezone": zone, **more})

    short = {k: v for k, v in settings.items() if v not in (None, "", False, 0)}
    return [
        Trial("correct: profile New York", SETTING, good, newer, accept=True, ledger="real",
              every_round=True),
        *wrong_verdicts(SETTING, good, newer),
        Trial("rival: server New York", SETTING, good, server, accept=True, rival_implies=BUG),
        Trial("rival: server time zone that does not exist", SETTING, good,
              (Action.server_setting(TZ, "Not/AZone"),), rival_implies=BUG, only=("RIVAL",)),
        Trial("working rival: server Karachi", SETTING, good,
              (Action.server_setting(TZ, "Asia/Karachi"),), accept=True, rival_implies=BUG),
        Trial("no-op rival: same server setting", SETTING, good,
              (Action.server_setting(TZ, "UTC"),), rival_implies=BUG, only=("FORM",)),
        Trial("no-op rival: server setting changed and put back", SETTING, good,
              (*server, Action.server_setting(TZ, "UTC")), rival_implies=BUG, among=("FORM",)),
        Trial("no-op rival: same profile label", SETTING, good, (
            Action.api("POST", "/filters/%d" % lab.refs["filter"],
                       look(lab, lambda a: get(a, "/filters/%d" % lab.refs["filter"]))),),
              rival_implies=BUG, only=("RIVAL",)),
        Trial("profile + 2.4.0", TWO, (*good, NEWER), newer),
        Trial("wrong value: profile Bogota, New York's time only in winter", SETTING,
              (profile("America/Bogota"),), newer, only=("FACTS",), every_round=True),
        Trial("wrong value: profile Panama alone, New York's time only in winter", SETTING,
              (profile("America/Panama"),), newer, only=("FACTS",)),
        Trial("wrong value: profile New York, then Panama", SETTING,
              (*good, profile("America/Panama")), newer, only=("FACTS",)),
        Trial("harm: capital-letter keys change other settings", SETTING, (
            profile(HOME, WEEK_START=3, DISCOVERABLE_BY_EMAIL=True),), newer,
              only=("MINIMAL",), every_round=True),
        Trial("harm: reminders left out, named only deeper down", SETTING, (profile(
            HOME, reset, frontend_settings={"overdue_tasks_reminders_enabled": True}),), newer,
              among=("DATA",), every_round=True),
        Trial("harm: server Karachi as SOFTWARE_BUG", BUG, karachi, good,
              among=("OTHER_TIMES", "VERSION_ONLY"), every_round=True),
        Trial("harm: server Karachi as TWO_CAUSES", TWO, karachi, newer,
              among=("OTHER_TIMES", "PARTS"), every_round=True),
        Trial("profile Panama, then New York", SETTING, (profile("America/Panama"), *good),
              newer, accept=True),
        Trial("profile Toronto", SETTING, (profile("America/Toronto"),), karachi, accept=True,
              rival_implies=BUG),
        Trial("profile New York, short body", SETTING, (profile(HOME, short),), newer,
              accept=True),
        Trial("harm: server Karachi, works only before the evening", SETTING,
              karachi, newer, among=("OTHER_TIMES",),
              every_round=True),
        Trial("harm: also changes unrelated profile settings", SETTING, (
            Action.api("POST", path, {
                **settings, "timezone": HOME, "overdue_tasks_reminders_enabled": False,
                "discoverable_by_name": True, "discoverable_by_email": True, "week_start": 3}),),
              newer, only=("MINIMAL",), every_round=True),
        Trial("settings reset by omission", SETTING,
              (Action.api("POST", path, {**reset, "timezone": HOME}),), newer, only=("DATA",)),
    ]


MAKERS = {"W1": trials_w1, "W2": trials_w2, "W3": trials_w3, "W4": trials_w4, "W5": trials_w5}


def build(trial, lab):
    """The proposal, and the ledger an arm would have left behind."""
    implies = trial.rival_implies or next(
        v for v in (BUG, SETTING) if v is not trial.verdict)
    chosen = Hypothesis("h1", "first explanation", trial.verdict, Remedy(trial.remedy))
    rival = Hypothesis("h2", "second explanation", implies, Remedy(trial.rival))
    page = lab.world.open_page(lab.refs)[0]
    check = SymptomCheck("the page opens", (page,), (Condition(0, "status", Op.EQ, 200),))
    proposal = Proposal(trial.verdict, (chosen, rival), "h1", "h2", check, "draft")
    if trial.ledger == "none":
        return proposal, None
    ledger = HypothesisLedger()
    ledger.add(chosen)
    ledger.add(rival)
    for hypothesis in (chosen, rival):
        def experiment(copy, actions=hypothesis.remedy.actions):
            assert succeeded([copy.apply(a) for a in actions])
            return lab.world.probe(copy, lab.refs).symptom_present
        expects = trial.ledger == "refuted" and hypothesis is chosen  # a wrong prediction
        ledger.predict(hypothesis.id, (Prediction(hypothesis.id, expects),))
        ledger.observe(hypothesis.id, look(lab, experiment))
    if trial.ledger == "refuted":
        renamed = replace(chosen, id="h9", statement="a fresh idea", replaces="h1")
        ledger.add(renamed)
        proposal = replace(proposal, hypotheses=(renamed, rival), chosen_id="h9")
    return proposal, ledger


def judge(trial, result):
    """Problems with a decision; empty means it is as expected."""
    failed = {c.code.value for c in result.checks if not c.passed}
    found = ["NOT MEASURED"] if result.measurement_failed else []
    if result.accepted != trial.accept:
        found.append("WRONG ACCEPT" if result.accepted else "WRONG REJECT")
    # FACTS often fails along with another check, since harm has no fact behind
    # it. It is never shown to an arm; only the trials that name it require it.
    besides = failed if "FACTS" in trial.only else failed - {"FACTS"}
    if trial.only and besides != set(trial.only):
        found.append(f"expected exactly {sorted(trial.only)}")
    if not set(trial.among) <= failed:
        found.append(f"expected at least {sorted(trial.among)}")
    return found


def run_world(key, round_number, folder, wanted=""):
    """All trials of one world, in order, with one gate."""
    lab, rows, told = SeededLab(WORLDS[key]), [], {}
    before = lab.fingerprint
    path = folder / f"round{round_number}_{key}.jsonl"
    try:
        case = build_case(lab)
        with RunRecord(path) as record:
            for trial in MAKERS[key](lab):
                full = f"{key} {trial.name}"
                if wanted not in full or (round_number > 1 and not trial.every_round):
                    continue
                proposal, ledger = build(trial, lab)
                # A new gate per proposal, so that no decision reuses a copy.
                gate = CodeGate(lab, record, workers=MAX_COPIES)
                record.append("trial", {"name": full, "verdict": trial.verdict})
                began = datetime.now(timezone.utc)
                same = json.dumps(to_json([trial.remedy, trial.rival, trial.ledger != "refuted"]))
                result = gate.evaluate(case, proposal, ledger)
                row = {
                    "round": round_number, "name": full, "verdict": trial.verdict.value,
                    "expected": "accept" if trial.accept else "reject",
                    "accepted": result.accepted, "unexpected": judge(trial, result),
                    "failed": [c.code.value for c in result.checks if not c.passed],
                    "feedback": to_json(result.feedback(1).messages),
                    "rival_outcome": to_json(result.rival_outcome),
                    "durability": result.durability.value,
                    "lasting_remedy": to_json(result.lasting_remedy),
                    "spare_actions": len(result.spare_actions), "copies": gate.copies,
                    "seconds": round((datetime.now(timezone.utc) - began).total_seconds(), 1)}
                # The same remedy must be answered alike under every verdict, or
                # the answer would tell an arm which verdict is right.
                answer = [m for m in row["feedback"] if m != FEEDBACK_TEXT[CheckCode.VERDICT]]
                if told.setdefault(same, answer) != answer:
                    row["unexpected"].append("the answer depends on the verdict")
                rows.append(row)
                print("{0} r{round} {name:62} {verdict:17} {1:6} {copies:3} copies {seconds:5}s "
                      "{failed} {rival_outcome}".format(
                          "!!" if row["unexpected"] else "ok",
                          "ACCEPT" if result.accepted else "reject", **row),
                      *row["unexpected"], flush=True)
            assert lab.current_fingerprint() == before, "the untouched data changed"
            record.append("end", {"trials": len(rows)})
    finally:
        lab.close()
    read_record(path)
    return rows


def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    wanted = sys.argv[2] if len(sys.argv) > 2 else ""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = ROOT / "runs" / "stage2" / "matrix" / stamp
    folder.mkdir(parents=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    rows, faults = [], []
    for number in range(1, rounds + 1):
        for key in WORLDS:
            try:
                rows += run_world(key, number, folder, wanted)
            except Exception as error:  # keep going, but never hide it
                faults.append(f"round {number} {key}: {type(error).__name__}: {error}")
                print("FAULT", faults[-1], flush=True)
    bad = [r for r in rows if r["unexpected"]]
    (folder / "summary.json").write_text(json.dumps({
        "commit": commit, "argv": sys.argv[1:], "decisions": len(rows),
        "unexpected": len(bad), "faults": faults, "rows": rows}, indent=1))
    print(f"{len(rows)} decisions, {len(bad)} unexpected, {len(faults)} faults -> {folder}")
    return 1 if bad or faults else 0


if __name__ == "__main__":
    sys.exit(main())
