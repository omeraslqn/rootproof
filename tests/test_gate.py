"""Gate rules on a tiny fake application. Real copies: test_gate_worlds.py."""

import ast
import threading
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from core import (
    Action, ApiResponse, Case, CheckCode, Durability, Hypothesis, HypothesisLedger, Prediction,
    ProbeResult, Proposal, Remedy, RivalOutcome, RunRecord, Verdict, read_record,
    to_json,
)
from core.world import World
from gate import REPEATS, CodeGate

BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
CASE = Case("c", "text", "1", ("1", "2"), "2030-01-01T00:00:00Z", server_settings={"S": "old"})
NEWER = Action.version("2")


def put(name, value=1):
    return Action.api("POST", f"/{name}/1", {name: value})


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
            return ApiResponse(200, "<html>") if self.lab.kind == "text" else ApiResponse(500)
        return ApiResponse(200, dict(self.state))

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
                 broken=lambda copy: False, kind="status"):
        self.broken, self.kind = broken, kind
        self.refs, self.started, self.side_effect = {}, 0, side_effect or {}
        self._lock, self._unstable, self._present = threading.Lock(), unstable, present
        self.world = World(
            "c", "text", "1", ("1", "2"), seed=lambda a: {}, login=lambda a: None,
            open_page=lambda r: (), dump=self.dump,
            is_content=lambda k: k.endswith("title"), probe=self.probe, recurs=recurs)

    def dump(self, copy):
        inside(copy).dumped = True
        return {f"thing[1].{k}": v for k, v in copy.request("GET", "/dump").body.items()}

    def probe(self, copy, refs):
        if copy.request("GET", "/thing").status != 200:  # a world that swallows errors
            return ProbeResult(False, True, True, True)
        copy = inside(copy)
        present = self._present(copy.state, copy.version)
        if self._unstable and copy.number % REPEATS == 0:
            present = True
        return ProbeResult(present, not present, True, True)

    @contextmanager
    def fresh_copy(self):
        copy = FakeCopy(self)
        with self._lock:
            self.started += 1
            copy.number = self.started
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
    assert {"MINIMAL", "PARTS", "EACH_PART_ALONE"} <= failed(result)


def test_one_part_rival_that_is_enough_sinks_only_two_causes():
    lab = FakeLab(lambda s, v: not (s["a"] and s["b"] or s["c"]))
    two = CodeGate(lab).evaluate(CASE, propose(TWO, [put("a"), put("b")], [put("c")]), None)
    assert failed(two) == {"RIVAL_SUFFICIENT"}
    lab = FakeLab(lambda s, v: not (s["a"] or s["c"]))
    one = CodeGate(lab).evaluate(CASE, propose(SETTING, [put("a")], [put("c")]), None)
    assert one.accepted and one.rival_outcome is RivalOutcome.ALTERNATIVE


def test_unneeded_repeats_are_shown_and_unneeded_kinds_rejected():
    repeat = CodeGate(FakeLab(needs_a)).evaluate(
        CASE, propose(SETTING, [put("a"), put("a", 2)]), None)
    assert repeat.accepted and len(repeat.spare_actions) == 1
    junk = CodeGate(FakeLab(needs_a)).evaluate(
        CASE, propose(SETTING, [put("a"), put("c")]), None)
    assert failed(junk) == {"MINIMAL"}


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
