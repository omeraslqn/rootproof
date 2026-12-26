"""The arm's five tools on real copies of all five worlds, and the leak test.

At most three copies run at the same time.
"""

import ast
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import fields, replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from arm_support.case_files import load_cases, without_stamps
from arm_support.fake_llm import reply
from arms import k3b, k4
from arms.common import FORM_RULE, GATE_MEASUREMENT, MALFORMED, REJECTED
from core import (
    API_REFERENCE, FEEDBACK_TEXT, Action, ApiCall, ApiResponse, Budget, BudgetExceeded, CheckCode, Condition,
    GateCheck, GateResult, Hypothesis, HypothesisStatus, Op, Prediction, Proposal, Remedy,
    RunRecord, SymptomCheck, Verdict, read_record, to_json,
)
from gate import CodeGate
from llm.secrets import add_secrets
from runner import POLICIES
from toolbox import (
    MAX_TURNED_BACK, TOOL_NAMES, ArmToolbox, EnvironmentFault, RunAborted, SeededLab, build_case,
    tool_definitions,
)
from toolbox.evidence import ONLY_ECHO
from toolbox.leakscan import notes, scan
from toolbox.tools import form_problems
from worlds.index_date_adapter import WORLDS as INDEX_DATE
from worlds.limit_worlds import WORLDS as LIMIT

ROOT = Path(__file__).resolve().parents[1]
WORLDS = {w.case_id: w for w in (*LIMIT.values(), *INDEX_DATE.values())}
NEVER = SymptomCheck("the profile cannot be read", (ApiCall("GET", "/user"),),
                     (Condition(0, "status", Op.NE, 200),))
ALWAYS = SymptomCheck("the profile can be read", (ApiCall("GET", "/user"),),
                      (Condition(0, "status", Op.EQ, 200),))
OLD_VERSION = SymptomCheck("the old version runs", (ApiCall("GET", "/info"),),
                           (Condition(0, "body.version", Op.CONTAINS, "2.3.0"),))
VERSION = Hypothesis("h1", "one", Verdict.SOFTWARE_BUG, Remedy((Action.version("2.4.0"),)))
SETTING = Hypothesis("h2", "two", Verdict.MISCONFIGURATION,
                     Remedy((Action.server_setting("service.timezone", "Asia/Tokyo"),)))
PROPOSAL = Proposal(Verdict.SOFTWARE_BUG, (VERSION, SETTING), "h1", "h2")


def no_project(title):
    return SymptomCheck("a project is missing", (ApiCall("GET", "/projects"),),
                        (Condition(0, "body.*.title", Op.NOT_CONTAINS, title),))


class FakeGate:
    """FAKE: measures nothing. Rejects with the given codes, or accepts."""

    def __init__(self, *failing):
        self.failing, self.ledgers = failing, []

    def evaluate(self, case, proposal, ledger):
        self.ledgers.append(ledger)
        codes = self.failing or (CheckCode.FORM,)
        return GateResult(proposal.verdict,
                          tuple(GateCheck(c, not self.failing, "PRIVATE DETAIL") for c in codes))


class BrokenLab:
    """FAKE: every copy fails to start."""

    @contextmanager
    def fresh_copy(self):
        raise EnvironmentFault("server exited: /private/tmp/secret-place")
        yield


class FlakyLab:
    """Real copies whose answers to one path are replaced on the first
    `times` copies, as when the database is locked."""

    def __init__(self, lab, path, answer, times, method=None):
        self.lab, self.world, self.refs = lab, lab.world, lab.refs
        self.path, self.answer, self.left, self.method = path, answer, times, method

    @contextmanager
    def fresh_copy(self):
        with self.lab.fresh_copy() as copy:
            real, broken = copy.request, self.left > 0
            self.left -= 1

            def request(method, path, body=None):
                reply = real(method, path, body)
                hit = path.startswith(self.path) and self.method in (None, method)
                return SimpleNamespace(status=self.answer[0], body=self.answer[1], headers={}) \
                    if broken and hit else reply

            copy.request = request
            yield copy


LOCKED = (500, {"message": "Internal Server Error"})
BAD_ANSWERS = [LOCKED, (502, "<html>bad gateway</html>"), (200, "<html>hello</html>"), (200, "")]


@pytest.fixture(scope="module")
def labs():
    with ThreadPoolExecutor(3) as pool:
        made = dict(zip(WORLDS, pool.map(SeededLab, WORLDS.values())))
    yield made
    for lab in made.values():
        lab.close()


@pytest.fixture(scope="module")
def cases(labs):
    with ThreadPoolExecutor(3) as pool:
        return dict(zip(labs, pool.map(build_case, labs.values())))


@pytest.fixture
def make(labs, cases, tmp_path):
    def build(case_id="case-rbyo", gate=None, experiments=10, proposals=2, lab=None,
              folder=tmp_path, **options):
        tools = ArmToolbox(
            lab=lab or labs[case_id], case=cases[case_id], gate=gate,
            budget=Budget(experiments, proposals), events=RunRecord(folder / "events.jsonl"),
            raw=RunRecord(folder / "raw.jsonl"), **options)
        tools.events = lambda: read_record(folder / "events.jsonl")
        tools.raw = lambda: read_record(folder / "raw.jsonl")
        return tools
    build.again = lambda **options: build(folder=tmp_path / "again", **options)
    return build


# --- leak test, all five worlds -------------------------------------------------

