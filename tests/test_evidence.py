"""A check has to be able to say present and absent, and a refutation belongs to
the check it was measured with. No copy runs here; the application is invented."""

import random
from dataclasses import replace

import pytest

from arm_support.fake_toolbox import FakeToolbox, demo_case
from core import (
    Action, ActionKind, ApiCall, ApiResponse, CheckCode, Condition, Hypothesis, HypothesisStatus,
    Op, Prediction, Proposal, Remedy, SymptomCheck, Verdict, symptom_present,
)
from toolbox.evidence import (
    CANNOT_CLEAR, NEVER_ABSENT, NEVER_PRESENT, ONLY_ECHO, check_key, decided_part, echoed,
)
from toolbox.parsing import unreadable, unreadable_in_state

OPEN, SUPPORTED, REFUTED = HypothesisStatus.OPEN, HypothesisStatus.SUPPORTED, HypothesisStatus.REFUTED
SET, NEW = Action.api("POST", "/lamp", {"on": True}), Action.version("1.1.0")
CONFIG = Hypothesis("c", "the lamp is off", Verdict.MISCONFIGURATION, Remedy((SET,)))
BUG = Hypothesis("b", "a defect", Verdict.SOFTWARE_BUG, Remedy((NEW,)))
PROPOSAL = Proposal(Verdict.MISCONFIGURATION, (CONFIG, BUG), "c", "b")
OTHER = Action.server_setting("service.example", "false")


def check(op, value, path="body.0.lit", request="/lamps", text="dark"):
    return SymptomCheck(text, (ApiCall("GET", request),), (Condition(0, path, op, value),))


DARK = check(Op.EQ, False)                    # notices the cure
BLIND = check(Op.EQ, "lamp", "body.0.name")   # says present whatever happens
STRICT = check(Op.LT, 9, "body.0.level")      # only the server setting makes it say absent


def lamps(call, actions):
    """The API action lights the lamp. The version does nothing."""
    on = any(a.kind is ActionKind.API for a in actions)
    high = any(a.kind is ActionKind.SERVER_SETTING for a in actions)
    return ApiResponse(200, [{"name": "lamp", "lit": on or "all" in call.path,
                              "level": 10 if high else 5 * on}])


def box():
    return FakeToolbox(demo_case(), respond=lamps)


def expect(**kw):
    return tuple(Prediction(k, v) for k, v in kw.items())


def cure(tools):
    return tools.try_actions((SET,), (), expect(c=False))


def upgrade(tools):
    return tools.try_version_or_restart(NEW, (), (), expect(c=True, b=False))


# --- checks that can say only one thing ----------------------------------------------------

def test_results_wait_until_the_check_has_said_absent_and_then_all_count():
    tools = box()
    assert tools.check_symptom(DARK, (CONFIG, BUG)).check_note == NEVER_ABSENT
    held = upgrade(tools)
    assert held.hypothesis_status == {"c": OPEN, "b": OPEN} and held.check_note == NEVER_ABSENT
    done = cure(tools)
    assert done.hypothesis_status == {"c": SUPPORTED, "b": REFUTED} and done.check_note == ""
    assert tools.propose_verdict(PROPOSAL).accepted


def test_a_blind_check_refutes_nothing_and_supports_nothing():
    tools = box()
    tools.check_symptom(BLIND, (CONFIG, BUG))
    upgrade(tools)
    result = cure(tools)
    assert result.symptom_present and result.hypothesis_status == {"c": OPEN, "b": OPEN}
    assert tools.propose_verdict(PROPOSAL).failed == (CheckCode.HYPOTHESIS,)
    assert "no result that counts" in tools.ledger.problems(PROPOSAL)[0]


def test_a_check_that_never_said_present_supports_nothing():
    tools = box()
    assert not tools.check_symptom(check(Op.EQ, True), (CONFIG, BUG)).symptom_present
    result = tools.try_version_or_restart(NEW, (), (), expect(b=False))
    assert result.hypothesis_status["b"] is OPEN and result.check_note == NEVER_PRESENT


