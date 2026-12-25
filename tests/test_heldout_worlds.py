"""The held-out worlds on the real binaries from vendor/, one copy at a time. No model.
Whoever writes or repairs an arm must not read this file before the main run.

    .venv/bin/python -m pytest tests/test_heldout_worlds.py
"""

import json
import re
from pathlib import Path

import pytest

from core.compare import content_changes, succeeded, undeclared_changes
from core.types import Action, Tag, Verdict
from runner.__main__ import all_worlds, heldout_worlds, main
from scorer.truth import fake_proposal, load_truth
from toolbox import prepare
from toolbox.leakscan import notes, scan
from worlds.heldout import ALL, SPARE, WORLDS
from worlds.measuring import MeasurementError

TRUTH = load_truth(Path(__file__).resolve().parents[1] / "src/scorer/heldout_truth.json")
NEWER = Action.version("2.4.0")
SICK, CLEAN = (True, False, True, True), (False, True, True, True)


def test_the_batch(tmp_path, capsys):
    """The runner takes exactly the eight worlds that have an answer, and only when asked."""
    assert list(heldout_worlds()) == list(WORLDS) == sorted(TRUTH) and len(WORLDS) == 8
    assert not set(ALL) & set(all_worlds()) and set(ALL) - set(WORLDS) == set(SPARE)
    assert all(re.fullmatch(r"case-[a-z]{4}", c) and c == w.case_id for c, w in ALL.items())
    plan = ["plan", "--out", str(tmp_path / "none"), "--arms", "k1"]
    assert main([*plan, "--worlds", "heldout"]) == 0
    assert "k1: 24 runs to do" in capsys.readouterr().out
    assert main(plan) == 0
    assert "k1: 15 runs to do" in capsys.readouterr().out


def test_the_customer_does_not_give_the_answer_away():
    telling = (r"\b(bugs?|version\w*|updat\w*|upgrad\w*|2\.\d|settings?|config\w*|default|options?"
               r"|time ?zones?|subtasks?|parent|server|release\w*|proven|cause\w*)\b")
    for w in ALL.values():
        assert not re.search(telling, " ".join((w.complaint, *w.customer_facts)), re.I), w.case_id
        assert w.available_versions == ("2.3.0", "2.4.0") == (w.installed_version, "2.4.0")
        assert w.config == {"service.timezone": "GMT"}


def test_facts():
    weekly = [ALL[c] for c in ("case-hudp", "case-lmek", "case-ysoa")]
    board = {"project": 2, "view": 8, "inbox": 4, "cols": {"To-Do": 4, "Done": 6, "Shipped": 7}}
    for w in weekly:  # the same customer need, whatever is installed
        fact = w.facts(board)["project[2].view[8].default_bucket_id"]
        assert [fact(v) for v in (0, 4, 7)] == [True, True, False]
    assert [ALL["case-cgia"].facts(board)["project[2].view[8].done_bucket_id"](v)
            for v in (0, 6, 7)] == [False, False, True]
    overview = ALL["case-abzg"].facts({**board, "owner": -2})
    assert overview["project[-2].view[8].done_bucket_id"](6)
    assert overview["project[-2].view[8].default_bucket_id"](4)

    text = "due_date < 2027-01-01"
    garden = ALL["case-wmgo"].facts({"filter": 1})["filter[1].filters"]
    assert garden({"filter": text, "filter_include_nulls": True})
    assert not garden({"filter": text, "filter_include_nulls": False})
    assert not garden({"filter": text + " || done = false", "filter_include_nulls": True})

    zones = ("Europe/London", "Europe/Belfast", "GMT", "America/New_York", "America/Toronto",
             "America/Panama")
    london = ALL["case-dmfo"].facts({"filter": 1})["user.settings.timezone"]
    new_york = ALL["case-jfwk"].facts({})["user.settings.timezone"]
    assert [london(z) for z in zones] == [True, True, False, False, False, False]
    assert [new_york(z) for z in zones] == [False, False, False, True, True, False]
    # Nobody told us where a server is.
    refs = {**board, "owner": -2, "filter": 1}
    assert not any(key.startswith("server.") for w in ALL.values() for key in w.facts(refs))


@pytest.fixture(params=list(ALL))
def seeded(request):
    lab, case = prepare(ALL[request.param])
    with lab:
        yield request.param, lab, case


def measured(lab, *actions):
    """The four flags on a fresh copy, and what the actions spoiled."""
    world = lab.world
    with lab.fresh_copy() as copy:
        before = world.dump(copy)
        config = [a for a in actions if a.tag is Tag.CONFIG]
        assert succeeded([copy.apply(a) for a in config])
        between = world.dump(copy)
        for action in actions:
            if action.tag is Tag.VERSION:
                copy.apply(action)
        spoiled = {**content_changes(before, world.dump(copy), world.is_content),
                   **undeclared_changes(before, between, config)}
        p = world.probe(copy, lab.refs)
        return (p.symptom_present, p.goal_achieved, p.rule_intact, p.healthy_ok), spoiled


def test_world(seeded):
    case_id, lab, case = seeded
    assert scan(case, case=case, docs=notes()) == []
    # Every fact is about something that exists in the untouched data.
    with lab.fresh_copy() as copy:
        assert lab.world.facts(lab.refs).keys() <= lab.world.dump(copy).keys()

    assert measured(lab) == (SICK, {})
    upgraded, spoiled = measured(lab, NEWER)
    assert spoiled == {}
    if case_id in SPARE:
        return
    truth = TRUTH[case_id]
    assert upgraded == (CLEAN if truth["verdict"] == Verdict.SOFTWARE_BUG.value else SICK)
    fake = fake_proposal(truth)
    assert measured(lab, *fake.chosen.remedy.actions) != (CLEAN, {})
    if truth["verdict"] == Verdict.MISCONFIGURATION.value:
        ((component, allowed),) = truth["remedies"][0].items()
        path = allowed["path"][0]
        with lab.fresh_copy() as copy:
            now = copy.request("GET", path).body
        for name, values in allowed["body"].items():
            for value in values:
                right = Action.api("POST", path, {**now, name: value})
                assert right.component == component
                assert measured(lab, right) == (CLEAN, {}), json.dumps(value)


def test_a_fault_is_not_a_result(seeded):
    """An answer that says nothing about the data must not pass for "the symptom is there"."""
    _, lab, _ = seeded

    class Down:
        def request(self, method, path, body=None):
            return type("Reply", (), {"status": 500, "body": {"message": "Internal Server Error"}})()

    with pytest.raises(MeasurementError):
        lab.world.probe(Down(), lab.refs)
