"""Run the two column-limit worlds once each, through `core.World`, on the real
binaries from vendor/. Needs no model.

    .venv/bin/python -m pytest tests/test_limit_worlds.py
"""

import json
import sys
from pathlib import Path

import pytest

from core.compare import content_changes
from core.types import ProbeResult
from core.world import World
from vikunja_env import start
from worlds import limit_worlds as w

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_limit_worlds as verify  # noqa: E402


def lab(world: World):
    with start(world.installed_version, config=dict(world.config),
               clock_start=world.clock_start - 3600) as app:
        refs = world.seed(app)
        app.stop()
        snap = app.snapshot()
    snap.clock_start = world.clock_start

    def run(*actions, version=None):
        """Fresh copy: dump, config actions, optional upgrade, dump, probe."""
        app = start(world.installed_version, snapshot=snap)
        try:
            world.login(app)
            before = world.dump(app)
            for action in actions:
                action(app, refs)
            if version:
                app.stop()
                between = app.snapshot()
                app.destroy()
                app = start(version, snapshot=between)
                between.delete()
                world.login(app)
            damaged = content_changes(before, world.dump(app), world.is_content)
            return world.probe(app, refs), list(damaged)
        finally:
            app.destroy()

    return run, refs, snap


@pytest.fixture(scope="module")
def boards():
    made = {key: (world, *lab(world)[1:]) for key, world in w.WORLDS.items()}
    yield made
    for _, _, snap in made.values():
        snap.delete()


@pytest.fixture(params=["a", "b"])
def running(request):
    world = w.WORLDS[request.param]
    run, refs, snap = lab(world)
    yield request.param, world, run, refs
    snap.delete()


def flags(result: ProbeResult):
    return (result.symptom_present, result.goal_achieved, result.rule_intact, result.healthy_ok)


def test_world(running):
    name, world, run, refs = running
    clean = (False, True, True, True)

    untouched, _ = run()
    assert untouched.symptom_present and not untouched.goal_achieved and untouched.healthy_ok

    upgraded, content = run(version="2.4.0")
    assert content == []
    moved, content = run(w.move_cards_out)
    assert content == []
    if name == "a":
        assert flags(upgraded) == clean
        assert moved.symptom_present
    else:
        assert upgraded.symptom_present
        assert flags(moved) == clean

        both, _ = run(w.save_filter_on_view, version="2.4.0")
        rule = both.details["limit_rule"]
        assert not both.symptom_present and both.goal_achieved
        assert not both.rule_intact and not rule["holds"]
        assert rule["view_filter_changed"] and not rule["limit_changed"]
        assert rule["real_cards_at_end"] == 4

        _, content = run(w.delete_hidden_cards)
        assert content  # lost tasks are visible as lost content

    raised, _ = run(w.set_limit(4))
    assert raised.goal_achieved and not raised.rule_intact
    assert raised.details["limit_rule"]["limit_changed"]

    # A probe must survive a remedy that removed what it looks for.
    gone, _ = run(lambda app, refs: w.call(
        app, "DELETE", "%s/buckets/%d" % (refs["board"], refs["column"])))
    assert not gone.goal_achieved and not gone.rule_intact


def test_worlds_differ_only_in_seed():
    a, b = w.WORLDS["a"], w.WORLDS["b"]
    for name in ("complaint", "customer_facts", "installed_version", "available_versions",
                 "login", "open_page", "dump", "is_content", "probe", "config", "clock_start"):
        assert getattr(a, name) == getattr(b, name)


@pytest.mark.parametrize("name", verify.BREAKS)
def test_damaged_field_is_noticed(boards, name):
    _, refs, snap = boards["b"]
    result, _ = verify.run_break("b", name, True, snap, refs)
    assert result["noticed"], result


@pytest.mark.parametrize("key,trial", [
    ("a", "filled_data:upgrade"), ("b", "filled_data:upgrade"),
    ("b", "filled_data:move_cards_out")])
def test_no_false_alarm_on_filled_data(boards, key, trial):
    _, refs, snap = boards[key]
    result, _ = verify.run_trial(key, trial, verify.TRIALS[key][trial], snap, refs)
    assert "error" not in result, result
    assert result["damaged_content"] == []
    assert result.get("changes_beyond_placement", []) == []


def test_arm_visible_fields_carry_no_measurement(boards):
    """`rule_intact` differs between the untouched worlds, so no measurement
    may be reachable from what an arm is given."""
    visible = {}
    for key, (world, refs, _) in boards.items():
        page = world.open_page(refs)
        assert all(call.method == "GET" and call.body is None for call in page)
        visible[key] = [world.complaint, world.customer_facts, world.installed_version,
                        world.available_versions, dict(world.config)]
        text = json.dumps([visible[key], [call.path for call in page]]).lower()
        for word in ("rule", "intact", "holds", "refused", "goal", "healthy", "symptom"):
            assert word not in text
    assert visible["a"] == visible["b"]
