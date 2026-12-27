import copy
import json
from pathlib import Path

import pytest

from core import (
    Action, ApiCall, ApiResponse, Budget, BudgetExceeded, Case, CheckCode, CheckError, Condition,
    GateCheck, GateResult, Hypothesis, HypothesisLedger, HypothesisStatus, Op, Prediction,
    ProbeResult, Proposal, Remedy, RunRecord, SymptomCheck, Verdict, condition_holds, from_json,
    read_record, symptom_present, to_json, visible_response,
)
from core.compare import (
    ABSENT, content_changes, diff, field_name, flatten, group_parts, needed_actions, succeeded,
    undeclared_changes, with_field,
)
from core.leaks import find_leaks
from core.world import World

CASE = Case("c", "text", "1", ("1", "2"), "2030-01-01T00:00:00Z",
            state={"/x": [1]}, server_settings={"S": "old"})
CONFIG = Remedy((Action.api("POST", "/things/7", {"a": 1, "b": 2}),))
VERSION = Remedy((Action.version("2"),))
H1 = Hypothesis("h1", "one", Verdict.SOFTWARE_BUG, VERSION)
H2 = Hypothesis("h2", "two", Verdict.MISCONFIGURATION, CONFIG)


def proposal(**changes):
    base = dict(verdict=Verdict.SOFTWARE_BUG, hypotheses=(H1, H2), chosen_id="h1", rival_id="h2")
    return Proposal(**(base | changes))


@pytest.mark.parametrize("path", ["things", "//host/x", "/a/../b", "http://host/x"])
def test_api_path_stays_on_the_api_root(path):
    with pytest.raises(ValueError):
        ApiCall("GET", path)


def test_action_validation():
    with pytest.raises(ValueError):
        Action.api("GET", "/things")
    with pytest.raises(ValueError):
        from_json(Action, {"kind": "VERSION"})


def test_remedy_parts_ignore_ids_and_put_version_last():
    remedy = Remedy((
        Action.version("2"), Action.api("POST", "/things/7/colour"),
        Action.api("POST", "/things/-8/colour?x=1"), Action.server_setting("S", "v"),
    ))
    parts = remedy.components()
    assert list(parts) == ["api:/things/{id}/colour", "server:S", "version"]
    assert len(parts["api:/things/{id}/colour"]) == 2


def test_restart_is_not_a_remedy():
    with pytest.raises(ValueError):
        Remedy((Action.restart(),))


@pytest.mark.parametrize("path,op,value,expected", [
    ("status", Op.EQ, 200, True),
    ("body.items.*.name", Op.CONTAINS, "a", True),
    ("body.items.*.name", Op.NOT_CONTAINS, "a", False),
    ("body.items.1.name", Op.NE, "b", False),
    ("body.empty", Op.LEN_EQ, 0, True),
    ("body.empty.*.name", Op.LEN_EQ, 0, True),
    ("body.n", Op.GT, 2, True),
    ("body.n", Op.LT, 2, False),
])
def test_conditions(path, op, value, expected):
    body = {"items": [{"name": "a"}, {"name": "b"}], "empty": None, "n": 3}
    assert condition_holds(Condition(0, path, op, value), [ApiResponse(200, body)]) is expected


def test_broken_check_is_an_error_even_after_a_false_condition():
    check = SymptomCheck("d", (ApiCall("GET", "/x"),), (
        Condition(0, "status", Op.EQ, 500), Condition(0, "body.missing", Op.EQ, 1)))
    with pytest.raises(CheckError):
        symptom_present(check, [ApiResponse(200, {})])
    with pytest.raises(CheckError):
        symptom_present(check, [])


def test_visible_response_redacts_and_cuts_visibly():
    seen = visible_response(200, {"a": [{"token": "x1", "n": 1}]})
    assert seen.body == {"a": [{"token": "<redacted>", "n": 1}]}
    assert visible_response(200, {"m": "http://127.0.0.1:5123/x"}).body == {"m": "http://<host>/x"}
    cut = visible_response(200, ["y" * 50], max_chars=10).body
    assert cut["truncated"] and cut["total_chars"] == 54 and len(cut["start"]) == 10


def test_long_body_is_summarised_before_it_is_cut():
    body = [{"id": 1, "title": "", "labels": ["z" * 200], "tasks": None}]
    seen = visible_response(200, body, max_chars=120).body
    assert seen == {"omitted_fields": ["labels"], "summary": [{"id": 1, "title": "", "tasks": None}]}
    assert visible_response(200, [], always_summarise=True).body == {
        "omitted_fields": [], "summary": []}


