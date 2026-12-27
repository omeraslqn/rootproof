"""Gate rules on a tiny fake application. Real copies: test_gate_worlds.py."""

import ast
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from email.utils import formatdate
from pathlib import Path

import pytest

from core import (
    Action, ApiResponse, Case, CheckCode, Durability, Hypothesis, HypothesisLedger, Prediction,
    ProbeResult, Proposal, Remedy, RivalOutcome, RunRecord, Verdict, read_record,
    to_json,
)
from core.compare import flatten
from core.types import FEEDBACK_TEXT
from core.world import World
from gate import REPEATS, CodeGate

BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
CASE = Case("c", "text", "1", ("1", "2"), "2030-01-01T00:00:00Z", server_settings={"S": "old"})
NEWER = Action.version("2")


def put(name, value=1):
    return Action.api("POST", f"/{name}/1", {name: value})


@dataclass(frozen=True)
class Reply(ApiResponse):
    headers: dict = field(default_factory=dict)


def inside(copy):
    """The fake behind the gate's wrapper, which only passes requests on."""
    return copy._copy


class FakeCopy:
    def __init__(self, lab):
        self.lab, self.state, self.version = lab, {"a": 0, "b": 0, "c": 0, "title": "t"}, "1"
        self.applied, self.dumped = [], False

    def request(self, method, path, body=None):
        if self.lab.broken(self) and path != "/dump":
            if self.lab.kind == "error":
                raise TimeoutError("no answer")
            if self.lab.kind == "refuse":
                return ApiResponse(412)
            return ApiResponse(200, "<html>") if self.lab.kind == "text" else ApiResponse(500)
        if self.state.get("closed") and path != "/dump":
            return ApiResponse(412)
        return Reply(200, dict(self.state), {"Date": formatdate(self.now, usegmt=True)})

    def apply(self, action):
        self.applied.append(action)
        if action.call is None:
            self.version = action.value if action == NEWER else self.version
            return None
        if action.call.path == "/fail/1":
            return ApiResponse(404)
        if action.call.path == "/error/1":
            return ApiResponse(500)
        self.state.update(action.call.body)
        self.state.update(self.lab.side_effect)
        return ApiResponse(200)


class FakeLab:
    """`present(state, version)` says whether the symptom shows."""

    def __init__(self, present, recurs=None, side_effect=None, unstable=False,
                 broken=lambda copy: False, kind="status",
                 honest=True):
        self.honest = honest
        self.broken, self.kind = broken, kind
        self.refs, self.started, self.side_effect = {}, 0, side_effect or {}
        self._lock, self._unstable, self._present = threading.Lock(), unstable, present
        self.world = World(
            "c", "text", "1", ("1", "2"), seed=lambda a: {}, login=lambda a: None,
            open_page=lambda r: (), dump=self.dump,
            is_content=lambda k: k.endswith("title"), probe=self.probe, recurs=recurs,
            facts=lambda refs: {f"thing[1].{k}": bool for k in "abc"})

    def dump(self, copy):
        inside(copy).dumped = True
        return {f"thing[1].{k}": v for k, v in copy.request("GET", "/dump").body.items()}

    def probe(self, copy, refs):
        reply = copy.request("GET", "/thing")
        if reply.status == 412:
            raise ValueError("the check needs another answer")
        if reply.status != 200:  # a world that swallows errors
            return ProbeResult(False, True, True, True)
        copy = inside(copy)
        present = self._present({**copy.state, "now": copy.now}, copy.version)
        if self._unstable and copy.number % REPEATS == 0:
            present = True
        return ProbeResult(present, not present, True, True)

    @contextmanager
    def fresh_copy(self):
        copy = FakeCopy(self)
        with self._lock:
            self.started += 1
            copy.number = self.started
        copy.now = (self.world.clock_start or 0) if self.honest else 1000
        if self.kind == "start" and self.broken(copy):
            raise OSError("did not start")
        yield copy


