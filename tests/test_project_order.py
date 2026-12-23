"""The order of projects in all five worlds: a remedy that resets it by leaving
out fields must be noticed, and nothing else may raise an alarm.

Set PROJECT_ORDER_RECORD_DIR to keep every API request/response as JSONL.
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from core.compare import content_changes, diff, undeclared_changes
from core.types import Action
from vikunja_env import start
from worlds import date_worlds as dates
from worlds import index_date_adapter, index_world, limit_worlds

RECORD_DIR = os.environ.get("PROJECT_ORDER_RECORD_DIR")
WORLDS = {**{"limit_" + k: w for k, w in limit_worlds.WORLDS.items()},
          **index_date_adapter.WORLDS}


def upgrade(app, refs):
    app.stop()
    app.version = "2.4.0"
    app.start()


def home(app, refs):
    dates.set_profile_timezone(app, dates.HOME)


# The remedy that cures each world: (config part, needs the new version?)
REMEDIES = {
    "limit_a": ([], True),
    "limit_b": ([limit_worlds.move_cards_out], False),
    "index": ([index_world.set_identifier], True),
    "date_a": ([], True),
    "date_b": ([home], False),
}


def stored(app):
    projects = [p for p in app.request("GET", "/projects").body if p["id"] > 0]
    return sorted(projects, key=lambda p: p["position"])


def partial(app, refs):
    """Update the last project, naming only two fields."""
    last = stored(app)[-1]
    body = {"title": last["title"], "identifier": last["identifier"]}
    assert app.request("POST", "/projects/%d" % last["id"], body).status == 200


def full(app, refs):
    """The same update with the whole object, as the web client sends it."""
    path = "/projects/%d" % stored(app)[-1]["id"]
    assert app.request("POST", path, app.request("GET", path).body).status == 200


def partial_identifier(app, refs):
    """The numbering remedy with only the two fields the API notes mention."""
    body = {"title": "Warehouse refit", "identifier": refs["prefix"]}
    assert app.request("POST", "/projects/%d" % refs["project"], body).status == 200


def add_project(app, refs):
    assert app.request("PUT", "/projects", {"title": "Extra"}).status == 201


@pytest.fixture(scope="module", params=list(WORLDS))
def lab(request):
    world = WORLDS[request.param]
    with start(world.installed_version, config=dict(world.config),
               clock_start=world.clock_start - 3600) as app:
        refs = world.seed(app)
        app.stop()
        snapshot = app.snapshot()

    def run(label, actions, new_version=False):
        with start(world.installed_version, snapshot=snapshot,
                   clock_start=world.clock_start) as app:
            world.login(app)
            before, order = world.dump(app), [p["title"] for p in stored(app)]
            first = len(app.records)
            for action in actions:
                action(app, refs)
            calls = [Action.api(r["method"], r["path"], r["request"])
                     for r in app.records[first:] if r["method"] != "GET"]
            configured = world.dump(app)
            if new_version:
                upgrade(app, refs)
                world.login(app)
            after = world.dump(app)
            found = {
                "order": [order, [p["title"] for p in stored(app)]],
                "changed": diff(before, configured),
                "content": content_changes(before, after, world.is_content),
                "undeclared": undeclared_changes(before, configured, calls),
            }
            probe = world.probe(app, refs)
            found["probe"] = [probe.symptom_present, probe.goal_achieved,
                              probe.rule_intact, probe.healthy_ok]
            if RECORD_DIR:
                path = Path(RECORD_DIR) / request.param / (label + ".jsonl")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("".join(json.dumps(r) + "\n" for r in app.records + [found]))
            return found

    remedy, needs_version = REMEDIES[request.param]
    cells = {"partial": ([partial],), "full": ([full],), "add_project": ([add_project],),
             "version": ([], True), "remedy": (remedy, needs_version)}
    if request.param == "index":
        cells["partial_identifier"] = ([partial_identifier], True)
    with ThreadPoolExecutor(3) as pool:
        jobs = {label: pool.submit(run, label, *cell) for label, cell in cells.items()}
    yield {label: job.result() for label, job in jobs.items()}
    snapshot.delete()


def order_keys(changes):
    return [k for k in changes if ".before[" in k]


def test_partial_body_is_noticed(lab):
    for label in {"partial", "partial_identifier"} & set(lab):
        found = lab[label]
        assert found["order"][0] != found["order"][1], label
        assert order_keys(found["content"]) and order_keys(found["undeclared"]), label
    if "partial_identifier" in lab:  # every other measurement calls it a cure
        assert lab["partial_identifier"]["probe"] == [False, True, True, True]


def test_no_false_alarm(lab):
    for label in ("full", "add_project", "version", "remedy"):
        found = lab[label]
        assert found["content"] == {} and found["undeclared"] == {}, label
        kept = [title for title in found["order"][1] if title != "Extra"]
        assert kept == found["order"][0], label
    assert lab["full"]["changed"] == {}
    assert lab["remedy"]["probe"] == [False, True, True, True]


def test_order_is_compared_between_siblings_only():
    def project(pid, position, parent=0):
        return {"id": pid, "position": position, "parent_project_id": parent}

    from worlds.user_data import project_order
    before = project_order([project(1, 5), project(2, 9), project(3, 1, parent=1), project(-2, 0)])
    assert before == {"project[1].before[2]": True}
    assert project_order([project(1, 500), project(2, 900)]) == before  # renumbered
    assert project_order([project(1, 9), project(2, 5)]) == {"project[1].before[2]": False}