def test_budget():
    budget = Budget(1, 1)
    budget.spend_experiment()
    with pytest.raises(BudgetExceeded):
        budget.spend_experiment()
    budget.refund_experiment()
    budget.spend_experiment()
    budget.spend_proposal()
    assert budget.proposals_left == 0
    with pytest.raises(BudgetExceeded):
        budget.spend_proposal()


def test_ledger_refutation_is_permanent_and_predictions_come_first():
    ledger = HypothesisLedger()
    ledger.add(H1)
    ledger.add(H2)
    ledger.predict("e1", (Prediction("h1", False), Prediction("h2", True)))
    ledger.observe("e1", True)
    assert ledger.status == {"h1": HypothesisStatus.REFUTED, "h2": HypothesisStatus.SUPPORTED}
    with pytest.raises(ValueError):
        ledger.predict("e1", (Prediction("h1", True),))
    ledger.predict("e2", (Prediction("h1", True), Prediction("h2", False)))
    ledger.observe("e2", None)
    assert ledger.status["h2"] is HypothesisStatus.SUPPORTED
    ledger.predict("e3", (Prediction("h1", True),))
    ledger.observe("e3", True)
    assert ledger.status["h1"] is HypothesisStatus.REFUTED
    with pytest.raises(ValueError):
        ledger.add(Hypothesis("h1", "edited", Verdict.SOFTWARE_BUG, VERSION))


def test_refuted_hypothesis_cannot_return_under_a_new_name():
    ledger = HypothesisLedger()
    ledger.add(H2)
    ledger.predict("e1", (Prediction("h2", False),))
    ledger.observe("e1", True)
    same = Hypothesis("new", "other words", Verdict.MISCONFIGURATION,
                      Remedy((Action.api("POST", "/things/7/", {"b": 2, "a": 1}),)), "h2")
    near = Hypothesis("near", "x", Verdict.MISCONFIGURATION,
                      Remedy((Action.api("POST", "/things/7", {"a": 9}),)))
    ledger.add(same)
    ledger.add(near)
    assert ledger.status["new"] is HypothesisStatus.REFUTED
    assert ledger.status["near"] is HypothesisStatus.OPEN
    assert ledger.refuted_lookalikes(near) == ("h2", "new")
    with pytest.raises(ValueError):
        ledger.predict("e2", (Prediction("h2", True), Prediction("new", True)))


def test_ledger_backs_only_tested_and_registered_hypotheses():
    ledger = HypothesisLedger()
    assert len(ledger.problems(proposal())) == 2
    ledger.add(H1)
    ledger.add(H2)
    assert len(ledger.problems(proposal())) == 2
    ledger.predict("e1", (Prediction("h1", False), Prediction("h2", False)))
    ledger.observe("e1", False)
    assert ledger.problems(proposal()) == ()
    swapped = Hypothesis("h1", "one", Verdict.SOFTWARE_BUG, CONFIG)
    assert ledger.problems(proposal(hypotheses=(swapped, H2)))
    ledger.predict("e2", (Prediction("h1", False),))
    ledger.observe("e2", True)
    assert ledger.problems(proposal()) == ("chosen hypothesis was refuted",)


def test_proposal_problems():
    assert proposal().problems(CASE) == ()
    assert Proposal(Verdict.NOT_PROVEN).problems(CASE) == ()
    assert Proposal(Verdict.TWO_CAUSES).problems(CASE)
    assert proposal(rival_id="h1").problems(CASE)
    assert proposal(verdict=Verdict.TWO_CAUSES).problems(CASE)


@pytest.mark.parametrize("implies,remedy", [
    (Verdict.SOFTWARE_BUG, CONFIG),
    (Verdict.NOT_PROVEN, CONFIG),
    (Verdict.MISCONFIGURATION, VERSION),
    (Verdict.MISCONFIGURATION, Remedy((Action.version("1"),))),
    (Verdict.MISCONFIGURATION, Remedy((Action.version("3"),))),
    (Verdict.MISCONFIGURATION, Remedy((Action.server_setting("S", "old"),))),
    (Verdict.MISCONFIGURATION, Remedy((Action.server_setting("other", "x"),))),
    (Verdict.MISCONFIGURATION, Remedy((Action.api("POST", "/login", {}),))),
])
def test_sham_rivals_are_refused(implies, remedy):
    rival = Hypothesis("h2", "two", implies, remedy)
    assert proposal(hypotheses=(H1, rival)).problems(CASE)


