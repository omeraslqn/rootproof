"""Runs the numbering world and both date worlds once on the real binaries.

Set INDEX_DATE_RECORD_DIR to keep every API request/response as JSONL.
"""

import json
import os
from pathlib import Path

import pytest

from core.compare import undeclared_changes
from core.logic import condition_holds
from core.types import Action, ApiResponse, Condition, Op
from vikunja_env import start
from worlds import date_worlds as dates
from worlds import index_world as index
from worlds.index_date_adapter import WORLDS

RECORD_DIR = os.environ.get("INDEX_DATE_RECORD_DIR")
NEW = "2.4.0"


class MiniLab:
    """Seed once, then measure fresh copies, like the real lab will."""

    def __init__(self, name):
        self.name, self.world = name, WORLDS[name]
        clock = self.world.clock_start
        with start(self.world.installed_version, config=dict(self.world.config),
                   clock_start=clock and clock - 3600) as app:
            self.refs = self.world.seed(app)
            self.keep("seed", app)
            app.stop()
            self.snapshot = app.snapshot()

    def keep(self, label, app, **extra):
        if RECORD_DIR:
            path = Path(RECORD_DIR) / self.name / (label + ".jsonl")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(json.dumps(r) + "\n" for r in app.records + [extra]))

    def run(self, label, *actions):
        """Return (probe result, open page response, changed keys, changes that
        no call of the actions names)."""
        with start(self.world.installed_version, snapshot=self.snapshot,
                   clock_start=self.world.clock_start) as app:
            self.world.login(app)
            before = self.world.dump(app)
            first = len(app.records)
            for action in actions:
                action(app, self.refs)
                self.world.login(app)
            calls = [Action.api(r["method"], r["path"], r["request"]) for r in app.records[first:]
                     if r["method"] != "GET" and r["path"] != "/login"]
            after = self.world.dump(app)
            side_effects = undeclared_changes(before, after, calls)
            (call,) = self.world.open_page(self.refs)
            page = app.request(call.method, call.path, call.body)
            result = self.world.probe(app, self.refs)
            changed = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
            self.keep(label, app, probe=vars(result), changed=sorted(changed))
        return result, page, changed, side_effects

    def content(self, changed):
        return {k for k in changed if self.world.is_content(k)}


@pytest.fixture(scope="module", params=list(WORLDS))
def lab(request):
    lab = MiniLab(request.param)
    yield lab
    lab.snapshot.delete()


def restart(app, refs):
    app.restart()


def upgrade(app, refs):
    app.stop()
    app.version = NEW
    app.start()


def profile_home(app, refs):
    dates.set_profile_timezone(app, dates.HOME)


def server_utc(app, refs):
    dates.set_server_timezone(app, "UTC")


def delete_subject(app, refs):
    path = "/filters/%d" % refs["filter"] if "filter" in refs else "/projects/%d" % refs["project"]
    assert app.request("DELETE", path).status == 200


def flags(result):
    return (result.symptom_present, result.goal_achieved, result.rule_intact, result.healthy_ok)


PRESENT = (True, False, True, True)
CURED = (False, True, True, True)
# (label, actions, expected flags); measured before in runs/stage1/index_date/
CELLS = {
    "index": [
        ("version", [upgrade], PRESENT),
        ("identifier", [index.set_identifier], PRESENT),
        ("positions", [index.recalculate_positions], PRESENT),
        ("identifier+version", [index.set_identifier, upgrade], CURED),
        ("identifier+positions", [index.set_identifier, index.recalculate_positions], CURED),
    ],
    "date_a": [
        ("version", [upgrade], CURED),
        ("profile", [profile_home], PRESENT),
        ("server_utc", [server_utc], CURED),
    ],
    "date_b": [
        ("version", [upgrade], PRESENT),
        ("profile", [profile_home], CURED),
        ("profile+version", [profile_home, upgrade], CURED),
    ],
}


def shows_symptom(name, page):
    """The complaint, read from the customer's open page alone."""
    reply = ApiResponse(page.status, page.body)
    if name == "index":
        return any(index.rendered(t).startswith("#") for t in page.body)
    return condition_holds(Condition(0, "body.*.title", Op.NOT_CONTAINS, dates.MISSING), [reply])


def test_world(lab):
    cells = [("baseline", [], PRESENT), ("restart", [restart], PRESENT)] + CELLS[lab.name]
    for label, actions, expected in cells:
        result, page, changed, side_effects = lab.run(label, *actions)
        assert flags(result) == expected, (label, result.details)
        assert shows_symptom(lab.name, page) == result.symptom_present, label
        assert lab.content(changed) == set(), label
        if upgrade not in actions:  # a migration is not the remedy's doing
            assert side_effects == {}, label
        if label in ("baseline", "restart"):
            assert changed == set(), label