def propose(verdict, remedy, rival=(NEWER,), implies=None):
    implies = implies or (BUG if verdict is not BUG else SETTING)
    return Proposal(verdict, (Hypothesis("x", "one", verdict, Remedy(tuple(remedy))),
                              Hypothesis("y", "two", implies, Remedy(tuple(rival)))), "x", "y")


def failed(result):
    return {c.code.value for c in result.checks if not c.passed}


def needs_a(state, version):
    return not state["a"]


def needs_both(state, version):
    return not (state["a"] and state["b"])


def needs_version(state, version):
    return version == "1"


def test_each_verdict_can_be_accepted():
    for present, proposal in (
        (needs_a, propose(SETTING, [put("a")])),
        (needs_both, propose(TWO, [put("a"), put("b")])),
        (needs_version, propose(BUG, [NEWER], [put("c")])),
    ):
        result = CodeGate(FakeLab(present)).evaluate(CASE, proposal, None)
        assert result.accepted, failed(result)


def test_two_enough_fixes_are_not_two_causes():
    lab = FakeLab(lambda s, v: not (s["a"] or s["b"]))
    result = CodeGate(lab).evaluate(CASE, propose(TWO, [put("a"), put("b")]), None)
    assert failed(result) == {"PARTS", "EACH_PART_ALONE"}


def test_one_part_rival_that_is_enough_sinks_only_two_causes():
    lab = FakeLab(lambda s, v: not (s["a"] and s["b"] or s["c"]))
    two = CodeGate(lab).evaluate(CASE, propose(TWO, [put("a"), put("b")], [put("c")]), None)
    assert failed(two) == {"RIVAL_SUFFICIENT"}
    lab = FakeLab(lambda s, v: not (s["a"] or s["c"]))
    one = CodeGate(lab).evaluate(CASE, propose(SETTING, [put("a")], [put("c")]), None)
    assert one.accepted and one.rival_outcome is RivalOutcome.ALTERNATIVE


def test_an_extra_step_passes_only_if_it_could_replace_a_needed_one():
    def decide(present, *extra):
        remedy = [put("a"), *extra]
        return CodeGate(FakeLab(present)).evaluate(CASE, propose(SETTING, remedy), None)

    same = decide(needs_a, put("a", 2))
    assert same.accepted and len(same.spare_actions) == 1
    other_kind = decide(lambda s, v: not (s["a"] or s["b"]), put("b"))
    assert other_kind.accepted and len(other_kind.spare_actions) == 1
    assert failed(decide(needs_a, put("c"))) == {"MINIMAL"}
    # The same kind of change, but of something the complaint is not about.
    elsewhere = Action.api("POST", "/a/1", {"c": 1})
    assert failed(decide(needs_a, elsewhere)) == {"MINIMAL"}


def test_a_changed_field_must_be_needed_even_if_the_body_names_it():
    whole = Action.api("POST", "/a/1", {"a": 1, "b": 0, "c": 0})
    assert CodeGate(FakeLab(needs_a)).evaluate(CASE, propose(SETTING, [whole]), None).accepted
    more = Action.api("POST", "/a/1", {"a": 1, "b": 7, "c": 0})
    result = CodeGate(FakeLab(needs_a)).evaluate(CASE, propose(SETTING, [more]), None)
    assert failed(result) == {"MINIMAL"} and result.unneeded_fields == ("thing.b",)
    assert result.feedback(1).messages[0].endswith("Not needed: thing.b")
    both = CodeGate(FakeLab(needs_both)).evaluate(CASE, propose(SETTING, [more]), None)
    assert both.accepted


class RecordLab(FakeLab):
    """Builds its dump as the worlds do. A field that is None does not exist."""

    def __init__(self, present, title, **options):
        super().__init__(present, **options)
        self.title = title

    @contextmanager
    def fresh_copy(self):
        with super().fresh_copy() as copy:
            copy.state["title"] = self.title
            yield copy

    def dump(self, copy):
        inside(copy).dumped = True
        body = copy.request("GET", "/dump").body
        return flatten("thing[1]", {k: v for k, v in body.items() if v is not None})


