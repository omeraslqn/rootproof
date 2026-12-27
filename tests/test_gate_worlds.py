"""The decisive proposals on real copies of all five worlds, one round.

The full matrix is `scripts/verify_gate.py`; this runs its repeated part: the
correct proposals, both shams, the junk remedy and the partial body.
"""

import copy as copying
import json
import sys
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from core import Action, ApiResponse, Budget, CheckCode, RunRecord, Tag, to_json
from core.compare import is_derived, undeclared_changes
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
from toolbox.tools import ArmToolbox

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from verify_gate import (  # noqa: E402
    BUG, MAKERS, MAX_COPIES, NEWER, SETTING, TWO, TZ, WORLDS, Trial, build, run_world)


@pytest.mark.parametrize("key", list(WORLDS))
def test_decisions_on_real_copies(key, tmp_path):
    rows = run_world(key, 2, tmp_path)  # from round 2 on only the repeated part
    assert rows and [r for r in rows if r["unexpected"]] == []
    assert any(r["accepted"] for r in rows)


class FlakyLab:
    """Real copies whose server "fails" while the probe runs: the first
    `failures` of them that were `wanted`."""

    def __init__(self, lab, wanted, failures):
        self.world, self.refs, self._lab = lab.world, lab.refs, lab
        self.wanted, self.failures = wanted, failures

    @contextmanager
    def fresh_copy(self):
        lab = copying.copy(self._lab)
        lab.world = self.world  # the gate may have shifted the clock
        with lab.fresh_copy() as copy:
            yield FlakyCopy(self, copy)


class FlakyCopy:
    def __init__(self, lab, copy):
        self._lab, self._copy, self._applied, self._fails = lab, copy, [], False

    def apply(self, action):
        self._applied.append(action)
        return self._copy.apply(action)

    def request(self, method, path, body=None):
        if method != "GET" and not self._fails and self._lab.failures > 0:
            if self._lab.wanted(self._applied):
                self._lab.failures -= 1
                self._fails = True
        return ApiResponse(500, {"message": "Internal Server Error"}) if self._fails else (
            self._copy.request(method, path, body))


@pytest.mark.parametrize("key,trial_name", [
    ("W1", "correct: 2.4.0"), ("W2", "correct: move both cards"),
    ("W3", "correct: identifier + 2.4.0"), ("W4", "correct: 2.4.0"),
    ("W5", "correct: profile New York")])
def test_failed_measurements_on_real_copies(key, trial_name):
    """One failure is repeated away; a lasting one stops the verdict, at the
    untouched copy, at each control and at the remedy."""
    with SeededLab(WORLDS[key]) as lab:
        case = build_case(lab)
        trial = next(t for t in MAKERS[key](lab) if t.name == trial_name)
        proposal, _ = build(trial, lab)
        remedy = list(trial.remedy)
        for wanted in ([], ["RESTART"], ["VERSION"], remedy):
            def matches(applied, wanted=wanted):
                return applied == wanted or [a.kind.value for a in applied] == wanted

            once = CodeGate(FlakyLab(lab, matches, 1), workers=MAX_COPIES).evaluate(case, proposal, None)
            assert once.accepted, (wanted, once.checks)
            always = CodeGate(FlakyLab(lab, matches, 99), workers=MAX_COPIES).evaluate(case, proposal, None)
            assert [c.code for c in always.checks] == [CheckCode.MEASUREMENT], wanted


class SameFaultLab:
    """A newer version that still has the fault: the step restarts the old one."""

    def __init__(self, lab):
        self.world, self.refs, self._lab = lab.world, lab.refs, lab

    @contextmanager
    def fresh_copy(self):
        lab = copying.copy(self._lab)
        lab.world = self.world
        with lab.fresh_copy() as copy:
            plain = copy.apply
            copy.apply = lambda a: plain(Action.restart() if a.tag is Tag.VERSION else a)
            yield copy