def test_failed_calls_make_a_trial_invalid():
    assert succeeded([ApiResponse(201), None])
    assert not succeeded([ApiResponse(200), ApiResponse(404)])


def test_dependent_actions_form_one_part():
    create = Action.api("PUT", "/shelves", {"title": "n"})
    use = Action.api("POST", "/shelves/5/things", {"id": 1})
    other = Action.api("POST", "/people/1", {"name": "x"})

    def runs(actions):
        return use not in actions or create in actions[:actions.index(use)]

    assert group_parts(Remedy((create, use)), runs) == ((create, use),)
    assert group_parts(Remedy((other, create, use)), runs) == ((other,), (create, use))
    assert group_parts(Remedy((create, other)), lambda a: True) == ((create,), (other,))


def simulated(needs, cure):
    """`needs`: action signature -> actions that must have succeeded before."""
    def failing(actions):
        done, bad = [], set()
        for i, action in enumerate(actions):
            if all(n in done for n in needs.get(action.signature, ())):
                done.append(action)
            else:
                bad.add(i)
        return bad

    return failing, lambda actions: not failing(actions) and cure(actions)


def test_needless_calls_cannot_tie_two_parts_together():
    name = Action.api("POST", "/shelves/1", {"title": "n"})
    place = Action.api("POST", "/things/5/place", {"at": 1})
    create = Action.api("PUT", "/shelves", {})
    rename = Action.api("POST", "/shelves/9", {})
    fill = Action.api("PUT", "/shelves/9/things", {})
    move = Action.api("POST", "/things/8/place", {})
    failing, cures = simulated(
        {rename.signature: [create], fill.signature: [create], move.signature: [fill]},
        lambda done: name in done and place in done)

    def runs(actions):
        return not failing(actions)

    junk = Remedy((create, name, rename, fill, place, move))
    assert len(group_parts(junk, runs)) == 1  # what went wrong before
    needed = needed_actions(junk, failing, cures)
    assert needed == (name, place)
    assert group_parts(Remedy(needed), runs) == ((name,), (place,))


def test_a_mess_and_its_cleanup_are_removed_together():
    cure = Action.api("POST", "/shelves/1", {})
    mess, cleanup = Action.api("PUT", "/shelves", {}), Action.api("DELETE", "/shelves/9")
    failing, cures = simulated(
        {cleanup.signature: [mess]},
        lambda done: cure in done and (mess not in done or cleanup in done))
    assert needed_actions(Remedy((mess, cleanup, cure)), failing, cures) == (cure,)


def test_needed_steps_stay_and_one_of_two_repeats_goes():
    create = Action.api("PUT", "/shelves", {})
    one, two = (Action.api("POST", "/shelves/5/things", {"id": n}) for n in (1, 2))
    failing, cures = simulated({one.signature: [create], two.signature: [create]},
                               lambda done: one in done or two in done)
    assert needed_actions(Remedy((create, one, two)), failing, cures) == (create, one)
    newer = Action.version("2")
    both = simulated({}, lambda done: len(done) == 2)
    assert needed_actions(Remedy((newer, one)), *both) == (one, newer)
    assert needed_actions(Remedy((one,)), *simulated({}, lambda done: True)) == (one,)


def test_undeclared_changes():
    before = {"shelf[5].title": "a", "shelf[5].size": 2, "shelf[5].place": 3,
              "user.settings.lang": "en", "user.settings.week": 1, "shelf[5].cards": [1]}
    after = before | {"shelf[5].size": 4, "shelf[5].place": 0, "shelf[5].cards": []}
    resize = Action.api("POST", "/shelves/5", {"title": "a", "size": 4})
    assert list(undeclared_changes(before, after, [resize])) == ["shelf[5].place"]
    whole = Action.api("POST", "/shelves/5", {"title": "a", "size": 4, "place": 0})
    assert undeclared_changes(before, after, [whole]) == {}
    settings = Action.api("POST", "/user/settings/general", {"lang": "de"})
    after = before | {"user.settings.lang": "de", "user.settings.week": 0}
    assert list(undeclared_changes(before, after, [settings])) == ["user.settings.week"]
    gone = {k: v for k, v in before.items() if not k.startswith("shelf")}
    assert undeclared_changes(before, gone, [Action.api("DELETE", "/shelves/5")]) == {}
    assert undeclared_changes(before, gone, [settings])
    new = before | {"shelf[6].title": "n"}
    assert undeclared_changes(before, new, [resize])
    assert undeclared_changes(before, new, [Action.api("PUT", "/shelves", {})]) == {}