def test_only_the_upgrade_lasts():
    lab = MiniLab("index")
    try:
        for label, repair, returns in (("move", index.move_task, True),
                                       ("recalculate", index.recalculate_positions, True),
                                       ("upgrade", upgrade, False)):
            with start(lab.world.installed_version, snapshot=lab.snapshot,
                       clock_start=lab.world.clock_start) as app:
                lab.world.login(app)
                for action in (index.set_identifier, repair):
                    action(app, lab.refs)
                    lab.world.login(app)
                assert lab.world.recurs(app, lab.refs) is returns, label
                lab.keep("recurs_" + label, app, recurs=returns)
    finally:
        lab.snapshot.delete()


def test_missing_subject_is_reported_not_raised(lab):
    result, _, changed, _ = lab.run("deleted", delete_subject)
    assert result.symptom_present and not result.goal_achieved and not result.rule_intact
    assert lab.content(changed)


def _update(path, **fields):
    """GET the object, change some fields, POST it back."""
    def action(app, refs):
        target = path % refs
        body = {**app.request("GET", target).body, **fields}
        assert app.request("POST", target, body).status == 200
    return action


def _change_setting(app, refs):
    settings = app.request("GET", "/user").body["settings"]
    assert app.request("POST", "/user/settings/general",
                       {**settings, "week_start": 3}).status == 200


def _delete_view(app, refs):
    assert app.request("DELETE", "/projects/%(project)d/views/%(any_view)d" % refs).status == 200


def _add_comment(app, refs):
    assert app.request("PUT", "/tasks/1/comments", {"comment": "x"}).status == 201


def _edit_column(**fields):
    def action(app, refs):
        path = "/projects/%(project)d/views/%(board)d/buckets" % refs
        column = app.request("GET", path).body[0]
        assert app.request("POST", "%s/%d" % (path, column["id"]),
                           {**column, **fields}).status == 200
    return action


DAMAGE = [  # (what is broken, how, end of the key that must differ, customer content?)
    ("priority", _update("/tasks/1", priority=4), "task[1].priority", True),
    ("due date", _update("/tasks/1", due_date="2026-12-20T10:00:00Z"), "task[1].due_date", True),
    ("colour", _update("/tasks/1", hex_color="ff0000"), "task[1].hex_color", True),
    ("comment", _add_comment, "task[1].comments", True),
    ("column title", _edit_column(title="x"), "].title", True),
    ("column limit", _edit_column(limit=9), "].limit", False),
    ("project description", _update("/projects/%(project)d", description="x"),
     "].description", True),
    ("view title", _update("/projects/%(project)d/views/%(any_view)d", title="x"), "].title", True),
    ("view filter", _update("/projects/%(project)d/views/%(any_view)d",
                            filter={"filter": "done = false"}), "].filter", False),
    ("deleted view", _delete_view, "].view_kind", True),
    ("profile setting", _change_setting, "user.settings.week_start", False),
    ("filter title", _update("/filters/%(filter)d", title="x"), "].title", True),
    ("filter text", _update("/filters/%(filter)d", filters={"filter": "done = false"}),
     "].filters", False),
]


def test_comparison_notices_damage(lab):
    with start(lab.world.installed_version, snapshot=lab.snapshot,
               clock_start=lab.world.clock_start) as app:
        lab.world.login(app)
        views = app.request("GET", "/projects/%d/views" % lab.refs["project"]).body
        refs = {**lab.refs, "any_view": next(v["id"] for v in views if v["view_kind"] == "gantt"),
                "board": next(v["id"] for v in views if v["view_kind"] == "kanban")}
        noticed = {}
        for name, action, key, content in DAMAGE:
            if name.startswith("filter ") and "filter" not in refs:
                continue
            before = lab.world.dump(app)
            action(app, refs)
            after = lab.world.dump(app)
            changed = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
            noticed[name] = sorted(changed)
            assert any(k.endswith(key) for k in changed), (name, changed)
            assert bool(lab.content(changed)) is content, (name, changed)
        lab.keep("damage", app, noticed=noticed)


def test_date_worlds_look_the_same_to_an_arm():
    a, b = WORLDS["date_a"], WORLDS["date_b"]
    same = ("complaint", "customer_facts", "installed_version", "available_versions",
            "open_page", "recurs", "dump", "is_content", "probe", "clock_start")
    assert all(getattr(a, f) == getattr(b, f) for f in same)
    assert a.case_id != b.case_id and a.config != b.config