def everything_an_arm_can_see(lab, case, folder):
    """Use every tool in every way that gives a different kind of output."""
    seen = []
    tools = ArmToolbox(
        lab=lab, case=case, gate=FakeGate(CheckCode.RULE), budget=Budget(20, 2),
        events=RunRecord(folder / "events.jsonl"), raw=RunRecord(folder / "raw.jsonl"))
    page = [c.path for c in case.open_page]
    for path in [*case.state, *page, "/info", "/labels", "/projects/999999", "/nope",
                 "/user/settings/general", "/login", "/a b", "/tasks/x", "/notifications"]:
        seen.append(tools.read_state(path))
    seen.append(tools.check_symptom(ALWAYS, (VERSION, SETTING)))
    steps = (*case.open_page, ApiCall("GET", "/info"),
             ApiCall("PUT", "/projects", {"title": "x"}), ApiCall("PUT", "/projects", {}))
    check = SymptomCheck("open page", steps, (Condition(0, "status", Op.EQ, 200),))
    seen.append(tools.check_symptom(check))
    predictions = (Prediction("h1", True), Prediction("h2", False))
    for setting, value in (("service.timezone", "Mars/Base"), ("service.timezone", "Asia/Tokyo"),
                           ("service.nothing", "1")):
        seen.append(tools.try_actions(
            (Action.server_setting(setting, value),), (), predictions, (*page, "/info")))
    seen.append(tools.try_actions((Action.api("DELETE", "/tasks/999999"),)))
    seen.append(tools.try_actions((
        Action.api("DELETE", "/tasks/1"), Action.api("POST", "/projects/2", {"title": "x"}),
        Action.api("POST", "/user/settings/general", {"name": "x"}))))
    for step in (Action.version("2.4.0"), Action.version("2.3.0"), Action.restart()):
        seen.append(tools.try_version_or_restart(step, (), (), predictions, (*page, "/info")))
    seen.append(tools.call("try_actions", {"actions": 3}))
    seen.append(tools.call("no_such_tool", {}))
    named = tools.call("propose_verdict", {"verdict": "NOPE"})  # lists the allowed verdicts
    assert scan(named, case_text=False, docs=notes()) == []
    return seen, tools.propose_verdict(PROPOSAL), tools


@pytest.fixture(scope="module")
def sights(labs, cases, tmp_path_factory):
    folders = {c: tmp_path_factory.mktemp("leak") for c in WORLDS}
    with ThreadPoolExecutor(3) as pool:
        return dict(zip(WORLDS, pool.map(
            lambda c: everything_an_arm_can_see(labs[c], cases[c], folders[c]), WORLDS)))


@pytest.mark.parametrize("case_id", WORLDS)
def test_no_leak_in_anything_an_arm_sees(case_id, cases, sights):
    docs, case = notes(), cases[case_id]
    assert len(docs) > 5
    assert scan(case, case=case, docs=docs) == []
    outputs, feedback, _ = sights[case_id]
    for output in outputs:
        assert scan(output, case=case, docs=docs) == [], output
    assert scan(feedback, case_text=False, docs=docs) == []
    assert feedback.failed == (CheckCode.VERDICT,)  # not the hidden RULE
    assert "PRIVATE DETAIL" not in json.dumps(to_json([outputs, feedback]))


def test_shared_texts_do_not_leak():
    texts = [API_REFERENCE, *FEEDBACK_TEXT.values(), json.dumps(tool_definitions())]
    for text in texts:
        assert scan(text, case_text=False, docs=notes()) == []


def test_the_scan_finds_planted_leaks(cases):
    planted = ["see #2672", "a software bug", "rule_intact", "date_a", "limit_worlds",
               "/Users/someone/x", "http://127.0.0.1:80", "fixed in the new version",
               "gate measurement: durability", "/var/folders/zz/app-abc123x"]
    for text in planted:
        assert scan({"x": [text]}, case=cases["case-rbyo"]), text
    note = "one two three four five six seven eight nine"
    assert scan(note, docs=[note])


@pytest.mark.parametrize("case_id", WORLDS)
def test_state_dump_is_complete_and_uses_one_recipe(case_id, cases):
    case = cases[case_id]
    text = json.dumps(to_json(case))
    assert '"truncated"' not in text and "one page of" not in text
    assert case.now == "2026-12-16T15:00:00Z"
    assert set(case.server_settings) == set(cases["case-qvte"].server_settings)
    views = sum(len(v) for k, v in case.state.items() if k.endswith("/views"))
    assert views == sum(k.endswith("/tasks") for k in case.state) > 0