@pytest.mark.parametrize("path,answer,own,foreign", [
    ("/projects/2/tasks", {"id": 7}, ["task[7].title"], ["task[8].title", "label[7].title"]),
    ("/projects/2/views/3/buckets?x=1", {"id": 7}, ["project[2].view[3].column[7].title"],
     ["project[2].view[3].column[8].title", "project[2].view[7].title", "task[7].title"]),
    ("/projects/2/views/", {"id": 7}, ["project[2].view[7].title", "project[2].view[7].column[1].x"],
     ["project[2].view[8].title", "project[7].title"]),
    ("/projects", {"id": 7}, ["project[7].title", "project[7].view[1].column[2].title",
                              "project[1].before[7]", "project[7].before[9]"],
     ["project[8].title", "project[1].before[8]", "task[7].title"]),
    ("/projects/2/duplicate", {"duplicated_project": {"id": 7}},
     ["project[7].title", "task[5].title"], ["project[2].size", "task[6].title"]),
    ("/tasks/2/duplicate", {"duplicated_task": {"id": 7}}, ["task[7].title"], ["task[2].size"]),
    ("/filters", {"id": 7}, ["filter[7].title", "project[-8].view[1].title"],
     ["filter[8].title", "project[7].title", "project[-7].view[1].title"]),
    ("/labels", {"id": 7}, ["label[7].title"], ["label[8].title"]),
    ("/teams", {"id": 7}, [], ["task[7].title", "project[7].title"]),
])
def test_what_a_put_created_is_told_by_its_answer(path, answer, own, foreign):
    after = {k: "x" for k in own + foreign} | {"task[5].project_id": 7, "task[6].project_id": 8}
    before = {k: v for k, v in after.items() if k.endswith("project_id")}
    put, other = Action.api("PUT", path, {}), Action.api("POST", path, {})
    reply = ApiResponse(201, answer)
    assert undeclared_changes(before, after, [put], [reply]).keys() == set(foreign)
    for actions, replies in (([other], [reply]), ([put], [ApiResponse(201, None)]),
                             ([put], [None])):
        assert undeclared_changes(before, after, actions, replies).keys() == set(own + foreign)


def test_with_field_writes_to_every_call_on_that_object_whatever_the_case():
    resize = Action.api("POST", "/shelves/5", {"title": "a", "SIZE": 4, "in": {"x": 1}})
    other = Action.api("POST", "/shelves/6", {"size": 4})
    changed = with_field((resize, other), "shelf[5].size", 2)
    assert changed == (Action.api("POST", "/shelves/5", {"title": "a", "size": 2, "in": {"x": 1}}),
                       other)
    # A field that was left out, or only named deeper down, is sent as well.
    assert with_field((resize,), "shelf[5].x", 0)[0].call.body["x"] == 0
    assert with_field((other,), "shelf[5].size", 2) == (other,)


def test_only_the_top_level_of_a_body_declares_a_change():
    before, after = {"user.settings.week": 1}, {"user.settings.week": 0}

    def undeclared(body):
        action = Action.api("POST", "/user/settings/general", body)
        return undeclared_changes(before, after, [action])

    assert undeclared({"extra": {"week": 1}}) and not undeclared({"WEEK": 0})


def test_content_must_survive_but_may_grow():
    def is_content(key):
        return key.endswith("title")

    before = {"t[1].title": "a", "t[1].size": 1}
    assert content_changes(before, {"t[1].title": "a", "t[2].title": "b"}, is_content) == {}
    assert content_changes(before, {}, is_content) == {"t[1].title": ["a", "<absent>"]}


def test_gate_result_never_accepts_an_unchecked_definite_verdict():
    assert GateResult(Verdict.SOFTWARE_BUG, ()).final_verdict is Verdict.NOT_PROVEN
    assert GateResult(Verdict.NOT_PROVEN, ()).accepted


def test_feedback_hides_which_control_failed():
    result = GateResult(Verdict.SOFTWARE_BUG, (
        GateCheck(CheckCode.GOAL, True), GateCheck(CheckCode.RESTART_ONLY, False, "secret"),
        GateCheck(CheckCode.VERSION_ONLY, False, "secret")))
    feedback = result.feedback(1)
    assert feedback.failed == (CheckCode.VERDICT,)
    assert "secret" not in str(feedback) and "ONLY" not in str(feedback)