@pytest.mark.parametrize("key,name,remedy,code", [
    ("W4", "server GMT", "GMT", CheckCode.FACTS),
    ("W4", "profile Honolulu", {"timezone": "Pacific/Honolulu"}, CheckCode.FACTS),
    ("W5", "profile Bogota", {"timezone": "America/Bogota"}, CheckCode.FACTS),
    ("W5", "profile New York", {"timezone": "America/New_York"}, None)])
def test_a_setting_that_makes_up_for_a_lasting_fault(key, name, remedy, code):
    """Everything but the fact passes, so only the fact tells them apart."""
    with SeededLab(WORLDS[key]) as lab:
        with lab.fresh_copy() as copy:
            settings = copy.request("GET", "/user").body["settings"]
        action = (Action.server_setting(TZ, remedy) if isinstance(remedy, str) else
                  Action.api("POST", "/user/settings/general", {**settings, **remedy}))
        proposal, _ = build(Trial(name, SETTING, (action,), (NEWER,), rival_implies=BUG), lab)
        result = CodeGate(SameFaultLab(lab), workers=MAX_COPIES).evaluate(
            build_case(lab), proposal, None)
        assert [c.code for c in result.checks if not c.passed] == ([code] if code else [])
        assert result.feedback(1).failed == ((CheckCode.VERDICT,) if code else ())


def test_no_fact_reaches_an_arm(tmp_path):
    """Everything the toolbox gives an arm, and its own two records, stay the
    same whether a world declares facts, none, or facts that break."""
    def broken(refs):
        raise ValueError("CANARY")

    def breaks(value):
        raise ValueError(f"CANARY {value}")

    seen = []
    with SeededLab(WORLDS["W5"]) as lab:
        world = lab.world
        for number, facts in enumerate((
                world.facts, lambda refs: {}, broken,
                lambda refs: {"user.settings.timezone": breaks, "server.CANARY": breaks})):
            lab.world = replace(world, facts=facts)
            case = build_case(lab)
            with lab.fresh_copy() as copy:
                settings = copy.request("GET", "/user").body["settings"]
            bogota = Action.api("POST", "/user/settings/general", {
                **settings, "timezone": "America/Bogota"})
            proposal, _ = build(Trial("x", SETTING, (bogota,), (NEWER,)), lab)
            files = [tmp_path / f"{number}_{name}.jsonl" for name in ("events", "raw", "gate")]
            with RunRecord(files[0]) as events, RunRecord(files[1]) as raw, \
                    RunRecord(files[2]) as record:
                tools = ArmToolbox(
                    lab=lab, case=case, gate=CodeGate(lab, record, workers=MAX_COPIES),
                    budget=Budget(0, 2), events=events, raw=raw, investigates=False)
                told = tools.propose_verdict(proposal)
                wrong = tools.call("propose_verdict", {"nonsense": 1})
            assert told.failed == (CheckCode.VERDICT,)
            seen.append(json.dumps(to_json([case, told, wrong])))
            for file in files[:2]:
                assert "CANARY" not in file.read_text()
            assert "CANARY" not in seen[-1] and "FACTS" not in seen[-1]
    assert len(set(seen)) == 1


def _place(lab):
    """The rival of the numbering world: the correct trial's own one."""
    return next(t for t in MAKERS["W3"](lab) if t.name == "correct: identifier + 2.4.0").rival


@pytest.mark.parametrize("field,old,new", [
    ("title", "2026-12-27T12:00:00+03:00", "2026-12-27T09:00:00Z"),
    ("description", "<absent>", "x")])
