"""Verify the two column-limit worlds on real binaries, without any model.

    .venv/bin/python scripts/verify_limit_worlds.py [repeats]

Each repeat seeds from scratch on 2.3.0; each trial runs on a fresh copy.
Raw requests, responses and observations go to runs/stage1/limit/<utc time>/.
"""

import json
import shutil
import sqlite3
import sys
import tempfile
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from core.compare import content_changes, diff, undeclared_changes  # noqa: E402
from vikunja_env import start  # noqa: E402
from worlds import limit_worlds as w  # noqa: E402

OLD, NEW = "2.3.0", "2.4.0"

def _edit(**fields):
    def action(app, refs):
        path = "/tasks/%d" % refs["cards"][1]
        w.call(app, "POST", path, {**w.call(app, "GET", path), **fields})
        return refs
    return action


def _do(method, path, body=None):
    """`path` and `body` may use {card}, {other}, {label}, {project}, {comment}."""
    def action(app, refs):
        card = refs["cards"][1]
        labels = w.call(app, "GET", "/labels") or []
        comments = w.call(app, "GET", "/tasks/%d/comments" % card) or []
        names = {"card": card, "other": refs["cards"][2],
                 "label": labels[0]["id"] if labels else 0,
                 "comment": comments[0]["id"] if comments else 0,
                 "project": w.call(app, "GET", "/tasks/%d" % card)["project_id"]}
        target, payload = path.format(**names), body(names) if callable(body) else body
        if method == "POST":  # send the full object back
            payload = {**w.call(app, "GET", target), **payload}
        w.call(app, method, target, payload)
        return refs
    return action


def enrich(app, refs):
    """Fill the optional fields of a movable card and of a card already in the
    column, so remedies and migration are also checked against real values."""
    label = w.call(app, "PUT", "/labels", {"title": "Print", "hex_color": "00aa88"})["id"]
    user = w.call(app, "GET", "/user")["id"]
    for card in [refs["cards"][1]] + w.real_cards(app, refs)[:1]:
        task = w.call(app, "GET", "/tasks/%d" % card)
        w.call(app, "POST", "/tasks/%d" % card, {
            **task, "description": "<p>See the notes</p>", "percent_done": 0.25,
            "start_date": "2026-12-17T09:00:00Z", "end_date": "2026-12-19T09:00:00Z",
            "due_date": "2026-12-20T09:00:00Z", "hex_color": "3366ff", "is_favorite": True,
            "repeat_after": 0 if task["done"] else 86400,
            "reminders": [{"reminder": "2026-12-18T09:00:00Z"}]})
        w.call(app, "PUT", "/tasks/%d/labels" % card, {"label_id": label})
        w.call(app, "PUT", "/tasks/%d/assignees" % card, {"user_id": user})
        w.call(app, "PUT", "/tasks/%d/comments" % card, {"comment": "Checked with the team."})
        w.call(app, "PUT", "/tasks/%d/relations" % card, {
            "other_task_id": refs["cards"][2], "relation_kind": "related"})
    return refs


# Each entry damages one field; the text must be part of a reported key.
BREAKS = {
    "percent_done": (".percent_done", _edit(percent_done=0.5)),
    "start_date": (".start_date", _edit(start_date="2026-12-21T09:00:00Z")),
    "end_date": (".end_date", _edit(end_date="2026-12-22T09:00:00Z")),
    "due_date": (".due_date", _edit(due_date="2026-12-23T09:00:00Z")),
    "colour": (".hex_color", _edit(hex_color="ff0000")),
    "repeat": (".repeat_after", _edit(repeat_after=3600)),
    "reminder": (".reminders", _edit(reminders=[{"reminder": "2026-12-24T09:00:00Z"}])),
    "favourite": (".is_favorite", None),
    "title": (".title", _edit(title="Other")),
    "description": (".description", _edit(description="Other")),
    "priority": (".priority", _edit(priority=5)),
    "add_label": (".labels", None),
    "rename_label": ("label[", _do("POST", "/labels/{label}", {"title": "Other"})),
    "add_comment": (".comments", _do("PUT", "/tasks/{card}/comments", {"comment": "New"})),
    "assignee": (".assignees", None),
    "relation": (".related_tasks", _do("PUT", "/tasks/{other}/relations",
                 lambda n: {"other_task_id": n["card"], "relation_kind": "subtask"})),
    "project_colour": ("project[", _do("POST", "/projects/{project}", {"hex_color": "ff0000"})),
}