def test_feedback_never_names_the_rule_and_reports_controls_only_alone():
    def failed(*codes):
        checks = tuple(GateCheck(c, False) for c in codes)
        return GateResult(Verdict.MISCONFIGURATION, checks).feedback(1).failed

    # A remedy without effect reads the same whether or not the rule worked before.
    assert failed(CheckCode.SYMPTOM_AFTER) == failed(
        CheckCode.SYMPTOM_AFTER, CheckCode.RULE, CheckCode.VERSION_ONLY)
    assert failed(CheckCode.RULE) == failed(CheckCode.VERSION_ONLY) == (CheckCode.VERDICT,)


def test_feedback_names_the_fields_a_remedy_changed():
    result = GateResult(Verdict.TWO_CAUSES, (GateCheck(CheckCode.DATA, False, "secret"),
                                             GateCheck(CheckCode.PARTS, False)),
                        changed_fields=("shelf.size",))
    feedback = result.feedback(1)
    assert feedback.failed == (CheckCode.DATA,)
    assert feedback.messages[0].endswith("Changed: shelf.size")
    assert "secret" not in str(feedback)
    hidden = GateResult(Verdict.TWO_CAUSES, (GateCheck(CheckCode.PARTS, False),),
                        changed_fields=("shelf.size",)).feedback(1)
    assert "shelf" not in str(hidden)


@pytest.mark.parametrize("key,name", [
    ("shelf[3].box[-1].title", "box.title"), ("user.settings.week", "settings.week"),
    ("shelf[1].before[2]", "shelf.position"),
])
def test_field_names_carry_no_ids(key, name):
    assert field_name(key) == name


def test_flatten_keeps_unknown_fields():
    flat = flatten("a[1].task[2]", {
        "title": "t", "brand_new": 0, "updated": "x", "position": 3,
        "created": "2026-01-01T02:00:00+02:00", "made": "2026-01-01T02:00:00+02:00",
        "by": {"name": "n", "updated": "2026-01-01T02:00:00Z"}})
    assert flat == {"a[1].task[2].title": "t", "a[1].task[2].brand_new": 0,
                    "a[1].task[2].created": "2026-01-01T00:00:00+00:00",
                    "a[1].task[2].made": "2026-01-01T02:00:00+02:00",  # not a known time field
                    "a[1].task[2].by": {"name": "n"}}
    assert flatten("column[1]", {"position": 3}) == {"column[1].position": 3}


@pytest.mark.parametrize("old,new", [
    ("2026-12-27T12:00:00+03:00", "2026-12-27T09:00:00Z"),  # one moment, two texts
    ("0001-01-01T00:00:00Z", "not set"),
    ("2026-02-31T12:00:00Z", "2026-03-03T12:00:00Z"),  # there is no 31 February
])
def test_text_that_looks_like_a_time_is_text(old, new):
    for name in ("title", "description", "something_new"):
        assert diff(flatten("task[1]", {name: old}), flatten("task[1]", {name: new})) == {
            f"task[1].{name}": [old, new]}
    comments = [flatten("task[1]", {"comments": [{"comment": text}]}) for text in (old, new)]
    assert diff(*comments)


def test_known_times_are_compared_as_moments_and_never_raise():
    def due(text):
        return flatten("task[1]", {"due_date": text, "reminders": [{"reminder": text}]})

    assert not diff(due("2026-12-27T12:00:00+03:00"), due("2026-12-27T09:00:00Z"))
    assert diff(due("2026-12-27T12:00:00Z"), due("2026-12-27T09:00:00Z"))
    for odd in ("2026-02-31T12:00:00Z", "0001-01-01T00:00:00+05:00", "9999-12-31T23:00:00-05:00"):
        assert due(odd)["task[1].due_date"] == odd


def test_free_form_settings_are_compared_as_sent():
    def stored(value):
        return flatten("user.settings", {"frontend_settings": value})

    for old, new in (({"updated": "2026-01-01T00:00:00Z"}, {}), ({"a": 1}, {"a": True}),
                     ({"created": "2026-12-27T12:00:00+03:00"}, {"created": "2026-12-27T09:00:00Z"})):
        assert diff(stored(old), stored(new))
    # Only a time stamp is left out, not anything that is merely called "updated".
    assert flatten("task[1]", {"reactions": {"updated": [1]}}) == {
        "task[1].reactions": {"updated": [1]}}