def test_the_same_conditions_on_another_query_show_the_other_answer():
    """The page sends another query once a setting is right; see `CheckedLedger`."""
    tools = box()
    tools.check_symptom(DARK, (CONFIG, BUG))
    result = tools.check_symptom(check(Op.EQ, False, request="/lamps?show=all"))
    assert result.symptom_present is False and result.check_note == CANNOT_CLEAR
    assert cure(tools).hypothesis_status["c"] is SUPPORTED


# --- a refutation belongs to its check ------------------------------------------------------

def refuted_by_strict():
    tools = box()
    tools.check_symptom(STRICT, (CONFIG, BUG))
    cure(tools)
    result = tools.try_actions((OTHER,))  # shows that the check can say absent
    assert result.hypothesis_status == {"c": REFUTED, "b": OPEN}
    return tools


def test_a_refutation_holds_as_long_as_the_check_stays():
    tools = refuted_by_strict()
    again = Hypothesis("c2", "other words", CONFIG.implies, CONFIG.remedy)
    same = check(Op.LT, 9, "body.0.level", text="reworded")
    assert tools.check_symptom(same, (again,)).hypothesis_status["c2"] is REFUTED
    assert check_key(same) == check_key(STRICT) != check_key(DARK)
    assert "chosen hypothesis was refuted" in tools.ledger.problems(PROPOSAL)[0]


def test_a_new_check_asks_for_the_same_experiment_again():
    tools = refuted_by_strict()
    changed = tools.check_symptom(DARK)
    assert changed.hypothesis_status["c"] is OPEN and changed.to_test_again == {"c": ["e2"]}
    assert "chosen hypothesis" in tools.ledger.problems(PROPOSAL)[0]
    spent = tools.budget.experiments
    result = cure(tools)
    assert result.hypothesis_status["c"] is SUPPORTED and result.to_test_again == {}
    assert tools.budget.experiments == spent + 1


def test_a_support_from_another_experiment_does_not_clear_the_miss():
    tools = refuted_by_strict()
    tools.check_symptom(DARK)
    tools.try_actions((Action.api("POST", "/other", {"on": 1}),), (), expect(c=False))
    result = upgrade(tools)
    assert result.hypothesis_status["c"] is OPEN and result.to_test_again["c"] == ["e2"]
    assert "repeat e2" in tools.ledger.problems(PROPOSAL)[0]


def test_an_equivalent_check_refutes_again():
    tools = refuted_by_strict()
    tools.check_symptom(SymptomCheck("dark", (ApiCall("GET", "/lamps"),) * 2,
                                     (Condition(1, "body.0.level", Op.LT, 9),)))
    cure(tools)
    assert tools.try_actions((OTHER,)).hypothesis_status["c"] is REFUTED


def test_going_back_to_an_older_check_does_not_bring_its_support_back():
    tools = box()
    tools.check_symptom(DARK, (CONFIG, BUG))
    assert cure(tools).hypothesis_status["c"] is SUPPORTED
    tools.check_symptom(STRICT)
    cure(tools)  # goes against it
    back = tools.check_symptom(DARK)
    assert back.hypothesis_status["c"] is OPEN and back.to_test_again == {"c": ["e4"]}
    assert tools.propose_verdict(PROPOSAL).failed == (CheckCode.HYPOTHESIS,)


def test_a_check_that_does_not_find_the_symptom_cannot_clear_a_refutation():
    tools = box()
    tools.check_symptom(DARK, (CONFIG, BUG))
    cure(tools)
    assert upgrade(tools).hypothesis_status["b"] is REFUTED
    tools.check_symptom(check(Op.EQ, False, request="/lamps?show=all"))  # absent by itself
    result = upgrade(tools)
    assert result.symptom_present is False
    assert result.hypothesis_status["b"] is OPEN and result.to_test_again["b"] == ["e3"]


# --- comparisons that give the same answer whatever the values are ---------------------------

ROWS = [{"id": 1, "name": "a", "tags": [{"name": "x"}], "gone": None}]


@pytest.mark.parametrize("path, op, value", [
    ("body", Op.NOT_CONTAINS, "a"), ("body", Op.CONTAINS, "a"), ("body.*.tags.*.name", Op.CONTAINS, "x"),
    ("body.*.id", Op.CONTAINS, "1"), ("body.*.name", Op.EQ, "a"), ("body.0", Op.NE, "a"),
    ("body.0.id", Op.EQ, "1"), ("body", Op.LEN_EQ, "1"), ("status", Op.NE, "200")])