@pytest.mark.parametrize("old,new", [
    ("2026-12-27T12:00:00+03:00", "2026-12-27T09:00:00Z"),  # one moment, two texts
    ("0001-01-01T00:00:00Z", "not set"),
    ("2026-02-31T12:00:00Z", "2026-02-31T13:00:00Z"),  # no such day: must not raise either
    ("<absent>", None), ("<absent>", "x"), ("x", "<absent>"),
])
def test_changed_customer_text_is_seen_whatever_it_looks_like(old, new):
    lab = RecordLab(needs_a, old, side_effect={"title": new})
    result = CodeGate(lab).evaluate(CASE, propose(SETTING, [put("a")]), None)
    assert "DATA" in failed(result) and result.changed_fields == ("thing.title",)
    # The same step that sends the new title itself is no better.
    renames = Action.api("POST", "/a/1", {"a": 1, "title": new})
    result = CodeGate(RecordLab(needs_a, old)).evaluate(CASE, propose(SETTING, [renames]), None)
    assert "DATA" in failed(result) and result.changed_fields == ("thing.title",)
    # Left alone, such a text does no harm.
    same = CodeGate(RecordLab(needs_a, old)).evaluate(CASE, propose(SETTING, [put("a")]), None)
    assert same.accepted


def test_a_setting_that_holds_the_marker_text_is_not_a_missing_setting():
    """`c` reads "<absent>" at first and has to be put back to exactly that."""
    class Lab(RecordLab):
        @contextmanager
        def fresh_copy(self):
            with super().fresh_copy() as copy:
                copy.state["c"] = "<absent>"
                yield copy

    more = Action.api("POST", "/a/1", {"a": 1, "c": 5})
    result = CodeGate(Lab(needs_a, "t")).evaluate(CASE, propose(SETTING, [more]), None)
    assert "MINIMAL" in failed(result) and result.unneeded_fields == ("thing.c",)


class SloppyCopy(FakeCopy):
    """Reads field names in any case, resets `b` if it is left out, and creates
    objects with a limit of their own."""

    def apply(self, action):
        self.applied.append(action)
        if action.call is None:
            self.version = action.value if action == NEWER else self.version
            return None
        body = {k.lower(): v for k, v in action.call.body.items()}
        if action.call.method == "PUT":
            if "name" not in body:
                return ApiResponse(400)
            self.state.update({"new.name": body["name"], "new.limit": body.get("limit", 0)})
            return ApiResponse(201, {"id": 2})
        self.state.update({"b": 0, **{k: v for k, v in body.items() if k in self.state}})
        self.state.update(self.lab.side_effect)
        return ApiResponse(200)


class SloppyLab(FakeLab):
    @contextmanager
    def fresh_copy(self):
        with super().fresh_copy() as copy:
            copy.__class__ = SloppyCopy
            copy.state["b"] = 5
            yield copy

    def dump(self, copy):
        return {k.replace("thing[1].new.", "project[2]."): v for k, v in super().dump(copy).items()}


def test_every_measured_change_is_traced_and_shown_to_be_needed():
    def decide(body, **options):
        remedy = [Action.api("POST", "/a/1", body)]
        return CodeGate(SloppyLab(needs_a, **options)).evaluate(
            CASE, propose(SETTING, remedy), None)

    assert decide({"a": 1, "b": 5}).accepted
    hidden = decide({"a": 1, "b": 5, "C": 3})
    assert failed(hidden) == {"MINIMAL"} and hidden.unneeded_fields == ("thing.c",)
    both_spellings = decide({"a": 1, "b": 5, "c": 0, "C": 3})
    assert failed(both_spellings) == {"MINIMAL"}
    # Left out, so reset; naming it inside something else does not count.
    reset = decide({"a": 1, "x": {"b": 5}})
    assert failed(reset) == {"DATA", "FACTS"} and reset.changed_fields == ("thing.b",)
    # The server changes `c` whatever is sent: it cannot be undone.
    stuck = decide({"a": 1, "b": 5, "c": 0}, side_effect={"c": 4})
    assert failed(stuck) == {"MINIMAL"} and stuck.unneeded_fields == ("thing.c",)