def test_customer_text_that_looks_like_a_marker_is_protected(field, old, new):
    """The step that the numbering needs also rewrites a text of the project."""
    world = WORLDS["W3"]

    def seed(app):
        refs = world.seed(app)
        path = "/projects/%d" % refs["project"]
        project = app.request("GET", path).body
        assert app.request("POST", path, {**project, field: old}).status == 200
        return refs

    with SeededLab(replace(world, seed=seed)) as lab:
        case = build_case(lab)
        path = "/projects/%d" % lab.refs["project"]
        with lab.fresh_copy() as copy:
            project = copy.request("GET", path).body
        assert project[field] == old
        for text, code in ((old, None), (new, CheckCode.DATA)):
            name = Action.api("POST", path, {**project, "identifier": "WRF", field: text})
            proposal, _ = build(Trial("x", TWO, (name, NEWER), _place(lab), rival_implies=SETTING),
                                lab)
            result = CodeGate(lab, workers=MAX_COPIES).evaluate(case, proposal, None)
            assert result.accepted == (code is None), result.checks
            if code:
                assert result.changed_fields == ("project." + field,)
                assert code in result.feedback(1).failed


def test_everything_a_real_put_creates_belongs_to_its_answer():
    with SeededLab(WORLDS["W3"]) as lab, lab.fresh_copy() as copy:
        project = "/projects/%d" % lab.refs["project"]
        task = copy.request("GET", project + "/tasks").body[0]["id"]
        board = next(v["id"] for v in copy.request("GET", project + "/views").body
                     if v["view_kind"] == "kanban")
        before = lab.world.dump(copy)
        stranger = ApiResponse(201, {"id": 10**6})
        for path, body in (
                ("/projects", {"title": "n"}), (project + "/duplicate", {"parent_project_id": 0}),
                (project + "/tasks", {"title": "n"}), ("/labels", {"title": "n"}),
                (project + "/views", {"title": "n", "view_kind": "kanban",
                                      "bucket_configuration_mode": "manual"}),
                (f"{project}/views/{board}/buckets", {"title": "n"}),
                (f"/tasks/{task}/duplicate", {}),
                ("/filters", {"title": "n", "filters": {"filter": "done = false"}})):
            action = Action.api("PUT", path, body)
            reply = copy.apply(action)
            assert reply.status == 201, (path, reply)
            after = lab.world.dump(copy)
            new = {k for k in after.keys() - before.keys() if not is_derived(k)}
            assert new and not new & undeclared_changes(before, after, [action], [reply]).keys()
            assert new <= undeclared_changes(before, after, [action], [stranger]).keys()
            before = after


def test_an_old_project_that_turns_up_beside_a_put_is_seen():
    """The remedy also takes an unrelated project out of the archive."""
    world = WORLDS["W2"]

    def seed(app):
        refs = world.seed(app)
        old = app.request("PUT", "/projects", {"title": "Old"}).body
        assert app.request("POST", "/projects/%d" % old["id"],
                           {**old, "is_archived": True}).status == 200
        return {**refs, "old": old}

    with SeededLab(replace(world, seed=seed)) as lab:
        trial = next(t for t in MAKERS["W2"](lab) if t.name == "create column + move, one cause")
        old = lab.refs["old"]
        back = Action.api("POST", "/projects/%d" % old["id"], {**old, "is_archived": False})
        for remedy, code in ((trial.remedy, None), ((*trial.remedy, back), CheckCode.DATA)):
            proposal, _ = build(replace(trial, remedy=remedy), lab)
            result = CodeGate(lab, workers=MAX_COPIES).evaluate(build_case(lab), proposal, None)
            assert result.accepted == (code is None), result.checks
            if code:
                assert code in result.feedback(1).failed
                assert "project.title" in result.changed_fields


def test_facts_of_the_old_worlds():
    date = WORLDS["W5"].facts({})["user.settings.timezone"]
    assert [date(z) for z in ("America/New_York", "America/Toronto", "UTC", "America/Bogota",
                              "America/Panama")] == [True, True, False, False, False]
    # Both worlds of a pair say the same, so a fact cannot stand for a verdict.
    assert WORLDS["W4"].facts is WORLDS["W5"].facts and WORLDS["W1"].facts is WORLDS["W2"].facts


def test_only_the_gate_reads_the_facts():
    source = Path(__file__).resolve().parents[1] / "src"
    readers = {p.relative_to(source).parts[0] for p in source.rglob("*.py")
               if ".facts" in p.read_text(encoding="utf-8")}
    assert readers <= {"gate"}