def test_a_comparison_of_different_kinds_is_refused(path, op, value):
    asked = check(op, value, path)
    early = unreadable_in_state(asked, {"/lamps": ROWS})
    late = unreadable(asked, [ApiResponse(200, ROWS)])
    assert early == late and late.startswith("present_when[0]: ") and "allowed" in late
    tools = FakeToolbox(demo_case(), respond=lambda call, actions: ApiResponse(200, ROWS))
    assert tools.check_symptom(asked).symptom_present is None


@pytest.mark.parametrize("path, op, value", [
    ("body.*.name", Op.NOT_CONTAINS, "a"), ("body.*.id", Op.CONTAINS, 1), ("body", Op.CONTAINS, ROWS[0]),
    ("body.0.name", Op.CONTAINS, "a"), ("body.0.gone", Op.NE, "a"), ("body.*.gone", Op.CONTAINS, "a"),
    ("body.*.name", Op.NE, ["a"]), ("body", Op.LEN_EQ, 1), ("body.0.id", Op.LT, 2),
    ("body.0.id", Op.EQ, None), ("status", Op.EQ, 200)])
def test_a_comparison_that_can_go_both_ways_is_not(path, op, value):
    asked = check(op, value, path)
    assert unreadable_in_state(asked, {"/lamps": ROWS}) is None
    assert unreadable(asked, [ApiResponse(200, ROWS)]) is None


def test_an_empty_list_says_nothing_about_its_entries():
    asked = check(Op.NOT_CONTAINS, "a", "body")
    for body in ([], None):
        assert unreadable(asked, [ApiResponse(200, body)]) is None


# --- a refutation cannot be talked away ------------------------------------------------------

SAME_CHECKS = {
    "a condition that is always true": SymptomCheck("dark", DARK.steps, (
        *DARK.present_when, Condition(0, "status", Op.EQ, 200))),
    "a query without effect": check(Op.EQ, False, request="/lamps?x=1"),
    "an extra step": SymptomCheck("dark", (*DARK.steps, ApiCall("GET", "/user")), DARK.present_when),
    "the opposite operator": check(Op.NE, True),
}
CLAIM = Proposal(Verdict.SOFTWARE_BUG, (CONFIG, BUG), "b", "c")


def refuted_bug():
    tools = box()
    tools.check_symptom(DARK, (CONFIG, BUG))
    cure(tools)
    assert upgrade(tools).hypothesis_status["b"] is REFUTED
    return tools


@pytest.mark.parametrize("name", SAME_CHECKS)
@pytest.mark.parametrize("prediction", [{"b": True}, {}, {"b": False}])
@pytest.mark.parametrize("unlock_first", [True, False])
def test_no_repeat_under_a_reworded_check_clears_a_real_refutation(name, prediction, unlock_first):
    """The audit's attack: change nothing in the check, repeat the experiment and
    predict the failure already seen."""
    tools = refuted_bug()
    tools.check_symptom(SAME_CHECKS[name])
    steps = [lambda: tools.try_actions((SET,)),
             lambda: tools.try_version_or_restart(NEW, (), (), expect(**prediction))]
    for step in steps if unlock_first else reversed(steps):
        result = step()
    assert result.hypothesis_status["b"] is REFUTED
    assert "chosen hypothesis was refuted" in tools.ledger.problems(CLAIM)[0]


def test_a_flipped_prediction_does_not_clear_another_experiment():
    """The miss was not in its own remedy, so only the prediction itself counts."""
    tools = box()
    tools.check_symptom(DARK, (CONFIG, BUG))
    cure(tools)
    tools.try_actions((OTHER,), (), expect(c=False))  # it stays: a miss for c
    tools.check_symptom(SAME_CHECKS["a query without effect"])
    cure(tools)
    result = tools.try_actions((OTHER,), (), expect(c=True))
    assert result.hypothesis_status["c"] is OPEN and result.to_test_again["c"] == ["e3"]
    assert "repeat e3" in tools.ledger.problems(PROPOSAL)[0]


