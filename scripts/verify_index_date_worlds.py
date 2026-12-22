"""Measure every remedy cell of the index and date worlds, without a model.

"index" uses the real clock, "index-fixed" the shifted one. In the fixed-clock runs the data is seeded
one hour earlier, because the shifted clock starts over at every restart.

usage: verify_index_date_worlds.py [index] [index-fixed] [date-fixed] [date-real] [--repeats N]
Each repeat seeds anew on 2.3.0; each cell runs on a fresh copy of that seed.
Raw traffic goes to runs/stage1/index_date/<run>/<world>/rep<N>/<cell>.jsonl.
"""

import argparse
import json
import sqlite3
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vikunja_env import start  # noqa: E402
from worlds import date_worlds as dates  # noqa: E402
from worlds import index_world as index  # noqa: E402

OLD, NEW = "2.3.0", "2.4.0"
FIXED_NOW = int(datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc).timestamp())


def restart(app, facts):
    app.restart()


def upgrade(app, facts):
    app.stop()
    app.version = NEW
    app.start()


def profile(name):
    return lambda app, facts: dates.set_profile_timezone(app, name)


def server(name):
    return lambda app, facts: dates.set_server_timezone(app, name)


def repair_command(app, facts):
    """The product's own `repair task-positions`, run while the server is down."""
    import subprocess
    from vikunja_env.env import binary
    app.stop()
    done = subprocess.run([str(binary(app.version)), "repair", "task-positions"],
                          cwd=str(app.root), env=app._environment(),
                          capture_output=True, text=True, timeout=60)
    app.records.append({"event": "repair task-positions", "exit": done.returncode,
                        "output": (done.stdout + done.stderr)[-3000:]})
    app.start()


INDEX_CELLS = {
    "baseline": [],
    "restart": [restart],
    "identifier": [index.set_identifier],
    "positions_move": [index.move_task],
    "positions_recalc": [index.recalculate_positions],
    "positions_repair_command": [repair_command],
    "v240": [upgrade],
    "identifier+restart": [index.set_identifier, restart],
    "identifier+positions_move": [index.set_identifier, index.move_task],
    "identifier+positions_recalc": [index.set_identifier, index.recalculate_positions],
    "identifier+positions_repair_command": [index.set_identifier, repair_command],
    "identifier+v240": [index.set_identifier, upgrade],
    "v240+identifier": [upgrade, index.set_identifier],
    "positions_recalc+v240": [index.recalculate_positions, upgrade],
    "positions_move+v240": [index.move_task, upgrade],
}
NY, UTC = dates.HOME, "UTC"
DATE_CELLS = {
    "a": {
        "baseline": [], "restart": [restart], "v240": [upgrade],
        "profile_resave_ny": [profile(NY)], "profile_utc": [profile(UTC)],
        "server_utc": [server(UTC)], "server_utc+profile_utc": [server(UTC), profile(UTC)],
        "server_utc+v240": [server(UTC), upgrade], "profile_utc+v240": [profile(UTC), upgrade],
    },
    "b": {
        "baseline": [], "restart": [restart], "v240": [upgrade],
        "profile_ny": [profile(NY)], "server_ny": [server(NY)],
        "server_ny+profile_ny": [server(NY), profile(NY)],
        "profile_ny+v240": [profile(NY), upgrade], "server_ny+v240": [server(NY), upgrade],
        "server_ny+profile_ny+v240": [server(NY), profile(NY), upgrade],
    },
}


def dump(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))