def test_text_that_equals_the_marker_is_not_a_missing_field():
    text = "<absent>"
    assert diff({"t[1].title": text}, {}) == {"t[1].title": [text, ABSENT]}
    assert diff({}, {"t[1].title": text}) and not diff({"t[1].title": text}, {"t[1].title": text})
    for after in ({}, {"t[1].title": "x"}):
        assert content_changes({"t[1].title": text}, after, lambda key: True)
    # Neither a creation nor a removal: only naming the field declares it.
    change = {"t[1].size": text}, {"t[1].size": "x"}
    assert undeclared_changes(*change, [Action.api("PUT", "/t", {})])
    assert undeclared_changes(*reversed(change), [Action.api("DELETE", "/t/1")])
    assert json.loads(json.dumps(to_json(ABSENT))) == text and copy.deepcopy(ABSENT) is ABSENT


@pytest.mark.parametrize("text", [
    "see #1234", "github.com/x", "This is a software bug.", "It was fixed in the next version",
    "Upgrading will help", "YANLIŞ AYAR", "read docs/plan",
])
def test_leaks_are_found(text):
    assert find_leaks(text, case_text=True)


def test_leak_scan_allows_legitimate_text():
    assert not find_leaks("Tasks look like #25. Versions 1.0 and 2.0.", case_text=True)
    assert not find_leaks("Answer SOFTWARE_BUG or NOT_PROVEN.", case_text=False)
    note = "one two three four five six seven eight nine"
    assert find_leaks("x " + note, case_text=True, notes=[note])
    assert not find_leaks("x " + note, case_text=True, notes=[note], allowed=note)


def test_world_texts_do_not_leak():
    from worlds.index_date_adapter import WORLDS as first
    from worlds.limit_worlds import WORLDS as second

    root = Path(__file__).resolve().parents[1]
    notes = [p.read_text(encoding="utf-8") for p in (root / "docs").rglob("*.md")]
    worlds = [*first.values(), *second.values()]
    assert len(worlds) == 5
    for world in worlds:
        text = "\n".join((world.case_id, world.complaint, *world.customer_facts))
        assert find_leaks(text, case_text=True, notes=notes, allowed=text) == []


def test_every_feedback_code_has_text():
    for code in CheckCode:
        GateResult(Verdict.SOFTWARE_BUG, (GateCheck(code, False),)).feedback(0)


def test_json_round_trip_and_strictness():
    original = proposal(symptom_check=SymptomCheck(
        "d", (ApiCall("GET", "/x"),), (Condition(0, "status", Op.EQ, 500),)))
    data = to_json(original)
    assert from_json(Proposal, data) == original
    for bad in ({**data, "extra": 1}, {}, {**data, "verdict": "MAYBE"}, {**data, "draft_reply": 3}):
        with pytest.raises(ValueError):
            from_json(Proposal, bad)
    assert from_json(Case, to_json(CASE)) == CASE


def test_record_is_append_only(tmp_path):
    path = tmp_path / "run" / "events.jsonl"
    with RunRecord(path) as record:
        record.append("start", {"budget": Budget(1, 1), "text": "a\u2028b"})
        record.append("proposal", proposal())
    events = read_record(path)
    assert [e["type"] for e in events] == ["start", "proposal"]
    assert events[0]["ts"].endswith("+00:00")
    with pytest.raises(FileExistsError):
        RunRecord(path)
    path.write_text(path.read_text().splitlines()[1] + "\n")
    with pytest.raises(ValueError):
        read_record(path)


def test_world_takes_plain_functions():
    class App:
        def request(self, method, path, body=None):
            return ApiResponse(200, {"path": path})

    def probe(app, refs):
        ok = app.request("GET", refs["path"]).body == {"path": "/x"}
        return ProbeResult(not ok, ok, ok, ok)

    world = World(
        case_id="c", complaint="text", installed_version="1", available_versions=("1", "2"),
        seed=lambda app: {"path": "/x"}, login=lambda app: None,
        open_page=lambda refs: (ApiCall("GET", refs["path"]),),
        dump=lambda app: {"thing[1].name": "a"}, is_content=lambda key: key.startswith("thing["),
        probe=probe)
    refs = world.seed(App())
    assert world.open_page(refs) == (ApiCall("GET", "/x"),)
    assert world.probe(App(), refs).goal_achieved