@pytest.mark.parametrize("expected", [True, None])
def test_the_failure_of_its_own_remedy_counts_whatever_was_predicted(expected):
    tools = box()
    tools.check_symptom(DARK, (CONFIG, BUG))
    cure(tools)
    result = tools.try_version_or_restart(
        NEW, (), (), expect(b=expected) if expected is not None else ())
    assert result.hypothesis_status["b"] is REFUTED
    late = Hypothesis("late", "the same remedy, another verdict", Verdict.TWO_CAUSES, BUG.remedy)
    assert tools.try_actions((OTHER,), (late,), expect(late=True)).hypothesis_status["late"] is REFUTED


def test_the_final_check_must_have_seen_the_remedy_work():
    tools = box()
    tools.check_symptom(DARK, (CONFIG, BUG))
    tools.try_actions((OTHER,), (), expect(b=True))
    tools.try_actions((SET,))
    tools.check_symptom(SAME_CHECKS["an extra step"])
    tools.try_actions((SET, OTHER), (), expect(c=False))  # more than its remedy
    result = tools.try_version_or_restart(NEW, (), (), expect(c=True))
    assert result.hypothesis_status["c"] is SUPPORTED
    assert "exactly the remedy" in tools.ledger.problems(PROPOSAL)[0]
    tools.try_actions((SET,))
    assert tools.ledger.problems(PROPOSAL) == ()


def test_random_sequences_never_leave_a_refuted_explanation_standing():
    """Whatever was reworded, repeated or predicted before: what can be proposed was
    seen to work with the last check, and in this fixed application it does work."""
    checks = [DARK, STRICT, BLIND, *SAME_CHECKS.values(), check(Op.EQ, False, request="/lamps?show=all")]
    bundles = [(SET,), (NEW,), (OTHER,), (SET, NEW), (OTHER, NEW)]
    explanations = [CONFIG, BUG, Hypothesis("o", "x", Verdict.MISCONFIGURATION, Remedy((OTHER,))),
                    Hypothesis("w", "y", Verdict.TWO_CAUSES, Remedy((SET, NEW)))]
    stood = 0
    for seed in range(1500):
        rng = random.Random(seed)
        tools = FakeToolbox(demo_case(), respond=lamps, experiments=14)
        last = rng.choice(checks)
        tools.check_symptom(last, tuple(explanations))
        for _ in range(13):
            if rng.random() < 0.3:
                last = rng.choice(checks)
                tools.check_symptom(last)
                continue
            actions = rng.choice(bundles)
            guesses = expect(**{h.id: rng.random() < 0.5 for h in explanations if rng.random() < 0.6})
            if NEW in actions:
                tools.try_version_or_restart(NEW, actions[:-1], (), guesses)
            else:
                tools.try_actions(actions, (), guesses)
        for one in explanations:
            rival = next(h for h in explanations if h.implies is not one.implies)
            found = tools.ledger.problems(Proposal(one.implies, (one, rival), one.id, rival.id))
            if not any("chosen" in p for p in found):
                stood += 1
                after = [lamps(s, one.remedy.actions) for s in last.steps]
                assert not symptom_present(last, after), (seed, one.id)
    assert stood > 20  # the test does reach explanations that stand


# --- blind and honest checks -----------------------------------------------------------------

def test_a_blind_check_stays_blind_when_another_query_finds_nothing():
    def rows(call, actions):
        return ApiResponse(200, [] if "page=9" in call.path else [{"name": "lamp"}])

    tools = FakeToolbox(demo_case(), respond=rows)
    blind = check(Op.CONTAINS, "lamp", "body.*.name")
    tools.check_symptom(blind, (CONFIG, BUG))
    tools.try_version_or_restart(NEW, (), (), expect(c=True))
    tools.check_symptom(check(Op.CONTAINS, "lamp", "body.*.name", request="/lamps?page=9"))
    result = tools.check_symptom(blind)
    assert result.hypothesis_status["c"] is OPEN and result.check_note == NEVER_ABSENT


ERROR = {"code": 4, "message": "no"}


@pytest.mark.parametrize("path, op, value, sick, well", [
    ("body", Op.EQ, ERROR, ERROR, ROWS), ("body", Op.CONTAINS, "message", ERROR, ROWS),
    ("body.v", Op.EQ, "none", {"v": "none"}, {"v": 3}), ("body", Op.EQ, [], [], {"id": 1})])