def test_nothing_outside_imports_the_scorer_and_arms_stay_in_core():
    def imported(path):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                yield from (a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                yield ("." * node.level) + (node.module or "")
                yield from (f"{node.module}.{a.name}" for a in node.names if node.module)

    for path in (ROOT / "src").rglob("*.py"):
        names = set(imported(path))
        package = path.relative_to(ROOT / "src").parts[0]
        if package != "scorer":
            assert not {n for n in names if n.split(".")[0] in ("scorer", "scoring")}, path
        if package == "arms":
            banned = ("toolbox", "runner", "gate", "worlds", "vikunja_env", "core.world",
                      "core.compare", "core.leaks")
            assert not {n for n in names if n.startswith(banned)}, path


# --- behaviour ----------------------------------------------------------------------

def test_experiments_are_independent_and_predictions_come_first(make):
    tools = make()
    first = tools.check_symptom(no_project("Brand new"), (VERSION, SETTING))
    assert first.symptom_present is True and first.error is None
    create = Action.api("PUT", "/projects", {"title": "Brand new"})
    result = tools.try_actions((create,), (), (Prediction("h1", False), Prediction("h2", True)),
                               ("/projects",))
    assert "Brand new" in json.dumps(to_json(result.reads["/projects"]))
    assert result.hypothesis_status == {"h1": HypothesisStatus.SUPPORTED,
                                        "h2": HypothesisStatus.OPEN}  # the action wrote the title
    assert result.check_note == ONLY_ECHO
    assert "Brand new" not in json.dumps(to_json(tools.read_state("/projects")))
    kinds = [e["type"] for e in tools.events()]
    assert kinds == ["prediction", "experiment", "prediction", "experiment", "read"]
    assert [r["data"]["for"] for r in tools.raw()] == ["e1", "e2", "read1"]


def test_version_and_config_run_in_order_on_one_copy(make):
    tools = make()
    tools.check_symptom(ALWAYS)
    result = tools.try_version_or_restart(
        Action.version("2.4.0"), (Action.api("PUT", "/projects", {"title": "Kept"}),),
        reads=("/info", "/projects"))
    assert result.reads["/info"].body["version"] == "v2.4.0"
    assert "Kept" in json.dumps(result.reads["/projects"].body)
    assert result.symptom_present is True


def test_side_effects_of_an_incomplete_body_are_shown(make):
    tools = make("case-wkdu")
    project = next(p for p in tools.read_state("/projects").body if p["identifier"] == "CLI")
    path = f"/projects/{project['id']}"
    tools.check_symptom(ALWAYS)
    result = tools.try_actions((Action.api("POST", path, {"title": "Renamed"}),))
    changes = {c["field"]: (c["before"], c["after"]) for c in result.reads["data_changes"]}
    assert changes[f"project[{project['id']}].title"] == ("Client onboarding", "Renamed")
    assert changes[f"project[{project['id']}].identifier"] == ("CLI", "")  # never named
    same = tools.call("try_actions", {"actions": [to_json(Action.api("POST", path, project))]})
    assert same["reads"]["data_changes"] == []
    assert "data_changes" not in tools.try_version_or_restart(Action.restart()).reads


def test_failed_action_measures_nothing_and_changes_no_status(make):
    tools = make()
    tools.check_symptom(ALWAYS, (VERSION,))
    result = tools.try_actions(
        (Action.api("DELETE", "/tasks/999999"), Action.api("PUT", "/projects", {"title": "x"})),
        predictions=(Prediction("h1", False),))
    assert result.symptom_present is None and "action 1 of 2" in result.error
    assert len(result.action_responses) == 1
    assert result.hypothesis_status == {"h1": HypothesisStatus.OPEN}


def test_a_setting_that_stops_the_server_is_a_failed_action_not_a_fault(make):
    tools = make()
    tools.check_symptom(ALWAYS)
    result = tools.try_actions((Action.server_setting("service.timezone", "Mars/Base"),))
    assert result.action_responses[0].status == 400 and result.charged
    assert tools.counts["experiments"] == 2


@pytest.mark.parametrize("ask", [
    lambda t: t.try_actions((Action.version("2.4.0"),)),
    lambda t: t.try_actions((Action.api("POST", "/login", {}),)),
    lambda t: t.try_actions((Action.api("POST", "/%6cogin", {}),)),
    lambda t: t.try_actions((Action.api("PUT", "/projects/1/tasks?a=b c", {}),)),
    lambda t: t.try_actions((), reads=("/x#y",)),
    lambda t: t.try_actions(({"kind": "API"},)),
    lambda t: t.try_actions((), predictions=(Prediction("unknown", True),)),
    lambda t: t.try_version_or_restart(Action.api("DELETE", "/tasks/1")),
    lambda t: t.try_version_or_restart(Action.version("2.3.0")),
    lambda t: t.try_actions((Action.server_setting("service.enabletotp", "false"),)),
    lambda t: t.check_symptom(replace(ALWAYS, present_when=(Condition(0, "summary", Op.EQ, 1),))),
    lambda t: t.check_symptom("not a check"),
    lambda t: t.call("try_actions", None),
    lambda t: t.call("try_actions", {"actions": [{"kind": "WISH"}]}),
    lambda t: t.call("check_symptom", {"chekc": {}}),
])
def test_a_wrong_request_is_turned_back_before_a_copy_starts(make, ask):
    tools = make()
    result = to_json(ask(tools))
    assert result["error"] and result["symptom_present"] is None
    assert not result["charged"] and not result["measurement_failed"]
    assert (tools.counts["experiments"], tools.counts["turned_back"]) == (0, 1)
    assert tools.raw() == []
    assert [e["type"] for e in tools.events()] == ["prediction", "experiment"]


def test_the_case_files_of_the_arm_tests_are_what_the_toolbox_shows_now(cases):
    files = {case.case_id: case for case in load_cases()}
    assert files.keys() == cases.keys()
    for case_id, case in cases.items():
        assert without_stamps(to_json(files[case_id])) == without_stamps(to_json(case))


def test_reads_beyond_the_limit_are_an_error_the_model_sees(make, monkeypatch):
    monkeypatch.setattr("toolbox.tools.MAX_READS", 2)
    tools = make()
    for _ in range(2):
        assert tools.read_state("/user").status == 200
    for _ in range(2):
        output = tools.call("read_state", {"path": "/user"})
        assert output["status"] == 0 and "propose a verdict" in output["body"]["error"]
    assert tools.counts["reads"] == 2 and not tools.finished
    assert tools.check_symptom(ALWAYS).symptom_present is not None


@pytest.mark.parametrize("arguments, claimed", [
    ({"verdict": "SOFTWARE_BUG", "confidence": 1}, "SOFTWARE_BUG"),
    ({"proposal": {"verdict": "two causes", "chosen_id": 3}}, "TWO_CAUSES"),
    ('{"verdict": "MISCONFIGURATION", "hypotheses": [', "MISCONFIGURATION"),
    ({"verdict": "MAYBE"}, None), ({"verdict": ["SOFTWARE_BUG"]}, None), (None, None), ([], None)])
def test_every_attempted_proposal_is_recorded_with_its_verdict(make, arguments, claimed):
    tools = make(gate=FakeGate(CheckCode.GOAL), proposals=1)
    output = tools.call("propose_verdict", arguments)
    assert output["accepted"] is False and "malformed" in output["error"]
    assert "the run is over" in tools.call("propose_verdict", arguments)["error"]
    tried, late = [e["data"] for e in tools.events() if e["type"] in ("proposal", "refused")]
    assert tried["claimed_verdict"] == late["claimed_verdict"] == claimed
    assert tried["malformed"] in (arguments, {"proposal": arguments})
    assert late["reason"] == "the run is over"


@pytest.mark.parametrize("budgets", [(10, 2), (3, 1)])
def test_budgets_are_enforced(make, budgets):
    tools = make(gate=FakeGate(CheckCode.GOAL), experiments=budgets[0], proposals=budgets[1])
    for _ in range(MAX_TURNED_BACK + budgets[0]):
        tools.call("try_actions", {})  # malformed: at first free, then charged
    with pytest.raises(BudgetExceeded):
        tools.check_symptom(ALWAYS)
    assert "no experiments left" in tools.call("try_actions", {"actions": []})["error"]
    for left in reversed(range(budgets[1])):
        feedback = tools.propose_verdict(PROPOSAL)
        assert (feedback.accepted, feedback.proposals_left) == (False, left)
    assert tools.finished and tools.accepted is None
    with pytest.raises(BudgetExceeded):
        tools.propose_verdict(PROPOSAL)
    with pytest.raises(BudgetExceeded):
        tools.read_state("/user")


def test_accepted_proposal_ends_the_run_and_the_gate_gets_the_ledger(make):
    gate = FakeGate()
    tools = make(gate=gate)
    output = tools.call("propose_verdict", to_json(PROPOSAL))
    assert output["accepted"] and output["budget_left"] == {"experiments": 10, "proposals": 1}
    assert tools.finished and tools.accepted == PROPOSAL
    assert gate.ledgers[0] is not None


def test_arm_without_experiments(make):
    gate = FakeGate(CheckCode.FORM)
    tools = make(gate=gate, experiments=0, proposals=1, investigates=False)
    with pytest.raises(BudgetExceeded):
        tools.read_state("/user")
    with pytest.raises(BudgetExceeded):
        tools.check_symptom(ALWAYS)
    tools.propose_verdict(PROPOSAL)
    assert gate.ledgers == [None]


def test_without_a_gate_the_verdict_goes_out_and_says_so(make):
    tools = make(gate=None, experiments=0, proposals=1, investigates=False)
    assert tools.propose_verdict(PROPOSAL).accepted
    assert tools.events()[-1]["data"]["gated"] is False


@pytest.mark.parametrize("ask", [lambda t: t.check_symptom(ALWAYS),
                                 lambda t: t.read_state("/user")])
def test_a_copy_that_never_starts_ends_the_run_as_infrastructure(make, ask):
    tools = make(lab=BrokenLab())
    with pytest.raises(RunAborted) as error:
        ask(tools)
    assert error.value.reason == "environment_fault"
    with pytest.raises(RunAborted):  # stays that way
        tools.propose_verdict(PROPOSAL)
    kinds = [e["type"] for e in tools.events()]
    assert kinds.count("fault") == 2 and kinds[-1] == "abort" and "experiment" not in kinds


def test_a_copy_that_starts_at_the_second_try_costs_nothing_extra(make, labs):
    class LateLab(BrokenLab):
        world, refs, failures = labs["case-rbyo"].world, labs["case-rbyo"].refs, 1

        def fresh_copy(self):
            self.failures -= 1
            return super().fresh_copy() if self.failures == 0 else labs["case-rbyo"].fresh_copy()

    result = make(lab=LateLab()).check_symptom(ALWAYS)
    assert result.symptom_present is True and result.charged and not result.repeated


def test_a_copy_that_breaks_down_after_an_action_is_a_paid_failure(make, labs):
    """What an arm's request can cause must not come back as a refund."""
    class DyingLab(FlakyLab):
        @contextmanager
        def fresh_copy(self):
            with self.lab.fresh_copy() as copy:
                def apply(action):
                    raise EnvironmentFault("server exited: /private/tmp/secret-place")
                copy.apply = apply
                yield copy

    tools = make(lab=DyingLab(labs["case-rbyo"], "", LOCKED, 0))
    tools.check_symptom(ALWAYS, (VERSION,))
    result = tools.try_version_or_restart(Action.restart(), (), (), (Prediction("h1", True),))
    assert result.measurement_failed and result.charged and tools.counts["experiments"] == 2
    assert result.hypothesis_status == {"h1": HypothesisStatus.OPEN}
    assert "secret-place" not in json.dumps(to_json(result)) and tools.aborted is None


# --- failed measurements --------------------------------------------------------

@pytest.mark.parametrize("answer", BAD_ANSWERS)
@pytest.mark.parametrize("times", [1, 2])
def test_a_broken_answer_in_the_check_refutes_nothing(make, labs, answer, times):
    lab = FlakyLab(labs["case-rbyo"], "/info", answer, 0)
    tools = make(lab=lab)
    tools.check_symptom(OLD_VERSION, (VERSION, SETTING))
    lab.left = times
    result = tools.try_actions(SETTING.remedy.actions, (),
                               (Prediction("h1", True), Prediction("h2", False)))
    failed = [e["data"] for e in tools.events() if e["type"] == "measurement_failed"]
    last = tools.events()[-1]["data"]
    assert len(failed) == times and failed[0]["repeated"] and result.repeated
    assert [(e["data"]["for"], e["data"]["attempt"]) for e in tools.raw()[1:]] == [
        ("e2", 1), ("e2", 2)]
    if times == 1:  # the free second copy gave a real answer
        assert result.symptom_present is True and tools.counts["experiments"] == 2
        later = tools.try_version_or_restart(Action.version("2.4.0"))  # now the check counts
        assert later.hypothesis_status == {"h1": HypothesisStatus.SUPPORTED,
                                           "h2": HypothesisStatus.REFUTED}
        assert result.charged and not result.measurement_failed
    else:
        assert result.symptom_present is None and "measurement failed" in result.error
        assert set(result.hypothesis_status.values()) == {HypothesisStatus.OPEN}
        assert tools.counts["experiments"] == 2  # never given back
        assert result.measurement_failed and result.charged
        assert last["result"]["measurement_failed"] and last["result"]["charged"]
        assert scan(result) == []


@pytest.mark.parametrize("path, method", [("/projects", "PUT"), ("/labels", "GET")])
def test_a_locked_database_during_an_action_or_a_dump_is_no_evidence(make, labs, path, method):
    """/labels is only read by the world's dump of the user data."""
    lab = FlakyLab(labs["case-rbyo"], path, LOCKED, 0, method)
    tools = make(lab=lab)
    tools.check_symptom(no_project("New one"), (VERSION,))
    create = (Action.api("PUT", "/projects", {"title": "New one"}),)
    for times in (1, 2):
        lab.left = times
        result = tools.try_actions(create, (), (Prediction("h1", times != 1),))
        assert (result.symptom_present, tools.counts["experiments"]) == (
            (False, 2) if times == 1 else (None, 3))
        assert ("data_changes" in result.reads) == (times == 1)
    assert result.hypothesis_status == {"h1": HypothesisStatus.SUPPORTED}


def test_refusals_stay_the_arms_own_and_are_not_repeated(make):
    tools = make()
    tools.check_symptom(ALWAYS)
    result = tools.try_actions((Action.api("PUT", "/projects", {}),))
    assert 400 <= result.action_responses[0].status < 500
    assert tools.counts["experiments"] == 2 and len(tools.raw()) == 2
    assert result.charged and not result.measurement_failed


def test_a_request_that_always_breaks_the_server_is_paid_every_time(make, labs):
    tools = make(lab=FlakyLab(labs["case-rbyo"], "/user", LOCKED, 99), experiments=2)
    for used in (1, 2):
        result = tools.check_symptom(ALWAYS)
        assert result.measurement_failed and result.charged
        assert tools.counts["experiments"] == used
    with pytest.raises(BudgetExceeded):
        tools.check_symptom(ALWAYS)


def test_no_experiment_is_ever_refunded():
    for path in (ROOT / "src").rglob("*.py"):
        if path.name != "logic.py":
            assert "refund_experiment" not in path.read_text(encoding="utf-8"), path


def test_a_read_is_repeated_once(make, labs):
    tools = make(lab=FlakyLab(labs["case-rbyo"], "/user", LOCKED, 1))
    assert tools.read_state("/user").status == 200
    tools = make.again(lab=FlakyLab(labs["case-rbyo"], "/user", LOCKED, 2))
    assert tools.read_state("/user").status == 500


def test_an_unjudged_proposal_is_given_back_a_limited_number_of_times(make):
    gate = FakeGate(CheckCode.MEASUREMENT)
    tools = make(gate=gate, proposals=1)
    feedback = tools.propose_verdict(PROPOSAL)
    assert feedback.failed == (CheckCode.MEASUREMENT,) and feedback.proposals_left == 1
    assert not tools.finished and tools.unjudged
    assert to_json(feedback)["failed"] == ["MEASUREMENT"]
    gate.failing = (CheckCode.GOAL,)
    assert tools.propose_verdict(PROPOSAL).proposals_left == 0
    assert tools.finished and not tools.unjudged

    tools = make.again(gate=FakeGate(CheckCode.MEASUREMENT))
    tools.propose_verdict(PROPOSAL)
    with pytest.raises(RunAborted) as error:
        tools.propose_verdict(PROPOSAL)
    assert error.value.reason == "gate_measurement" and tools.counts["proposals"] == 0


def test_an_arm_without_experiments_cannot_use_a_returned_proposal(make):
    tools = make(gate=FakeGate(CheckCode.MEASUREMENT), experiments=0, proposals=1,
                 investigates=False)
    with pytest.raises(RunAborted, match="gate_measurement"):
        tools.propose_verdict(PROPOSAL)


def test_the_draft_reply_is_kept_apart_as_unverified(make):
    tools = make(gate=FakeGate())
    tools.propose_verdict(replace(PROPOSAL, draft_reply="Trust me."))
    (event,) = [e["data"] for e in tools.events() if e["type"] == "proposal"]
    assert event["unverified_draft_reply"] == "Trust me."
    assert "draft_reply" not in event["proposal"]


def test_a_crashing_gate_aborts_instead_of_rejecting(make):
    class CrashingGate:
        def evaluate(self, *_):
            raise KeyError("x")

    with pytest.raises(RunAborted) as error:
        make(gate=CrashingGate()).propose_verdict(PROPOSAL)
    assert error.value.reason == "gate_error"


def test_long_answers_are_marked(make):
    tools = make()
    body = tools.read_state("/docs.json").body
    assert body["truncated"] is True and body["total_chars"] > 20_000
    page = tools.read_state("/projects/2/tasks?per_page=2")
    assert isinstance(page.body, list) and "one page of" in page.notes[0]


def test_secrets_reach_neither_the_arm_nor_the_record(make, tmp_path):
    add_secrets("s3cr3t-synthetic-value")
    tools = make()
    tools.check_symptom(ALWAYS)
    result = tools.try_actions(
        (Action.api("PUT", "/projects", {"title": "s3cr3t-synthetic-value"}),),
        reads=("/projects",))
    assert "[REDACTED]" in json.dumps(to_json(result))
    for name in ("events.jsonl", "raw.jsonl"):
        assert "s3cr3t" not in (tmp_path / name).read_text()


def test_definitions_name_exactly_the_five_tools():
    assert [d["function"]["name"] for d in tool_definitions()] == list(TOOL_NAMES)
    assert len(TOOL_NAMES) == 5


def test_the_untouched_data_never_changes(labs, sights):
    for lab in labs.values():
        assert lab.current_fingerprint() == lab.fingerprint


# --- what the arms read -----------------------------------------------------

def test_gate_details_reach_the_arm_as_fields(make):
    """The names K1 and K4 read, from the real toolbox and GateResult."""
    checks = tuple(GateCheck(c, False) for c in
                   (CheckCode.DATA, CheckCode.MINIMAL, CheckCode.OTHER_TIMES))
    result = GateResult(Verdict.SOFTWARE_BUG, checks, changed_fields=("project.position",),
                        unneeded_fields=("project.title",))

    class Gate:
        def evaluate(self, case, proposal, ledger):
            return result

    output = make(gate=Gate()).call("propose_verdict", to_json(PROPOSAL))
    assert output["failed"] == ["DATA", "MINIMAL", "OTHER_TIMES"]
    assert output["changed_fields"] == ["project.position"]
    assert output["unneeded_fields"] == ["project.title"]
    result = replace(result, checks=(GateCheck(CheckCode.GOAL, False),))
    output = make.again(gate=Gate()).call("propose_verdict", to_json(PROPOSAL))
    assert output["changed_fields"] == output["unneeded_fields"] == []


def test_the_arms_read_only_names_that_the_tools_deliver():
    from arms.common import _ALWAYS_KEPT
    from toolbox import ToolFeedback, ToolResult

    told = {f.name for kind in (ToolResult, ToolFeedback, ApiResponse) for f in fields(kind)}
    own = {"budget_left", "model_calls_left", "notice"}  # call() and K4 add these
    assert _ALWAYS_KEPT - own <= told


def test_a_breakdown_that_depends_on_the_remedy_is_no_free_oracle(make, labs):
    """Audit E6: a task's assignees answer 500 only if the task exists, so the check
    breaks exactly when the remedy works."""
    refs = labs["case-hzmo"].refs
    with labs["case-hzmo"].fresh_copy() as copy:
        new = max(t["id"] for t in copy.request("GET", "/tasks?per_page=200").body) + 1
    project = refs["board"].split("/")[2]
    check = SymptomCheck("no new card", (
        ApiCall("PUT", f"/projects/{project}/tasks", {"title": "x", "bucket_id": refs["column"]}),
        ApiCall("GET", f"/tasks/{new}/assignees")), (Condition(0, "status", Op.NE, 201),))
    raised = Action.api("POST", f"{refs['board']}/buckets/{refs['column']}",
                        {"title": "Doing", "position": 200, "limit": 0})
    tools = make("case-hzmo")
    assert tools.check_symptom(check).symptom_present is True
    for used in (2, 3):
        result = tools.try_actions((raised,))
        assert result.measurement_failed and result.charged and result.repeated
        assert result.symptom_present is None and tools.counts["experiments"] == used


# --- a rejected form says which field ------------------------------------------------

def _proposal(**changes):
    return replace(PROPOSAL, **changes)


SAME = replace(SETTING, id="h3", implies=Verdict.TWO_CAUSES, remedy=VERSION.remedy)
OLD = replace(VERSION, id="h4", remedy=Remedy((Action.version("2.3.0"),)))
FORMS = {
    "ids": (_proposal(hypotheses=(VERSION, replace(SETTING, id="h1"))), "hypotheses: two entries"),
    "chosen": (_proposal(chosen_id="h9"), "chosen_id: not the id"),
    "rival": (_proposal(rival_id="h9"), "rival_id: not the id"),
    "implies": (_proposal(verdict=Verdict.TWO_CAUSES), "hypotheses[0].implies: differs"),
    "rival implies": (_proposal(rival_id="h1"), "hypotheses[0].implies: allowed for the rival"),
    "same thing": (_proposal(hypotheses=(VERSION, SAME), rival_id="h3"),
                   "hypotheses[1].remedy: changes the same thing"),
    "version": (_proposal(hypotheses=(SETTING, OLD), chosen_id="h4", rival_id="h2"),
                "hypotheses[1].remedy.actions[0].value: this version is already installed, "
                "allowed: 2.4.0"),
}


@pytest.mark.parametrize("name", FORMS)
def test_a_form_rejection_names_the_field_for_every_arm(make, cases, name):
    """The real gate rejects before it starts a copy. K1 and K4 have two
    proposals, K3 has one; each such rejection costs one."""
    proposal, expected = FORMS[name]
    assert proposal.problems(cases["case-rbyo"])
    texts = []
    for number, options in enumerate(({}, {"experiments": 0, "proposals": 1, "investigates": False})):
        gate = CodeGate(None)
        tools = make(gate=gate, **options) if not number else make.again(gate=gate, **options)
        before = tools.counts["proposals"]
        typed = tools.propose_verdict(proposal)
        assert typed.failed == (CheckCode.FORM,) and tools.counts["proposals"] == before + 1
        assert gate.copies == 0
        texts.append(typed.messages)
        if not number:
            assert tuple(tools.call("propose_verdict", to_json(proposal))["messages"]) == typed.messages
    assert expected in texts[0][0] and texts[0] == texts[1]


def test_form_texts_exist_exactly_when_the_form_is_wrong(cases):
    case = cases["case-rbyo"]
    assert form_problems(PROPOSAL, case) == []
    for verdict in (Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES):
        # The same mistake reads the same whatever the verdict is.
        one, two = replace(VERSION, implies=verdict), replace(SETTING, implies=verdict)
        assert form_problems(_proposal(verdict=verdict, hypotheses=(one, two)), case) == [
            "hypotheses[1].implies: allowed for the rival hypothesis: a definite value "
            "other than verdict"]


def test_form_repairs_give_back_only_what_the_gate_never_measured(make):
    options = {"experiments": 0, "investigates": False, "form_repairs": 2}
    tools = make(gate=CodeGate(None), **options)
    same = _proposal(hypotheses=(VERSION, SAME), rival_id="h3")
    typed = tools.propose_verdict(same)
    assert typed.failed == (CheckCode.FORM,) and typed.proposals_left == 2
    assert "changes the same thing" in typed.messages[0]
    output = tools.call("propose_verdict", {"verdict": "SOFTWARE_BUG", "hypotheses": "x"})
    assert output["budget_left"]["proposals"] == 2 and "received text" in output["error"]
    assert tools.propose_verdict(same).proposals_left == 1  # no repair left: it counts
    assert tools.counts["form_repairs"] == 2
    told = [e["data"] for e in tools.events() if e["type"] == "gate_feedback"]
    assert [t.get("refunded", False) for t in told] == [True, True, False]
    assert len([e for e in tools.events() if e["type"] == "proposal"]) == 3  # every claim is kept
    tools = make.again(gate=FakeGate(CheckCode.GOAL), **options)
    assert tools.propose_verdict(PROPOSAL).proposals_left == 1  # a measured rejection counts


class ScriptedModel:
    """FAKE model in front of the real toolbox, with the call limit of the arm."""

    def __init__(self, tools, replies, calls):
        self.tools, self.replies, self.calls_left = tools, list(replies), calls
        self.tool_definitions, self.asked = tool_definitions(), []

    def chat(self, messages, tools=None, tool_choice=None):
        self.asked, self.calls_left = messages, self.calls_left - 1
        return self.replies.pop(0)

    def run_tool(self, call):
        return json.dumps(self.tools.call(call.name, call.arguments))


GOOD = to_json(PROPOSAL)
EMPTY = {**GOOD, "hypotheses": [GOOD["hypotheses"][0], {**GOOD["hypotheses"][1], "remedy": {
    "actions": [{"kind": "API", "call": {"method": "POST", "path": "/user", "body": {}}}]}}]}
MISTAKES = [
    EMPTY, {"verdict": "MAYBE"}, "text", to_json(_proposal(hypotheses=(VERSION, SAME), rival_id="h3")),
    {**GOOD, "confidence": 1}, {**GOOD, "chosen_id": "h9"}, EMPTY]


@pytest.mark.parametrize("sent, left, repairs", [
    (MISTAKES, [2, 2, 2, 2, 1, 0], 4),  # four are free, then each costs a proposal
    ([EMPTY, GOOD, *MISTAKES[1:4], GOOD], [2, 1, 1, 1, 1, 0], 4),  # content always costs one
    ([GOOD, EMPTY, GOOD], [1, 1, 0], 1)])
def test_k3b_and_k4_account_for_the_same_proposals_in_the_same_way(make, sent, left, repairs):
    seen = {}
    for name, arm, build in (("k3b", k3b, make), ("k4", k4, make.again)):
        policy, gate = POLICIES[name], FakeGate(CheckCode.GOAL)
        tools = build(gate=gate, experiments=policy.experiments, proposals=policy.proposals,
                      investigates=policy.experiments > 0, form_repairs=policy.form_repairs)
        llm = ScriptedModel(tools, [
            reply('{"verdict": "MAYBE"}') if arguments == "text"
            else reply(calls=[("propose_verdict", arguments)]) for arguments in sent], policy.llm_calls)
        arm.run(tools._case, tools, llm)
        told = [json.loads(m["content"]) for m in llm.asked[2:] if m["role"] != "assistant"]
        told = told[:len(left) - 1]  # after the last one no model call follows
        for answer in told:
            del answer["model_calls_left"], answer["budget_left"]["experiments"]
        feedback = [e["data"] for e in tools.events() if e["type"] == "gate_feedback"]
        assert [f["feedback"]["proposals_left"] for f in feedback] == left
        assert tools.counts["form_repairs"] == repairs and tools.finished
        assert policy.llm_calls - llm.calls_left == len(left)  # each one costs a model call
        assert len(gate.ledgers) == sent[:len(left)].count(GOOD) + (sent is MISTAKES)
        seen[name] = told, feedback
    assert seen["k3b"] == seen["k4"]
    assert {a["notice"] for a in seen["k4"][0]} == ({MALFORMED} if sent is MISTAKES else
                                                    {MALFORMED, REJECTED})


@pytest.mark.parametrize("sent, codes, answers", [
    ([GOOD, GOOD], [CheckCode.MEASUREMENT, None], 2),  # one failed measurement is no result
    (['Nothing is proven. {"verdict": "NOT_PROVEN"}'], [], 1),
    ([{"verdict": "NOT_PROVEN"}], [], 1)])
def test_k3b_and_k4_end_in_the_same_way(make, sent, codes, answers):
    for name, arm, build in (("k3b", k3b, make), ("k4", k4, make.again)):
        policy, gate = POLICIES[name], FakeGate()
        gate.evaluate = lambda *_, left=list(codes): GateResult(
            Verdict.SOFTWARE_BUG, (GateCheck(c, False) if (c := left.pop(0)) else GateCheck(CheckCode.GOAL, True),))
        tools = build(gate=gate, experiments=policy.experiments, proposals=policy.proposals,
                      investigates=policy.experiments > 0, form_repairs=policy.form_repairs)
        llm = ScriptedModel(tools, [reply(s) if isinstance(s, str) else reply(
            calls=[("propose_verdict", s)]) for s in sent], policy.llm_calls)
        arm.run(tools._case, tools, llm)
        assert policy.llm_calls - llm.calls_left == answers and tools.counts["proposals"] == 1
        assert tools.accepted.verdict.value == (sent[0]["verdict"] if isinstance(sent[0], dict)
                                                else "NOT_PROVEN")
        if codes:
            told = json.loads(next(m for m in llm.asked[2:] if m["role"] == "tool")["content"])
            assert told["notice"] == GATE_MEASUREMENT


def test_the_audits_attack_on_a_refutation_fails_on_real_copies(make):
    """A condition that changes nothing, the same experiment again, the prediction
    turned round. The real gate gets the real ledger and rejects."""
    tools = make(gate=CodeGate(None))
    same = SymptomCheck("a project is missing", (ApiCall("GET", "/projects"),), (
        Condition(0, "body", Op.LEN_EQ, len(tools.read_state("/projects").body)),))
    tools.check_symptom(same, (VERSION, SETTING))
    create = Action.api("PUT", "/projects", {"title": "Brand new"})
    upgrade = Action.version("2.4.0")
    tools.try_version_or_restart(upgrade, (), (), (Prediction("h1", False), Prediction("h2", True)))
    assert tools.try_actions((create,)).hypothesis_status["h1"] is HypothesisStatus.REFUTED
    tools.check_symptom(replace(same, present_when=(
        *same.present_when, Condition(0, "status", Op.EQ, 200))))
    again = tools.try_version_or_restart(upgrade, (), (), (Prediction("h1", True),))
    assert again.symptom_present is True
    assert tools.try_actions((create,)).hypothesis_status["h1"] is HypothesisStatus.REFUTED
    assert tools.propose_verdict(PROPOSAL).failed == (CheckCode.HYPOTHESIS,)


def test_both_arms_are_told_the_rule_that_the_policy_sets():
    assert POLICIES["k3b"].form_repairs == POLICIES["k4"].form_repairs == 4
    assert "up to 4 times" in FORM_RULE
    assert all(FORM_RULE in arm.PROMPTS["system"] for arm in (k3b, k4))


def test_the_reason_of_a_hypothesis_rejection_is_the_arms_own_record(make):
    tools = make(gate=CodeGate(None))
    tools.check_symptom(ALWAYS, (VERSION, SETTING))
    feedback = tools.propose_verdict(PROPOSAL)
    assert feedback.failed == (CheckCode.HYPOTHESIS,)
    assert "never tested" in feedback.messages[0]


def test_a_malformed_proposal_says_so_in_the_same_place(make):
    tools = make(gate=FakeGate())
    output = tools.call("propose_verdict", {"verdict": "SOFTWARE_BUG", "hypotheses": "x"})
    assert output["failed"] == ["FORM"] and "hypotheses: received text" in output["messages"][0]
    assert output["budget_left"]["proposals"] == 1