def test_a_new_object_must_be_as_bare_as_possible():
    def decide(body):
        create = Action.api("PUT", "/projects", body)
        return CodeGate(SloppyLab(lambda s, v: "new.name" not in s)).evaluate(
            CASE, propose(SETTING, [create]), None)

    # On its own a new object corrects nothing that was wrong.
    assert failed(decide({"name": "x"})) == failed(decide({"name": "x", "limit": 0})) == {"FACTS"}
    result = decide({"name": "x", "LIMIT": 7})
    assert failed(result) == {"MINIMAL", "FACTS"} and result.unneeded_fields == ("project.limit",)


class IntruderLab(FakeLab):
    """The remedy corrects `a`; at the same time somebody's entry turns up."""

    def __init__(self, entry, answer=None):
        super().__init__(needs_a)
        self.entry, self.answer = entry, answer

    @contextmanager
    def fresh_copy(self):
        with super().fresh_copy() as copy:
            apply = copy.apply
            copy.apply = lambda action: apply(action) and ApiResponse(201, self.answer)
            yield copy

    def dump(self, copy):
        found = super().dump(copy)
        return found | (self.entry if found["thing[1].a"] else {})


@pytest.mark.parametrize("method", ["POST", "PUT"])
@pytest.mark.parametrize("answer", [None, {}, {"id": 5}])
def test_a_new_entry_must_belong_to_what_a_put_created(method, answer):
    def decide(path, entry):
        step = Action.api(method, path, {"a": 1})
        return CodeGate(IntruderLab(entry, answer)).evaluate(
            CASE, propose(SETTING, [step]), None)

    for path in ("/a/1", "/projects/2/tasks", "/projects/3/views/4/buckets"):
        result = decide(path, {"task[999].title": "x", "task[999].project_id": 2})
        assert "DATA" in failed(result) and "task.title" in result.changed_fields
    # Its own creation is no damage.
    own = decide("/projects/2/tasks", {"task[5].title": "x", "task[5].project_id": 2})
    assert ("task.title" not in own.changed_fields) == (method == "PUT" and answer == {"id": 5})


@pytest.mark.parametrize("present", [
    needs_a, needs_both, needs_version, lambda s, v: not s["a"] or s["now"] > 40_000,
    lambda s, v: not (s["a"] or s["b"]), lambda s, v: v == "1" and not s["a"]])
@pytest.mark.parametrize("remedy", [
    [put("a")], [put("b")], [NEWER], [put("a"), put("b")], [put("a"), NEWER],
    [put("a"), put("c")], [put("a"), put("title", "x")], [put("a"), put("fail")],
    [put("a"), put("closed")], [Action.api("POST", "/a/1", {"a": 1, "b": 0, "c": 3})]])
def test_an_answer_never_depends_on_the_proposed_verdict(present, remedy):
    """Whatever an arm is told about a remedy, it is told under every verdict.
    So no answer can reveal that the verdict was right."""
    answers = set()
    for verdict in (BUG, SETTING, TWO):
        lab = FakeLab(present)
        lab.world = replace(lab.world, clock_start=1000, other_clocks=(50_000,))
        proposal = propose(verdict, remedy, [put("c", 9)])
        result = CodeGate(lab).evaluate(CASE, proposal, None)
        feedback = result.feedback(1)
        told = set(feedback.failed) - {CheckCode.VERDICT}
        assert not told or CheckCode.VERDICT not in feedback.failed
        answers.add((frozenset(told), feedback.messages if told else ()))
    assert len(answers) == 1


def test_a_rival_that_cannot_be_measured_is_no_alternative():
    for verdict in (SETTING, TWO):
        result = CodeGate(FakeLab(needs_both)).evaluate(
            CASE, propose(verdict, [put("a"), put("b")], [put("closed")]), None)
        assert "RIVAL" in failed(result) and result.rival_outcome is None