def test_a_cure_may_change_the_kind_of_the_answer(path, op, value, sick, well):
    tools = FakeToolbox(demo_case(), respond=lambda call, actions: ApiResponse(
        200, well if SET in actions else sick))
    assert tools.check_symptom(check(op, value, path), (CONFIG, BUG)).symptom_present is True
    result = cure(tools)
    assert result.symptom_present is False and result.hypothesis_status["c"] is SUPPORTED


def test_an_error_after_a_change_is_no_cure():
    tools = FakeToolbox(demo_case(), respond=lambda call, actions: ApiResponse(
        *((500, ERROR) if actions and call.method == "GET" else (200, ["dark"]))))
    tools.check_symptom(check(Op.EQ, ["dark"], "body"), (CONFIG, BUG))
    assert cure(tools).symptom_present is None


# --- the order of the steps ------------------------------------------------------------------

PLUG = Action.api("POST", "/plug", {"in": True})
RIGHT = Hypothesis("right", "plug, then switch", Verdict.MISCONFIGURATION, Remedy((PLUG, SET)))
WRONG = Hypothesis("wrong", "switch, then plug", Verdict.MISCONFIGURATION, Remedy((SET, PLUG)))


def ordered_lamp(call, actions):
    calls = [a for a in actions if a.kind is ActionKind.API]
    lit = SET in calls and PLUG in calls and calls.index(PLUG) < calls.index(SET)
    return ApiResponse(200, [{"name": "lamp", "lit": lit, "level": 0}])


@pytest.mark.parametrize("guess", [{"wrong": False}, {}])
def test_the_wrong_order_does_not_lock_the_right_one(guess):
    tools = FakeToolbox(demo_case(), respond=ordered_lamp)
    tools.check_symptom(DARK, (WRONG, BUG))
    tools.try_actions((SET, PLUG), (), expect(**guess))
    result = tools.try_actions((PLUG, SET), (RIGHT,), expect(right=False))
    assert result.hypothesis_status == {"wrong": REFUTED, "b": OPEN, "right": SUPPORTED}
    upgrade_ = tools.try_version_or_restart(NEW, (), (), expect(b=False))
    assert upgrade_.hypothesis_status["right"] is SUPPORTED
    claim = Proposal(Verdict.MISCONFIGURATION, (RIGHT, BUG), "right", "b")
    assert tools.ledger.problems(claim) == ()
    turned = Proposal(Verdict.MISCONFIGURATION, (WRONG, BUG), "wrong", "b")
    assert "chosen hypothesis was refuted" in tools.ledger.problems(turned)[0]


def test_turning_the_steps_round_does_not_save_a_refuted_remedy():
    """The other order has to be seen to work itself, and a miss in any other
    experiment still counts for both."""
    turn = Hypothesis("turn", "y", Verdict.MISCONFIGURATION, RIGHT.remedy)
    claim = Proposal(Verdict.MISCONFIGURATION, (turn, BUG), "turn", "b")
    tools = FakeToolbox(demo_case(), respond=lambda call, actions: ApiResponse(
        200, [{"name": "lamp", "lit": OTHER in actions, "level": 0}]))
    tools.check_symptom(DARK, (WRONG, BUG))
    tools.try_actions((OTHER,), (), expect(b=True))
    tools.try_actions((SET, PLUG), (), expect(wrong=False))
    tools.try_actions((OTHER,), (turn,), expect(turn=False))
    assert "exactly the remedy" in tools.ledger.problems(claim)[0]
    result = tools.try_actions((PLUG, SET), (), expect(turn=True))
    assert result.hypothesis_status["turn"] is REFUTED
    tools = FakeToolbox(demo_case(), respond=ordered_lamp)
    tools.check_symptom(DARK, (WRONG, BUG))
    tools.try_actions((SET,), (), expect(wrong=False))  # a miss in another experiment
    result = tools.try_actions((PLUG, SET), (RIGHT,), expect(right=False))
    assert result.hypothesis_status == {"wrong": REFUTED, "b": OPEN, "right": REFUTED}