def _flip_favourite(app, refs):
    now = w.call(app, "GET", "/tasks/%d" % refs["cards"][1])["is_favorite"]
    return _edit(is_favorite=not now)(app, refs)


def _new_label(app, refs):
    label = w.call(app, "PUT", "/labels", {"title": "Urgent"})["id"]
    w.call(app, "PUT", "/tasks/%d/labels" % refs["cards"][1], {"label_id": label})
    return refs


def _flip_assignee(app, refs):
    path = "/tasks/%d" % refs["cards"][1]
    user = w.call(app, "GET", "/user")["id"]
    if w.call(app, "GET", path).get("assignees"):
        w.call(app, "DELETE", "%s/assignees/%d" % (path, user))
    else:
        w.call(app, "PUT", path + "/assignees", {"user_id": user})
    return refs


for _name, _action in (("favourite", _flip_favourite), ("add_label", _new_label),
                       ("assignee", _flip_assignee)):
    BREAKS[_name] = (BREAKS[_name][0], _action)


# A trial is a list of steps: "restart", "upgrade", or an action function.
TRIALS = {
    "a": {
        "none": [],
        "restart": ["restart"],
        "upgrade": ["upgrade"],
        "filled_data:upgrade": [enrich, "upgrade"],
        "limit_3": [w.set_limit(3)],
        "limit_4": [w.set_limit(4)],
        "limit_3+upgrade": [w.set_limit(3), "upgrade"],
        "limit_4+upgrade": [w.set_limit(4), "upgrade"],
        "limit_removed": [w.set_limit(0)],
        "move_cards_out": [w.move_cards_out],
        "delete_other_column": [w.delete_other_column],
        "keep_only_this_column": [w.keep_only_this_column],
        "recreate_column": [w.recreate_column],
    },
    "b": {
        "none": [],
        "restart": ["restart"],
        "upgrade": ["upgrade"],
        "move_cards_out": [w.move_cards_out],
        "filled_data:upgrade": [enrich, "upgrade"],
        "filled_data:move_cards_out": [enrich, w.move_cards_out],
        "limit_3": [w.set_limit(3)],
        "limit_4": [w.set_limit(4)],
        "limit_3+upgrade": [w.set_limit(3), "upgrade"],
        "limit_4+upgrade": [w.set_limit(4), "upgrade"],
        "limit_removed": [w.set_limit(0)],
        "clear_adhoc_filter": [w.clear_adhoc_filter],
        "reopen_hidden_cards": [w.reopen_hidden_cards],
        "set_done_column": [w.set_done_column],
        "delete_hidden_cards": [w.delete_hidden_cards],
        "recreate_column": [w.recreate_column],
        "save_filter_on_view": [w.save_filter_on_view],
        "save_filter_on_view+upgrade": [w.save_filter_on_view, "upgrade"],
    },
}


def run_break(key, name, rich, base, refs):
    """Damage one field on a fresh copy and list what the data check reports."""
    world, (expected, action) = w.WORLDS[key], BREAKS[name]
    result = {"world": key, "break": name, "data": "filled" if rich else "as seeded"}
    app = start(OLD, snapshot=base)
    try:
        world.login(app)
        if rich:
            enrich(app, refs)
        before = world.dump(app)
        result["alarms_without_change"] = sorted(
                content_changes(before, world.dump(app), w.is_content))
        action(app, refs)
        result["reported"] = sorted(
                content_changes(before, world.dump(app), w.is_content))
        result["noticed"] = (not result["alarms_without_change"]
                             and any(expected in k for k in result["reported"]))
    except Exception:
        result["noticed"], result["error"] = False, traceback.format_exc()
    finally:
        records = app.records
        app.destroy()
    return result, records