def read_db(app):
    """All tables of a stopped instance: columns and rows."""
    db = sqlite3.connect("file:%s?mode=ro" % (app.data / "app.db"), uri=True)
    try:
        names = [r[0] for r in db.execute(
            "select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
        out = {}
        for name in sorted(names):
            cursor = db.execute('select * from "%s"' % name)
            out[name] = ([c[0] for c in cursor.description], cursor.fetchall())
        return out
    finally:
        db.close()


def db_diff(before, after):
    """Per table: new columns, and rows gone/new on the shared columns.
    Values of secret-bearing tables are counted, never written."""
    out = {"new_tables": sorted(set(after) - set(before)),
           "dropped_tables": sorted(set(before) - set(after)), "tables": {}}
    for name in sorted(set(before) & set(after)):
        (old_cols, old_rows), (new_cols, new_rows) = before[name], after[name]
        shared = [c for c in old_cols if c in new_cols]

        def project(cols, rows):
            return [tuple(r[cols.index(c)] for c in shared) for r in rows]
        gone, fresh = project(old_cols, old_rows), project(new_cols, new_rows)
        for row in list(gone):
            if row in fresh:
                gone.remove(row)
                fresh.remove(row)
        entry = {"new_columns": [c for c in new_cols if c not in old_cols],
                 "rows": [len(old_rows), len(new_rows)],
                 "rows_removed": len(gone), "rows_added": len(fresh)}
        if entry["new_columns"] or gone or fresh:
            if name in ("task_positions", "projects", "tasks", "saved_filters", "migration"):
                entry["removed"], entry["added"] = gone[:40], fresh[:40]
            out["tables"][name] = entry
    return out


def positions(app, facts):
    """Position rows per view of the project, and tasks with more than one."""
    db = sqlite3.connect("file:%s?mode=ro" % (app.data / "app.db"), uri=True)
    try:
        return [dict(zip(("view", "kind", "rows", "tasks"), row)) for row in db.execute(
            "select v.id, v.view_kind, count(*), count(distinct p.task_id) from task_positions p"
            " join project_views v on v.id = p.project_view_id where v.project_id = ?"
            " group by v.id order by v.id", (facts["project"],))]
    finally:
        db.close()


def changed(before, after):
    """Paths whose value differs."""
    if isinstance(before, dict) and isinstance(after, dict):
        return [("%s.%s" % (k, rest)).rstrip(".") for k in sorted(set(before) | set(after))
                for rest in changed(before.get(k), after.get(k))]
    return [] if before == after else [""]


def run_cell(world, snap, facts, actions, path, clock=None, extra=None):
    result = {}
    with start(OLD, snapshot=snap, clock_start=clock) as app:
        def phase(name):
            reply = app.request("GET", "/user")
            app.records.append({"event": "phase", "name": name, "version": app.version,
                                "server_timezone": app.config["service.timezone"],
                                "server_clock": reply.headers.get("Date"),
                                "utc": datetime.now(timezone.utc).isoformat()})
        try:
            app.login(world.USER, world.PASSWORD)
            phase("before")
            result["before"] = world.check(app, facts)
            old_state = world.state(app, facts)
            if world is index:
                result["order_before"] = world.position_order(app, facts)
            phase("actions")
            for action in actions:
                action(app, facts)
                app.login(world.USER, world.PASSWORD)
            phase("after")
            result["after"] = world.check(app, facts)
            result["changed"] = changed(old_state, world.state(app, facts))
            result["healthy"] = world.healthy(app, facts)
            if world is index:
                result["order_after"] = world.position_order(app, facts)
                result["position_rows"] = positions(app, facts)
            phase("goal")
            result["goal"] = world.goal(app, facts)
            if extra:
                phase("extra")
                result["extra"] = extra(app, facts)
        except Exception as error:  # keep the failed run and its traffic
            result["error"] = "%s: %s" % (type(error).__name__, error)
            app.records.append({"event": "error", "trace": traceback.format_exc()})
        app.records.append({"event": "result", **result})
        dump(path, app.records)
    return result


def migration_effect(snap, path):
    """Start and stop a copy without any request and compare the databases."""
    out = {}
    with start(OLD, snapshot=snap) as app:
        app.stop()
        before = read_db(app)
        app.start()
        app.stop()
        out["same_version_restart"] = db_diff(before, read_db(app))
        app.version = NEW
        app.start()
        app.stop()
        out["upgrade"] = db_diff(before, read_db(app))
    path.write_text(json.dumps(out, indent=1, default=str, ensure_ascii=False))
    return out


def run_world(name, world, cells, seed, config, clock, repeats, out, summary):
    for rep in range(1, repeats + 1):
        folder = out / name / ("rep%d" % rep)
        with start(OLD, config=config,
                   clock_start=clock and clock - 3600) as app:
            facts = seed(app)
            dump(folder / "seed.jsonl", app.records + [{"event": "facts", **facts}])
            app.stop()
            snap = app.snapshot()
        try:
            migration_effect(snap, folder / "migration_effect.json")
            for cell, actions in cells.items():
                extra = index.durability if world is index and cell in (
                    "identifier+positions_move", "identifier+positions_recalc",
                    "identifier+v240") else None
                result = run_cell(world, snap, facts, actions, folder / (cell + ".jsonl"), clock, extra)
                summary.append({"world": name, "rep": rep, "cell": cell, **result})
                print(name, rep, cell, json.dumps(
                    {k: v for k, v in result.items() if k != "before"}, ensure_ascii=False)[:700],
                    flush=True)
        finally:
            snap.delete()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("what", nargs="*", default=["index", "date-fixed", "date-real"])
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    out = ROOT / "runs/stage1/index_date" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    summary = []
    try:
        for what in args.what:
            if what in ("index", "index-fixed"):
                run_world(what, index, INDEX_CELLS, index.seed, index.CONFIG,
                          FIXED_NOW if what == "index-fixed" else None,
                          args.repeats, out, summary)
                continue
            clock = FIXED_NOW if what == "date-fixed" else None
            for world, cells in DATE_CELLS.items():
                now = clock or int(time.time())
                if not (dates.valid_at(now) and dates.valid_at(now + 600)):
                    print("skipped: New York and UTC dates differ", what, world)
                    summary.append({"world": what + "-" + world, "skipped": "dates differ"})
                    continue
                run_world(what + "-" + world, dates, cells,
                          lambda app, w=world, n=now: dates.seed(app, w, n),
                          dates.config(world), clock, args.repeats, out, summary)
    finally:
        (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
        print(out)


if __name__ == "__main__":
    main()