def test_a_version_step_is_run_last_wherever_the_remedy_names_it():
    both = Hypothesis("w", "x", Verdict.TWO_CAUSES, Remedy((NEW, SET)))
    tools = box()
    tools.check_symptom(DARK, (both, CONFIG))
    result = tools.try_version_or_restart(NEW, (SET,), (), expect(w=False))
    assert result.hypothesis_status["w"] is SUPPORTED
    assert not any("chosen" in p for p in tools.ledger.problems(
        Proposal(Verdict.TWO_CAUSES, (both, CONFIG), "w", "c")))


# --- a check that only reads back what an action wrote -----------------------------------------
#
# An invented fan is too loud. The new version repairs it. Its "speed" is a setting that
# anybody can write; "noise" is what the customer hears, and the page does not show it.

SLOW = Action.api("POST", "/fan", {"speed": 0, "name": "fan"})
OIL = Action.api("POST", "/oil", {"drops": 3})
SLOWER = Hypothesis("s", "too fast", Verdict.MISCONFIGURATION, Remedy((SLOW,)))
DEFECT = Hypothesis("d", "a defect", Verdict.SOFTWARE_BUG, Remedy((NEW,)))
OILED = Hypothesis("o", "dry", Verdict.MISCONFIGURATION, Remedy((OIL,)))
WEAK = check(Op.GT, 0, "body.speed", request="/fan")
TRUE = check(Op.GT, 5, "body.noise", request="/noise")


def fan(call, actions):
    speed = 0 if SLOW in actions else 2
    if call.path == "/noise":
        return ApiResponse(200, {"noise": 1 if NEW in actions or speed == 0 else 9})
    return ApiResponse(200, {"speed": speed, "name": "fan", "drops": 3 if OIL in actions else 0})


def fan_changes(actions):
    return ([{"field": "fan[1].speed", "before": 2, "after": 0}] if SLOW in actions else []) + (
        [{"field": "fan[1].drops", "before": 0, "after": 3}] if OIL in actions else [])


def fan_box(**kw):
    return FakeToolbox(demo_case(), respond=fan, changes=fan_changes, **kw)


def stands(one, rival):
    return Proposal(one.implies, (one, rival), one.id, rival.id)


def test_an_echo_refutes_nothing_and_the_right_explanation_can_still_be_shown():
    tools = fan_box()
    tools.check_symptom(WEAK, (SLOWER, DEFECT))
    tools.try_version_or_restart(NEW, (), (), expect(d=False, s=True))
    result = tools.try_actions((SLOW,), (), expect(s=False))
    assert result.symptom_present is False and result.check_note == ONLY_ECHO
    assert result.hypothesis_status == {"s": SUPPORTED, "d": OPEN}
    problems = tools.ledger.problems(stands(DEFECT, SLOWER))  # still not to be proposed
    assert "inconclusive" in problems[0]
    assert tools.check_symptom(TRUE).to_test_again == {"d": ["e2"]}
    result = tools.try_version_or_restart(NEW, (), (), expect(d=False))
    assert result.hypothesis_status["d"] is SUPPORTED and result.check_note == ""
    assert tools.ledger.problems(stands(DEFECT, SLOWER)) == ()


def test_a_check_that_follows_more_than_the_written_value_refutes():
    """The same field in the action, but the check reads its effect."""
    tools = fan_box()
    tools.check_symptom(TRUE, (SLOWER, OILED))
    tools.try_actions((OIL,), (), expect(o=False))
    result = tools.try_actions((SLOW,), (), expect(s=False))
    assert result.check_note == "" and result.hypothesis_status == {"s": SUPPORTED, "o": REFUTED}


def test_a_later_proof_makes_the_waiting_results_count():
    both = SymptomCheck("x", (*WEAK.steps, *TRUE.steps), (
        *WEAK.present_when, Condition(1, "body.noise", Op.GT, 5)))
    tools = fan_box()
    tools.check_symptom(both, (SLOWER, DEFECT, OILED))
    assert tools.try_actions((OIL,), (), expect(o=False)).hypothesis_status["o"] is OPEN
    result = tools.try_version_or_restart(NEW, (), (), expect(d=False))
    assert result.hypothesis_status["o"] is REFUTED and result.check_note == ""


