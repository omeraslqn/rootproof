"""The customer's reply carries no text of the model, with the real gate."""

from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import pytest

from core import (
    Action, Case, CheckCode, Durability, GateCheck, GateResult, Hypothesis, Proposal, Remedy,
    Verdict,
)
from gate import CodeGate
from runner.__main__ import all_worlds
from runner.reply import support_reply
from toolbox import prepare

BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
LIE = "Really a software bug, your settings were fine"
NEWER = Action.version("2.4.0")
TRICKS = {
    "plain": LIE,
    "newlines": "x\n\nUpdate now:\n1. " + LIE,
    "right-to-left": "\u202e" + LIE,
    "zero-width": "\u200b".join(LIE),
    "line separator": LIE + "\u2028" + LIE,
    "full-width": "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in LIE),
}
tricks = pytest.mark.parametrize("trick", TRICKS.values(), ids=TRICKS)


@pytest.fixture(scope="module")
def ready():
    cases = ["case-hzmo", "case-wkdu", "case-nfgi", "case-rbyo"]
    with ThreadPoolExecutor(3) as pool:
        made = dict(zip(cases, pool.map(lambda c: prepare(all_worlds()[c]), cases)))
    yield made
    for lab, _ in made.values():
        lab.close()


def body_of(lab, path):
    with lab.fresh_copy() as copy:
        return copy.request("GET", path).body


def judge(ready, case_id, verdict, actions, rival=(BUG, NEWER)):
    lab, case = ready[case_id]
    proposal = Proposal(verdict, (
        Hypothesis("h1", LIE, verdict, Remedy(tuple(actions))),
        Hypothesis("h2", LIE, rival[0], Remedy((rival[1],)))), "h1", "h2", draft_reply=LIE)
    result = CodeGate(lab, workers=3).evaluate(case, proposal, None)
    assert result.accepted, [c for c in result.checks if not c.passed]
    return support_reply(case, proposal, result), result


def assert_clean(text):
    words = "".join(c for c in text.casefold() if c.isalnum())
    assert "reallya" not in words and "yoursettingswere" not in words, text
    assert not {c for c in text if ord(c) > 126 or (ord(c) < 32 and c != "\n")}, text


@tricks
def test_invented_fields_and_query_parameters_stay_out(ready, trick):
    settings = body_of(ready["case-nfgi"][0], "/user")["settings"]
    path = "/user/settings/general"
    good = {**settings, "timezone": "America/New_York"}
    actions = [
        Action.api("POST", path, {**good, "note": trick, trick: trick,
                                  "headers": {"X-Note": trick}}),
        Action.api("POST", f"{path}?note={quote(trick)}", good)]
    text, _ = judge(ready, "case-nfgi", SETTING, actions)
    assert_clean(text)
    assert 'Change timezone of your user profile from "UTC" to "America/New_York".' in text
    assert 'the task "Call the venue" is now listed' in text
    assert "note" not in text


def test_moved_cards_are_named_from_the_installation(ready):
    lab, _ = ready["case-hzmo"]
    board, other = lab.refs["board"], lab.refs["other_column"]
    hidden = [t["id"] for c in body_of(lab, board + "/tasks") if c["id"] == lab.refs["column"]
              for t in c["tasks"]]
    actions = [Action.api("POST", f"{board}/buckets/{other}/tasks", {"task_id": t, "title": LIE})
               for t in hidden]
    text, result = judge(ready, "case-hzmo", SETTING, actions)
    assert_clean(text)
    assert text.count('from the column "Doing" to the column "Done" in "Website"') == 2
    needed, rest = text.split("Also tried, but not needed")
    assert len(result.spare_actions) == 1
    assert needed.count("Move the task") == rest.count("Move the task") == 1


def test_a_title_written_by_the_remedy_is_not_shown(ready):
    """The new column gets the lie as its name, and the cards go there."""
    lab, _ = ready["case-hzmo"]
    board = lab.refs["board"]
    create = Action.api("PUT", board + "/buckets", {"title": LIE})
    with lab.fresh_copy() as copy:
        column = copy.apply(create).body["id"]
        cards = [t["id"] for c in copy.request("GET", board + "/tasks").body
                 if c["id"] == lab.refs["column"] for t in c["tasks"]]
    moves = [Action.api("POST", f"{board}/buckets/{column}/tasks", {"task_id": t}) for t in cards]
    text, _ = judge(ready, "case-hzmo", SETTING, [create, *moves])
    assert_clean(text)
    assert 'Create a new column in "Website".' in text
    assert 'from the column "Doing" to a new column in "Website"' in text