def with_facts(lab, facts):
    lab.world = replace(lab.world, facts=lambda refs: facts)
    return lab


@pytest.mark.parametrize("facts,passes", [
    ({"thing[1].a": lambda v: v == 1}, True),
    ({}, False),  # nothing is known about this setting
    ({"thing[1].a": lambda v: v in (0, 1)}, False),  # the installed value was fine
    ({"thing[1].a": lambda v: v == 2}, False),  # the new value is wrong as well
    ({"thing[1].a": lambda v: 1 / 0}, False),
])
def test_a_misconfiguration_needs_a_fact_that_the_old_value_contradicts(facts, passes):
    result = CodeGate(with_facts(FakeLab(needs_a), facts)).evaluate(
        CASE, propose(SETTING, [put("a")]), None)
    assert failed(result) == (set() if passes else {"FACTS"})
    if not passes:
        assert result.feedback(1).failed == (CheckCode.VERDICT,)
        assert result.feedback(1).messages == (FEEDBACK_TEXT[CheckCode.VERDICT],)


def test_facts_cover_server_settings_and_the_last_value_and_not_a_bug():
    class Lab(FakeLab):
        def probe(self, copy, refs):
            applied = [a.value for a in inside(copy).applied if a.name == "S"]
            good = applied and applied[-1] != "old"
            return ProbeResult(not good, bool(good), True, True)

    def decide(facts, *values):
        remedy = [Action.server_setting("S", v) for v in values]
        return failed(CodeGate(with_facts(Lab(needs_a), facts)).evaluate(
            CASE, propose(SETTING, remedy), None))

    fact = {"server.S": lambda v: v == "new"}
    assert decide(fact, "new") == set()
    assert decide({}, "new") == decide(fact, "other") == {"FACTS"}
    # Both steps cure, but the setting ends at the wrong one.
    assert "FACTS" in decide(fact, "new", "other")
    assert decide(fact, "other", "new") == set()
    bug = CodeGate(with_facts(FakeLab(needs_version), {})).evaluate(
        CASE, propose(BUG, [NEWER], [put("c")]), None)
    assert bug.accepted


def test_facts_that_cannot_be_read_refuse_without_a_word():
    lab = FakeLab(needs_a)
    lab.world = replace(lab.world, facts=lambda refs: refs["the secret"])
    result = CodeGate(lab).evaluate(CASE, propose(SETTING, [put("a")]), None)
    assert failed(result) == {"FACTS"} and "secret" not in str(result)


def test_both_settings_of_two_causes_need_a_fact():
    for known, expected in (("ab", set()), ("a", {"FACTS"}), ("b", {"FACTS"})):
        lab = with_facts(FakeLab(needs_both), {f"thing[1].{k}": bool for k in known})
        assert failed(CodeGate(lab).evaluate(
            CASE, propose(TWO, [put("a"), put("b")]), None)) == expected
    lab = with_facts(FakeLab(lambda s, v: not s["a"] or v == "1"), {})
    assert failed(CodeGate(lab).evaluate(
        CASE, propose(TWO, [put("a"), NEWER], [put("c")]), None)) == {"FACTS"}


@pytest.mark.parametrize("newer_cures,measures_five,reason", [
    (False, False, "FACTS"), (False, True, "HEALTHY"), (True, False, "VERSION_ONLY")])
def test_a_wrong_setting_that_makes_up_for_a_fault(newer_cures, measures_five, reason):
    """Both versions give 3 too little from 10 on. a = 3 hides that for 12 but
    breaks 5, and the customer's offset is truly 0."""
    class Lab(FakeLab):
        def probe(self, copy, refs):
            copy = inside(copy)
            faulty = not (newer_cures and copy.version == "2")

            def result(n):
                return n + copy.state["a"] - (3 if n >= 10 and faulty else 0)

            return ProbeResult(result(12) != 12, result(12) == 12, True,
                               not measures_five or result(5) == 5)

    lab = with_facts(Lab(needs_a), {"thing[1].a": lambda v: v == 0})
    result = CodeGate(lab).evaluate(CASE, propose(SETTING, [put("a", 3)]), None)
    assert not result.accepted and reason in failed(result)