def test_a_weak_check_is_no_way_out_of_a_real_refutation():
    """The setting was tried and shown not to help with a check that can tell. Reading
    the setting back afterwards does not clear that."""
    def loud(call, actions):
        reply = fan(call, actions)
        return ApiResponse(200, {"noise": 1 if NEW in actions else 9}) if call.path == "/noise" else reply

    tools = FakeToolbox(demo_case(), respond=loud, changes=fan_changes)
    tools.check_symptom(TRUE, (SLOWER, DEFECT))
    tools.try_actions((SLOW,), (), expect(s=False))
    assert tools.try_version_or_restart(NEW, (), (), expect(d=False)).hypothesis_status == {
        "s": REFUTED, "d": SUPPORTED}
    tools.check_symptom(WEAK)
    result = tools.try_actions((SLOW,), (), expect(s=False))
    assert result.symptom_present is False and result.hypothesis_status["s"] is OPEN
    assert result.to_test_again["s"] == ["e2"]
    assert any("chosen" in p for p in tools.ledger.problems(stands(SLOWER, DEFECT)))


def test_a_complaint_about_the_written_value_itself_can_be_solved():
    tools = fan_box()
    tools.check_symptom(WEAK, (SLOWER, DEFECT))
    tools.try_actions((SLOW,), (), expect(s=False))
    tools.try_version_or_restart(NEW, (), (), expect(s=True, d=False))
    assert tools.ledger.problems(stands(SLOWER, DEFECT)) == ()


@pytest.mark.parametrize("path, op, value, body, change, answer, echo", [
    ("body.limit", Op.GT, 0, {"limit": 0}, ("box[1].limit", 2, 0), {"limit": 0}, True),
    ("body.*.name", Op.NOT_CONTAINS, "a", {"name": "a"}, ("box[9].name", "<absent>", "a"),
     [{"name": "b"}, {"name": "a"}], True),
    ("body.set.mode", Op.EQ, "x", {"set": {"mode": "y", "k": 1}},
     ("box[1].set", {"mode": "x", "k": 1}, {"mode": "y", "k": 1}), {"set": {"mode": "y", "k": 1}}, True),
    # The object was sent complete: its name was written, but not changed.
    ("body.*.name", Op.NOT_CONTAINS, "a", {"name": "a", "day": 2}, ("box[1].day", 1, 2),
     [{"name": "a", "day": 2}], False),
    # The value read is made from the written one, or is another field.
    ("body.*.label", Op.CONTAINS, "#1", {"label": "AB"}, ("box[1].label", "", "AB"),
     [{"label": "AB-1"}], False),
    ("body.count", Op.GT, 0, {"limit": 0}, ("box[1].limit", 2, 0), {"count": 0}, False),
    # It changed, but the server did that, not the action.
    ("body.state", Op.EQ, "on", {"limit": 0}, ("box[1].state", "on", "off"), {"state": "off"}, False)])
def test_what_an_echo_is(path, op, value, body, change, answer, echo):
    changes = [dict(zip(("field", "before", "after"), change))]
    responses = [ApiResponse(200, answer)]
    asked = check(op, value, path)
    assert not symptom_present(asked, responses)
    assert echoed(asked, responses, (Action.api("POST", "/box", body),), changes) is echo


def test_writing_the_same_value_elsewhere_does_not_hide_an_echo():
    changes = [{"field": f"box[{i}].limit", "before": old, "after": 1} for i, old in ((1, 5), (2, 0))]
    actions = tuple(Action.api("POST", f"/box/{i}", {"limit": 1}) for i in (1, 2))
    asked = check(Op.GT, 2, "body.limit")
    for order in (changes, changes[::-1]):
        assert echoed(asked, [ApiResponse(200, {"limit": 1})], actions, order)