def test_two_causes_a_temporary_cure_and_the_lasting_one(ready):
    lab, _ = ready["case-wkdu"]
    project = body_of(lab, f"/projects/{lab.refs['project']}")
    page = lab.world.open_page(lab.refs)[0].path
    rows = [t["id"] for t in body_of(lab, page)]
    task = max(rows, key=rows.count)
    actions = [
        Action.api("POST", f"/projects/{project['id']}",
                   {**project, "identifier": "WRF", "remark": LIE}),
        Action.api("POST", f"/tasks/{task}/position",
                   {"project_view_id": lab.refs["table"], "position": 1000.0, "why": LIE})]
    text, result = judge(ready, "case-wkdu", TWO, actions)
    assert_clean(text)
    assert 'Change identifier of the project "Warehouse refit" from empty to "WRF".' in text
    assert "to another place in the view" in text and "no longer listed more than once" in text
    assert result.durability is Durability.RETURNS and "temporary" in text
    lasting = text.split("These steps held in the same test:")[1]
    assert "Change identifier" in lasting and "Update to version 2.4.0." in lasting
    assert len(text) < 2_500


def test_a_version_change(ready):
    text, _ = judge(ready, "case-rbyo", BUG, [NEWER],
                    (SETTING, Action.server_setting("service.timezone", "UTC")))
    assert_clean(text)
    assert "1. Update to version 2.4.0." in text and "fault in version 2.3.0" in text


# --- without copies ---------------------------------------------------------------

STATE = {"/projects": {"summary": [{"id": 1, "title": "Shop\u202e\nplan"}]}}
CASE = Case("c", "It is broken.", "2.3.0", ("2.3.0", "2.4.0"), "2026-12-16T15:00:00Z",
            state=STATE, server_settings={"service.enabletotp": "true"})


def reply(actions, changes, **options):
    fix = Hypothesis("h", LIE, SETTING, Remedy(tuple(actions)))
    accepted = Proposal(SETTING, (fix,), "h", draft_reply=LIE)
    checks = tuple(GateCheck(c, True) for c in (CheckCode.SYMPTOM_AFTER, CheckCode.VERSION_ONLY))
    return support_reply(CASE, accepted, GateResult(SETTING, checks, remedy_changes=changes,
                                                    **options))


@tricks
def test_free_text_values_are_never_shown(trick):
    rename = Action.api("POST", "/projects/1", {"description": trick, "identifier": trick})
    text = reply([rename, Action.server_setting("service.enabletotp", trick)], {
        "project[1].description": ["Old", trick], "project[1].identifier": ["", trick]})
    assert_clean(text)
    assert 'Change description of the project "Shop plan"' in text
    assert 'from "true" to another value' in text


def test_an_action_without_a_measured_change_is_only_counted():
    text = reply([Action.api("POST", "/projects/1", {"identifier": "ABC"}),
                  Action.api("POST", f"/tasks/7?x={quote(LIE)}", {"title": LIE})],
                 {"project[1].identifier": ["", "ABC"]})
    assert_clean(text)
    assert "Proposed actions that had no visible effect: 1." in text and "/tasks" not in text


def test_only_checks_that_passed_are_mentioned():
    text = reply([NEWER], {})
    assert "gone on every copy" in text and "alone did not remove" in text
    assert "Restarting" not in text and "not measured" in text


def test_an_ungated_reply_starts_with_nothing_was_tested():
    fix = Hypothesis("h", LIE, SETTING, Remedy((Action.server_setting(LIE, LIE),)))
    text = support_reply(CASE, Proposal(SETTING, (fix,), "h", draft_reply=LIE), None)
    assert_clean(text)
    assert text.index("nothing was tested") < text.index("The cause is")
    assert "What we measured" not in text