@pytest.mark.parametrize("moved,facts,good", [
    ({"x.cards": [[1, 2], [2]], "y.cards": [[], [1]]}, {"x.cards": lambda c: c == 2}, True),
    ({"x.cards": [[1, 2], [1]], "y.cards": [[], [2]]}, {"x.cards": lambda c: c == 2}, False),
    ({"x.cards": [[1, 2], [2]], "y.cards": [[], [1]]}, {}, False),
    ({"y.cards": [[], [1]]}, {"x.cards": lambda c: c == 2}, False),
])
def test_a_card_must_leave_a_place_where_it_does_not_belong(moved, facts, good):
    judged = CodeGate._listings_corrected(moved, facts, lambda *a: False)
    assert judged and all(judged.values()) == good


def test_remedy_must_work_at_every_given_time():
    def decide(present, honest=True):
        lab = FakeLab(present, honest=honest)
        lab.world = replace(lab.world, clock_start=1000, other_clocks=(50_000,))
        return CodeGate(lab).evaluate(CASE, propose(SETTING, [put("a")]), None)

    assert decide(needs_a).accepted
    morning_only = decide(lambda s, v: not s["a"] or s["now"] > 40_000)
    assert failed(morning_only) == {"OTHER_TIMES"}
    # A lab that ignores the wanted time must not look like a passed trial.
    assert failed(decide(needs_a, honest=False)) == {"MEASUREMENT"}


def test_a_refusal_by_the_application_is_a_result_about_the_remedy(tmp_path):
    closes = propose(SETTING, [put("a"), put("closed")])
    result, copies = run_recorded(FakeLab(needs_a), closes, tmp_path / "g.jsonl")
    assert not result.measurement_failed and "GOAL" in failed(result)
    assert [c["attempt"] for c in copies if c["trial"] == "remedy"] == [1, 2] * REPEATS
    # An untouched copy that refuses is still a failed measurement.
    result, _ = run_recorded(FakeLab(needs_a, broken=lambda c: not c.applied, kind="refuse"),
                             propose(SETTING, [put("a")]), tmp_path / "h.jsonl")
    assert failed(result) == {"MEASUREMENT"}


def test_failed_actions_prove_nothing():
    result = CodeGate(FakeLab(needs_a)).evaluate(
        CASE, propose(SETTING, [put("a"), put("fail")]), None)
    assert failed(result) == {"ACTIONS"}
    rival = CodeGate(FakeLab(needs_a)).evaluate(
        CASE, propose(SETTING, [put("a")], [put("fail")]), None)
    assert failed(rival) == {"RIVAL"} and rival.rival_outcome is None


@pytest.mark.parametrize("rival,genuine", [
    ([put("c", 0)], False), ([put("c")], True), ([Action.server_setting("S", "new")], True),
    ([put("c"), put("c", 0)], False),
])
def test_a_rival_must_change_data_settings_or_version(rival, genuine):
    result = CodeGate(FakeLab(needs_a)).evaluate(CASE, propose(SETTING, [put("a")], rival), None)
    assert failed(result) == (set() if genuine else {"RIVAL"})


def test_server_setting_put_back_to_its_value_changes_nothing():
    from gate.gate import _changes_server
    there, back = Action.server_setting("S", "new"), Action.server_setting("S", "old")
    assert _changes_server((there,), CASE) and not _changes_server((there, back), CASE)


def test_undeclared_change_is_rejected_and_named():
    lab = FakeLab(needs_a, side_effect={"b": 5})
    result = CodeGate(lab).evaluate(CASE, propose(SETTING, [put("a")]), None)
    assert failed(result) == {"DATA"}
    assert "thing.b" in result.feedback(1).messages[0]


def test_one_disagreeing_copy_rejects():
    result = CodeGate(FakeLab(needs_a, unstable=True), workers=1).evaluate(
        CASE, propose(SETTING, [put("a")]), None)
    assert "SYMPTOM_AFTER" in failed(result)