def read_db(data_dir):
    """All tables of a stopped instance, read from a scratch copy."""
    with tempfile.TemporaryDirectory(prefix="app-") as tmp:
        shutil.copytree(data_dir, Path(tmp) / "d")
        con = sqlite3.connect(str(Path(tmp) / "d" / "app.db"))
        names = [r[0] for r in con.execute(
            "select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
        tables = {}
        for name in names:
            cur = con.execute('select * from "%s"' % name)
            tables[name] = ([c[0] for c in cur.description], cur.fetchall())
        con.close()
    return tables


def db_diff(before, after):
    out = {"tables_added": sorted(set(after) - set(before)),
           "tables_removed": sorted(set(before) - set(after)), "tables": {}}
    for name in sorted(set(before) & set(after)):
        (cols0, rows0), (cols1, rows1) = before[name], after[name]
        common = [c for c in cols0 if c in cols1]
        pick0 = [tuple(r[cols0.index(c)] for c in common) for r in rows0]
        pick1 = [tuple(r[cols1.index(c)] for c in common) for r in rows1]
        gone = [r for r in pick0 if r not in pick1]
        new = [r for r in pick1 if r not in pick0]
        change = {"columns_added": sorted(set(cols1) - set(cols0)),
                  "columns_removed": sorted(set(cols0) - set(cols1)),
                  "rows_before": len(rows0), "rows_after": len(rows1),
                  "columns_with_changes": [], "rows_gone": len(gone), "rows_new": len(new)}
        if gone or new:
            secret = name in ("sessions", "users", "api_tokens")
            change["columns_with_changes"] = [
                c for i, c in enumerate(common)
                if sorted(map(repr, (r[i] for r in pick0))) != sorted(map(repr, (r[i] for r in pick1)))]
            if not secret:
                change["gone"], change["new"] = [
                    [dict(zip(common, map(str, r))) for r in rows[:20]] for rows in (gone, new)]
        if gone or new or change["columns_added"] or change["columns_removed"]:
            out["tables"][name] = change
    return out


def bucket_rows(tables, column):
    cols, rows = tables["task_buckets"]
    return sum(1 for r in rows if r[cols.index("bucket_id")] == column)


def run_trial(key, name, steps, base, refs):
    world = w.WORLDS[key]
    records, result = [], {"world": key, "trial": name}
    app = start(OLD, snapshot=base)
    try:
        world.login(app)
        result["before"] = w.check_symptom(app, refs)
        # Fill optional fields first, so the action is judged against real values.
        if steps and steps[0] is enrich:
            enrich(app, refs)
            steps = steps[1:]
        data_before = w.dump(app)
        for step in steps:
            if step in ("restart", "upgrade"):
                app.stop()
                db_before = read_db(app.data)
                if step == "restart":
                    app.start()
                else:
                    snap = app.snapshot()
                    records += app.records
                    app.destroy()
                    app = start(NEW, snapshot=snap)
                    snap.delete()
                # Stop again so the database is read before any API call.
                app.stop()
                result["db_change_" + step] = db_diff(db_before, read_db(app.data))
                app.start()
                world.login(app)
            else:
                refs = step(app, refs)
        result["final_version"] = app.version
        data_after = w.dump(app)
        result["data_changes"] = diff(data_before, data_after)
        if not any(s in ("restart", "upgrade") for s in steps):
            # No action is named here, so only card placement may differ.
            result["changes_beyond_placement"] = sorted(
                undeclared_changes(data_before, data_after, ()))
        result["damaged_content"] = sorted(
            content_changes(data_before, data_after, w.is_content))
        measured = world.probe(app, refs)
        result["probe"] = {k: getattr(measured, k) for k in (
            "symptom_present", "goal_achieved", "rule_intact", "healthy_ok")}
        result["after"], result["limit_rule"], result["healthy"] = (
            measured.details[k] for k in ("symptom", "limit_rule", "healthy"))
        # Ground truth, including cards that a filter hides from the API.
        app.stop()
        result["column_rows_in_db_at_end"] = bucket_rows(
            read_db(app.data), measured.details["column"])
        # The API count used by the rule check must match the database.
        if result["column_rows_in_db_at_end"] != result["limit_rule"]["real_cards_at_end"]:
            raise RuntimeError("API and database disagree on the cards in the column")
    except Exception:
        result["error"] = traceback.format_exc()
    finally:
        records += app.records
        app.destroy()
    return result, records


def line(r):
    if "error" in r:
        return "%s %-28s ERROR %s" % (r["world"], r["trial"], r["error"].splitlines()[-1])
    a, rule, p = r["after"], r["limit_rule"], r["probe"]
    flags = [k for k in ("limit_changed", "view_filter_changed", "saved_filter_changed") if rule[k]]
    return ("%s %-28s complaint %s->%s status=%s shown=%s goal=%s refused_at_real=%s holds=%s %s "
            "rule_intact=%s healthy=%s changes=%d damaged=%d db_rows=%d" % (
                r["world"], r["trial"], r["before"]["complaint"], p["symptom_present"],
                a["status"], a["shown_before"], p["goal_achieved"], rule["refused_at"],
                rule["holds"], flags, p["rule_intact"], p["healthy_ok"],
                len(r["data_changes"]), len(r["damaged_content"]),
                r["column_rows_in_db_at_end"]))


def main():
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    out = ROOT / "runs/stage1/limit" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    summary, breaks, failed = [], [], False
    with (out / "output.txt").open("w") as log:
        def say(text):
            print(text, flush=True)
            log.write(text + "\n")

        for world, trials in TRIALS.items():
            for repeat in range(1, repeats + 1):
                with start(OLD, config=w.CONFIG, clock_start=w.CLOCK - 3600) as app:
                    refs = w.WORLDS[world].seed(app)
                    app.stop()
                    base = app.snapshot()
                    base.clock_start = w.CLOCK
                    seed_records = app.records
                held = bucket_rows(read_db(base.path), refs["column"])
                (out / ("%s_seed_r%d.json" % (world, repeat))).write_text(json.dumps(
                    {"refs": refs, "column_rows_in_db": held, "records": seed_records}, indent=1))
                say("%s seed r%d: column rows in database = %d" % (world, repeat, held))
                for name, steps in trials.items():
                    result, records = run_trial(world, name, steps, base, refs)
                    result["repeat"] = repeat
                    failed |= "error" in result
                    summary.append(result)
                    (out / ("%s_%s_r%d.json" % (world, name, repeat))).write_text(
                        json.dumps({**result, "records": records}, indent=1))
                    say("r%d %s" % (repeat, line(result)))
                for name in BREAKS if repeat == 1 else ():
                    # The seeded data has no label to rename.
                    for rich in (True,) if name == "rename_label" else (False, True):
                        result, records = run_break(world, name, rich, base, refs)
                        breaks.append(result)
                        failed |= not result["noticed"]
                        (out / ("%s_break_%s_%s.json" % (
                            world, name, "filled" if rich else "seeded"))).write_text(
                                json.dumps({**result, "records": records}, indent=1))
                        say("break %s %-15s %-9s noticed=%s %s" % (
                            world, name, result["data"], result["noticed"],
                            result.get("reported") or result.get("error", "")[-300:]))
                base.delete()
        # Do repeats agree?
        for world, trials in TRIALS.items():
            for name in trials:
                seen = {line(r) for r in summary if (r["world"], r["trial"]) == (world, name)}
                if len(seen) != 1:
                    failed = True
                    say("REPEATS DIFFER %s %s" % (world, name))
        (out / "summary.json").write_text(json.dumps(summary, indent=1))
        (out / "breaks.json").write_text(json.dumps(breaks, indent=1))
        say("field breaks noticed: %d/%d" % (sum(b["noticed"] for b in breaks), len(breaks)))
        say("done: %d trials, errors or differences: %s" % (len(summary), failed))
    print(out)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