def test_the_echo_rule_lets_nothing_new_be_proposed(monkeypatch):
    """The same random runs with and without the rule: it only takes away certainty."""
    explanations = [SLOWER, DEFECT, OILED]
    checks = [WEAK, TRUE, check(Op.LT, 3, "body.drops", request="/fan"),
              SymptomCheck("w", WEAK.steps, (*WEAK.present_when, Condition(0, "status", Op.EQ, 200)))]

    def play(seed):
        rng, tools, seen = random.Random(seed), fan_box(experiments=12), []
        tools.check_symptom(rng.choice(checks), tuple(explanations))
        for _ in range(11):
            if rng.random() < 0.3:
                tools.check_symptom(rng.choice(checks))
            else:
                actions = rng.choice([(SLOW,), (OIL,), (NEW,), (SLOW, OIL), (OIL, NEW)])
                guess = expect(**{h.id: rng.random() < 0.5 for h in explanations if rng.random() < 0.6})
                if NEW in actions:
                    tools.try_version_or_restart(NEW, actions[:-1], (), guess)
                else:
                    tools.try_actions(actions, (), guess)
            seen.append(({h.id for h in explanations if not tools.ledger.problems(
                stands(h, DEFECT if h is not DEFECT else SLOWER))}, dict(tools.ledger.status)))
        return seen

    new = [play(seed) for seed in range(600)]
    monkeypatch.setattr("arm_support.fake_toolbox.echoed", lambda *_: False)
    softened = 0
    for seed, after in enumerate(new):
        for (stand, status), (stood, was) in zip(after, play(seed)):
            assert stand <= stood
            for name in status:
                assert status[name] is was[name] or status[name] is OPEN
                softened += status[name] is not was[name] and was[name] is REFUTED
    assert softened > 50


@pytest.mark.parametrize("answer, present", [
    (ApiResponse(200, {"id": 1}), False),  # the cure took the message away
    (ApiResponse(404, {"id": 1}), None),  # a refusal without the message is no cure
])
def test_a_false_condition_decides_when_a_change_removed_the_field_of_another(answer, present):
    full = SymptomCheck("x", (ApiCall("POST", "/seat", {"id": 1}),), (
        Condition(0, "status", Op.EQ, 412), Condition(0, "body.message", Op.CONTAINS, "full")))
    tools = FakeToolbox(demo_case(), respond=lambda call, actions: (
        answer if NEW in actions else ApiResponse(412, {"message": "it is full"})
        if call.path == "/seat" else ApiResponse(200, {})))
    assert tools.check_symptom(full, (CONFIG, BUG)).symptom_present is True
    result = tools.try_version_or_restart(NEW, (), (), expect(b=False))
    assert result.symptom_present is present
    assert result.hypothesis_status["b"] is (OPEN if present is None else SUPPORTED)


def test_a_missing_field_decides_nothing_by_itself():
    """Neither on the untouched copy, nor while the other conditions still hold."""
    both = SymptomCheck("x", (ApiCall("GET", "/seat"),), (
        Condition(0, "body.taken", Op.EQ, True), Condition(0, "body.note", Op.EQ, "full")))
    tools = FakeToolbox(demo_case(), respond=lambda call, actions: ApiResponse(
        200, {"taken": True, **({} if actions else {"note": "full"})}))
    assert tools.check_symptom(both, (CONFIG, BUG)).symptom_present is True
    assert tools.try_version_or_restart(NEW, (), (), expect(b=False)).symptom_present is None
    slip = replace(both, present_when=(
        Condition(0, "body.taken", Op.EQ, False), Condition(0, "body.nota", Op.EQ, "full")))
    assert tools.check_symptom(slip).symptom_present is None


def test_an_echo_stays_one_when_another_field_is_gone():
    both = SymptomCheck("x", WEAK.steps, (*WEAK.present_when, Condition(0, "body.warning", Op.EQ, "hot")))
    seen = [ApiResponse(200, {"speed": 0, "name": "fan"})]
    rest = decided_part(both, seen)
    assert rest.present_when == WEAK.present_when
    assert echoed(rest, seen, (SLOW,), fan_changes((SLOW,)))


def test_a_refutation_names_its_experiment_also_under_another_id():
    """The remedy works, but a prediction about another change was wrong."""
    tools = fan_box()
    tools.check_symptom(TRUE, (SLOWER, DEFECT))
    assert tools.try_version_or_restart(NEW, (), (), expect(d=False)).refuted_by == {}
    result = tools.try_actions((SLOW,), (), expect(d=True))
    assert result.refuted_by == {"d": "e3: expected present, was absent"}
    again = replace(DEFECT, id="d2", statement="other words")
    result = tools.try_version_or_restart(NEW, (), (again,), expect(d2=False))
    assert result.hypothesis_status["d2"] is REFUTED  # as before: only the reason is new
    assert result.refuted_by["d2"] == result.refuted_by["d"]
    told = tools.ledger.problems(stands(again, SLOWER))[0]
    assert "refuted (e3: expected present, was absent)" in told