def lasting_case(**options):
    """Uses every kind of trial, durability included. The rival is enough and
    the first remedy step is repeated, so that both get reduced as well."""
    def present(state, version):
        return not (state["a"] and (state["b"] or version == "2"))

    lab = FakeLab(present, recurs=lambda c, r: bool(c.request("GET", "/x")) and inside(c).version == "1",
                  **options)
    return lab, propose(TWO, [put("a"), put("b"), put("a", 2)], [put("a"), NEWER], BUG)


def run_recorded(lab, proposal, path):
    with RunRecord(path) as record:
        result = CodeGate(lab, record, workers=1).evaluate(CASE, proposal, None)
    return result, [e["data"] for e in read_record(path) if e["type"] == "gate_copy"]


KINDS = ("start", "error", "status", "text")


@pytest.mark.parametrize("kind", KINDS)
def test_one_failed_measurement_is_repeated_and_changes_nothing(kind, tmp_path):
    lab, proposal = lasting_case()
    expected, copies = run_recorded(lab, proposal, tmp_path / "clean.jsonl")
    assert expected.accepted and expected.lasting_remedy
    names = {c["trial"] for c in copies}
    assert {"baseline", "restart", "version", "remedy", "rival", "without_some", "runs_alone",
            "recurs"} <= names
    for number in range(1, len(copies) + 1):
        lab, proposal = lasting_case(broken=lambda copy, n=number: copy.number == n, kind=kind)
        result, seen = run_recorded(lab, proposal, tmp_path / f"{number}.jsonl")
        assert result == expected, copies[number - 1]
        assert len(seen) == len(copies) + 1
        assert [c["repeat"] for c in seen if c["measurement_failed"]] == [
            seen[number - 1]["repeat"]]
        assert seen[number]["attempt"] == 2


@pytest.mark.parametrize("kind", KINDS[1:])
def test_a_trial_that_cannot_be_measured_never_gives_a_verdict(kind, tmp_path):
    lab, proposal = lasting_case()
    _, copies = run_recorded(lab, proposal, tmp_path / "clean.jsonl")
    trials = {str(c["actions"]): c for c in copies if c["trial"] != "recurs"}
    decisive = [c for c in trials.values() if c["trial"] != "lasting"]
    assert len(decisive) >= 7
    for i, trial in enumerate(decisive):
        def broken(copy, wanted=trial["actions"]):
            return to_json(copy.applied) == wanted

        lab, proposal = lasting_case(broken=broken, kind=kind)
        result, _ = run_recorded(lab, proposal, tmp_path / f"{i}.jsonl")
        assert not result.accepted and result.measurement_failed, trial
        assert failed(result) == {"MEASUREMENT"}
        assert result.final_verdict is Verdict.NOT_PROVEN
        assert result.feedback(1).failed == (CheckCode.MEASUREMENT,)


def test_untestable_durability_is_reported_as_not_tested(tmp_path):
    lab, proposal = lasting_case(kind="status", broken=lambda c: not c.dumped)
    result, _ = run_recorded(lab, proposal, tmp_path / "g.jsonl")
    assert result.accepted and result.durability is Durability.NOT_TESTED


def test_server_error_on_a_proposed_step_is_not_held_against_the_arm(tmp_path):
    """The application answers 500 now and then when its database is busy."""
    result, copies = run_recorded(
        FakeLab(needs_a), propose(SETTING, [put("a"), put("error")]), tmp_path / "g.jsonl")
    assert failed(result) == {"MEASUREMENT"}
    assert [c["attempt"] for c in copies if c["trial"] == "remedy"][:2] == [1, 2]


def test_a_setting_that_stops_the_server_is_a_failed_step():
    class Lab(FakeLab):
        @contextmanager
        def fresh_copy(self):
            with super().fresh_copy() as copy:
                plain = copy.apply
                copy.apply = lambda a: ApiResponse(500) if a.name else plain(a)
                yield copy

    result = CodeGate(Lab(needs_a)).evaluate(
        CASE, propose(SETTING, [Action.server_setting("S", "bad")]), None)
    assert failed(result) == {"ACTIONS"}


def test_a_failed_measurement_does_not_spoil_the_next_proposal():
    lab = FakeLab(needs_a, broken=lambda copy: copy.number <= 2, kind="status")
    gate = CodeGate(lab, workers=1)
    assert gate.evaluate(CASE, propose(SETTING, [put("a")]), None).measurement_failed
    assert gate.evaluate(CASE, propose(SETTING, [put("a")]), None).accepted


def test_controls_are_reused_by_a_second_proposal():
    lab = FakeLab(needs_a)
    gate = CodeGate(lab)
    gate.evaluate(CASE, propose(SETTING, [put("a")]), None)
    first = lab.started
    gate.evaluate(CASE, propose(SETTING, [put("a")]), None)
    assert lab.started - first == first - 3 * REPEATS
    assert gate.copies == lab.started


def test_every_copy_is_recorded(tmp_path):
    path = tmp_path / "gate.jsonl"
    with RunRecord(path) as record:
        gate = CodeGate(FakeLab(needs_a), record)
        gate.evaluate(CASE, propose(SETTING, [put("a")]), None)
    events = read_record(path)
    copies = [e["data"] for e in events if e["type"] == "gate_copy"]
    dumps = {e["data"]["dump"] for e in events if e["type"] == "gate_dump"}
    assert len(copies) == gate.copies
    assert {c[k] for c in copies for k in ("before", "configured", "after")} == dumps


def test_unregistered_or_refuted_hypotheses_are_rejected_unmeasured():
    lab, ledger = FakeLab(needs_a), HypothesisLedger()
    proposal = propose(SETTING, [put("a")])
    assert failed(CodeGate(lab).evaluate(CASE, proposal, ledger)) == {"HYPOTHESIS"}
    for hypothesis in proposal.hypotheses:
        ledger.add(hypothesis)
    ledger.predict("e", (Prediction("x", False), Prediction("y", False)))
    ledger.observe("e", True)
    assert failed(CodeGate(lab).evaluate(CASE, proposal, ledger)) == {"HYPOTHESIS"}
    assert lab.started == 0


def test_durability_and_lasting_remedy():
    def present(state, version):
        return not (state["a"] and (state["b"] or version == "2"))

    lab = FakeLab(present, recurs=lambda copy, refs: inside(copy).version == "1")
    result = CodeGate(lab).evaluate(CASE, propose(TWO, [put("a"), put("b")]), None)
    assert result.accepted and result.durability is Durability.RETURNS
    assert result.lasting_remedy == Remedy((put("a"), NEWER))


def test_names_and_wording_do_not_matter():
    proposal = propose(SETTING, [put("a")])
    other = replace(proposal, draft_reply="It is a software bug!", hypotheses=tuple(
        replace(h, statement="certainly not") for h in proposal.hypotheses))
    results = [CodeGate(FakeLab(needs_a)).evaluate(case, p, None) for case, p in (
        (CASE, proposal), (replace(CASE, case_id="zz", complaint="other"), other))]
    assert results[0] == results[1]


def test_not_proven_needs_no_measurement():
    lab = FakeLab(needs_a)
    assert CodeGate(lab).evaluate(CASE, Proposal(Verdict.NOT_PROVEN), None).accepted
    assert lab.started == 0


def test_gate_code_reads_no_label_wording_or_other_package():
    allowed = {"core", "gate"}
    for path in (Path(__file__).resolve().parents[1] / "src" / "gate").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr not in {
                    "case_id", "complaint", "customer_facts", "statement", "draft_reply"}
            if isinstance(node, ast.Import):
                assert not {n.name.split(".")[0] for n in node.names} & {
                    "worlds", "vikunja_env", "toolbox", "llm", "scoring", "scorer", "arms"}
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                top = node.module.split(".")[0]
                assert top in allowed or top not in {p.name for p in path.parents[1].iterdir()}
