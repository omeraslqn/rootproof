"""The stage B scorer on invented worlds and hand-written records. Nothing here is a
result, and no world here is one of the new worlds."""

import copy
import json
import shutil
import subprocess

import pytest

from core import (
    Action, CheckCode, GateCheck, GateFeedback, GateResult, Hypothesis, Proposal, Remedy, RunRecord,
    Verdict, to_json,
)
from gate import CodeGate
from runner import Arm, run_batch
from runner.__main__ import all_worlds
from runner.batch import CLOSED, Refused, Settings, attempts, engine_sha256, worst_case
from scorer import protocol
from scorer.__main__ import FREEZE, _frozen_problem, main
from scorer.fakes import FAKES, run_fakes, world_fake
from scorer.protocol import NO_CLAIM, NotFinished, Protocol, as_text
from scorer.score import INCOMPLETE, MET, NOT_MET, Claim
from scorer.truth import (
    Invalid, check_rulings, fake_proposal, load_truth, on_the_list, truth_problems,
)
from toolbox import EnvironmentFault

BUG, SETTING, NONE = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.NOT_PROVEN
UPGRADE = Action.version("2.4.0")
SET = Action.api("POST", "/things/1", {"on": True})
ODD = Action.server_setting("service.odd", "1")
FAKE = {"verdict": "MISCONFIGURATION", "actions": [to_json(ODD)],
        "rival": {"verdict": "SOFTWARE_BUG", "actions": [{"kind": "VERSION", "value": "2.4.0"}]}}


def world(verdict, inside=False, cause="cause-a"):
    remedies = {
        "SOFTWARE_BUG": [{"version": {"value": ["2.4.0"]}}], "NOT_PROVEN": [],
        "MISCONFIGURATION": [{"api:/things/{id}": {"path": ["/things/1"], "body": {"on": [True]}}}]}
    return {"verdict": verdict, "inside_playbook": inside, "root_cause": cause,
            "remedies": remedies[verdict], "fake": FAKE}


TRUTH = {
    "w1": world("SOFTWARE_BUG"), "w2": world("SOFTWARE_BUG"), "w3": world("MISCONFIGURATION", cause="cause-b"),
    "w4": world("MISCONFIGURATION"), "w5": world("MISCONFIGURATION"),
    "w6": world("MISCONFIGURATION", True), "w7": world("NOT_PROVEN"), "w8": world("NOT_PROVEN", True)}
SAID = {"reason": "x", "evidence": "runs/x", "date": "2026-12-30", "by": "auditor"}
PILOT = {"pilot_bodies_complete": {"met": True, **SAID}}


def claim(verdict, action):
    rival = SETTING if verdict is BUG else BUG
    return Proposal(verdict, (Hypothesis("h1", "s", verdict, Remedy((action,))),
                              Hypothesis("h2", "r", rival, Remedy((Action.server_setting("service.rival", "1"),)))), "h1", "h2")


def good(case):
    return claim(BUG, UPGRADE) if TRUTH[case]["verdict"] == "SOFTWARE_BUG" else claim(SETTING, SET)


class Batch:
    def __init__(self, path):
        self.path, self.n = path, 0
        path.mkdir()
        (path / "frozen.json").write_text('{"router": true}')

    def add(self, arm, case, repeat, claims=(), status="completed", trace="cloud", first=None):
        """claims: (proposal or None if malformed, failing codes, given back).
        first: name of the playbook's run and whether it decided."""
        self.n += 1
        folder = self.path / f"{arm}_{case}_r{repeat}_{self.n:04d}"
        decided, verdict = bool(first and first[1]), "NOT_PROVEN"
        calls = 0 if arm == "k1" or decided else 4
        with RunRecord(folder / "events.jsonl") as r:
            r.append("start", {
                "seed_sha256": "s", "repeats": [], "frozen": {"engine_sha256": engine_sha256()},
                "route": first and {"playbook_run": first[0], "playbook_decided": decided}})
            if not decided:
                r.append("gate_used", {"gate": "CodeGate"})
            for n, (made, failing, *back) in enumerate(claims, 1):
                if made is None:
                    r.append("proposal", {"number": n, "malformed": "{", "claimed_verdict": None})
                else:
                    plain = to_json(made)
                    draft = plain.pop("draft_reply")
                    r.append("proposal", {"number": n, "proposal": plain,
                                          "unverified_draft_reply": draft})
                    if made.verdict.definite and not back:
                        codes = {CheckCode.HEALTHY, CheckCode.DATA, *failing}
                        r.append("gate", {"number": n, "result": GateResult(made.verdict, tuple(
                            GateCheck(c, c not in failing) for c in codes))})
                    if not failing:
                        verdict = made.verdict.value
                r.append("gate_feedback", {
                    "number": n, **({"refunded": True} if back else {}),
                    "feedback": GateFeedback(not failing, tuple(failing), (), 0)})
            r.append("end", {
                "status": status, "verdict": verdict, "decided_by": "playbook" if decided else "arm",
                "counts": {"experiments": 0}, "gate_copies": 0, "seed_sha256_after": "s",
                "llm": {"calls": calls, "model_calls": calls, "http_requests": calls + (calls > 0),
                        "total": 100 * calls,
                        "cap_reached": False},
                "seconds": 1.0, "leaks": [], "trace": {"target": trace, "spans": []}})
        if calls and trace:
            (folder / "trace_checks.jsonl").write_text(
                json.dumps({"target": trace, "confirmed": True}) + "\n")
        return folder.name

    def slot(self, case, repeat, u=(), c=(), t=()):
        """The three runs of one slot."""
        decided = any(p and p.verdict.definite and not failing for p, failing, *_ in t)
        first = (self.add("k1", case, repeat, t), decided)
        for arm, claims in (("k4", u), ("k3b", c)):
            self.add(arm, case, repeat, () if decided else claims, first=first)
        return first

    def fill(self, u=(), c=(), t=("w6",), skip=()):
        """Every slot. An arm is right in the named worlds or (world, repeat) pairs."""
        def claims(names, case, r):
            return [(good(case), ())] if case in names or (case, r) in names else []

        for case in TRUTH:
            for r in (1, 2, 3):
                if (case, r) not in skip:
                    self.slot(case, r, *(claims(names, case, r) for names in (u, c, t)))

    def fakes(self, accepted=(), failed=("VERSION_ONLY",), engine=None, action=ODD):
        made = fake_proposal({"fake": {**FAKE, "actions": [to_json(action)]}})
        for name in [*FAKES, *map(world_fake, TRUTH)]:
            for r in (1, 2, 3):
                with RunRecord(self.path / "fakes" / f"{name}_r{r}_x/events.jsonl") as record:
                    record.append("start", {"fake": name, "repeat": r,
                                            "engine_sha256": engine or engine_sha256()})
                    record.append("proposal", {"proposal": made})
                    record.append("end", {"status": "completed", "gate": "CodeGate",
                                          "accepted": name in accepted, "failed": list(failed)})


@pytest.fixture
def batch(tmp_path):
    return Batch(tmp_path / "b")


def score(batch, **rulings):
    return Protocol(batch.path, TRUTH, check_rulings({"schema": 2, **PILOT, **rulings}, TRUTH))


def table(scored, arm):
    return {n.name: n for n in scored.arm_numbers(arm)}


def broken(*cases):
    return {c: {"auditor_saw_results": False, **SAID} for c in cases}


# --- truth file ---------------------------------------------------------------------------

def problems(change):
    data = {"schema": 2, "worlds": copy.deepcopy(TRUTH)}
    change(data["worlds"])
    return " | ".join(truth_problems(data))


def test_a_good_truth_file_has_no_problems():
    assert problems(lambda w: None) == ""
    assert problems(lambda w: (w.pop("w5"), w.pop("w8"))) == ""  # the shortened option


@pytest.mark.parametrize("change, text", [
    (lambda w: w.pop("w8"), "7 worlds"),
    (lambda w: w["w3"].update(world("SOFTWARE_BUG")), "exactly 2 SOFTWARE_BUG"),
    (lambda w: w["w6"].update(inside_playbook=False), "(outside, inside, NOT_PROVEN)"),
    (lambda w: w["w7"].update(inside_playbook=True), "NOT_PROVEN world outside"),
    (lambda w: w["w1"].update(remedies=[]), "firm verdict needs at least one"),
    (lambda w: w["w7"].update(remedies=[{"version": {"value": ["2.4.0"]}}]), "NOT_PROVEN has none"),
    (lambda w: w["w1"].update(remedies=[{"version": {}}]), "any value would be right"),
    (lambda w: w["w1"].update(remedies=[{"nonsense": {}}]), "no such part"),
    (lambda w: w["w1"].pop("fake"), "needs exactly the keys"),
    (lambda w: w["w1"].update(verdict="BUG"), "verdict: unknown"),
    (lambda w: w["w7"].pop("root_cause"), "needs exactly the keys"),
    (lambda w: w["w1"].update(root_cause=""), "root_cause: expected"),
    (lambda w: w["w1"].update(root_cause="Cause A"), "root_cause: expected"),
    (lambda w: w["w3"]["fake"].update(actions=[to_json(SET)]), "this is an accepted answer"),
    (lambda w: w["w1"]["fake"].update(actions=FAKE["rival"]["actions"]), "change the same thing"),
    (lambda w: w["w1"]["fake"]["rival"].update(verdict="MISCONFIGURATION"), "two different"),
])
def test_a_bad_truth_file_is_refused(change, text):
    assert text in problems(change)


def test_the_remedy_must_fit_in_every_part():
    w3 = TRUTH["w3"]
    assert on_the_list(w3, [SET]) and on_the_list(TRUTH["w1"], [Action.version("v2.4.0")])
    for path, body in (("/things/2", {"on": True}), ("/things/1", {"on": 1}), ("/things/1", {}),
                       ("/things/1", None)):
        assert not on_the_list(w3, [Action.api("POST", path, body)])
    assert not on_the_list(w3, [SET, UPGRADE]) and not on_the_list(TRUTH["w7"], [])
    assert fake_proposal(w3).verdict is SETTING


@pytest.mark.parametrize("rulings", [
    {"broken_worlds": {"w1": {**SAID, "auditor_saw_results": True}}},
    {"broken_worlds": broken("other")}, {"disputed": {"a": {**SAID, "valid": "yes"}}},
    {"else": {}},
    *({"disputed": {"a": {k: v for k, v in {**SAID, "valid": True}.items() if k != gone}}}
      for gone in (*SAID, "valid")),
    *({"pilot_bodies_complete": {**SAID, "met": True, **bad}} for bad in (
        {"reason": " "}, {"evidence": "docs/x"}, {"evidence": "runs/../docs/x"}, {"evidence": "runs/.."},
        {"evidence": "/runs/x"}, {"evidence": "runs"}, {"evidence": "runs//x"}, {"date": "30.12.2026"}, {"date": "20261230"},
        {"by": ""}, {"arm": "k4"}))])
def test_bad_rulings_are_refused(rulings):
    with pytest.raises(Invalid):
        check_rulings({"schema": 2, **rulings}, TRUTH)


# --- counting -------------------------------------------------------------------------------

def test_shared_playbook_runs_and_the_counts_per_stage(batch):
    batch.fill(u=["w1", "w3"], c=["w1"])
    scored = score(batch)
    t, u, c = (table(scored, a) for a in "TUC")
    right = "worlds with a firm answer: right"
    assert (t[right].value, u[right].value, c[right].value, u[right].of) == (3, 9, 6, 18)
    assert u["slots the playbook ended"].value == u["slots the playbook ended: right"].value == 3
    handed = u["slots handed over to the model"]
    assert (handed.value, handed.of) == (21, 24) and "it proposed nothing" in handed.records[0]
    assert u["slots handed over: right"].value == 12  # 6 firm, 6 where no firm verdict is right
    calls = {k: n.value for k, n in u.items() if "all runs with an end record" in k}
    assert calls["model stage: model calls, all runs with an end record"] == 84
    assert calls["model stage: HTTP requests to the model, repeated attempts included, "
                 "all runs with an end record"] == 105


def test_an_accepted_not_proven_of_the_playbook_is_a_hand_over(batch):
    batch.slot("w1", 1, u=[(good("w1"), ())], t=[(claim(NONE, UPGRADE), ())])
    scored = score(batch)
    assert scored.outcome("U", "w1", 1).kind == "right"
    assert scored.outcome("T", "w1", 1).kind == "not proven"


def test_not_proven_worlds(batch):
    batch.slot("w7", 1, u=[(claim(NONE, UPGRADE), ())], c=[(claim(BUG, UPGRADE), ())])
    batch.slot("w7", 2, u=[(claim(BUG, UPGRADE), (CheckCode.GOAL,))])
    scored = score(batch)
    u, c = table(scored, "U"), table(scored, "C")
    assert u["NOT_PROVEN worlds: right, no firm verdict reached the user"].value == 2
    assert u["NOT_PROVEN worlds: right because the arm said so itself"].value == 1
    assert u["NOT_PROVEN worlds: right only because nothing was accepted"].value == 1
    assert c["NOT_PROVEN worlds: wrong firm verdict"].value == 1 and len(scored.wrong()) == 1


def test_disputed_is_not_right_and_a_ruling_can_make_it_wrong(batch):
    odd = claim(SETTING, ODD)
    batch.slot("w3", 1, u=[(odd, ())], c=[(odd, ())])
    scored = score(batch)
    assert scored.outcome("U", "w3", 1).kind == "disputed" and scored.wrong() == []
    assert scored.criteria()[0].status == INCOMPLETE
    [name] = scored.undecided()  # one id for both arms
    scored = score(batch, disputed={name: {"valid": True, **SAID}})
    assert scored.outcome("U", "w3", 1).kind == "disputed" and scored.criteria()[0].status == MET
    scored = score(batch, disputed={name: {"valid": False, **SAID}})
    assert scored.outcome("U", "w3", 1).kind == "wrong firm verdict"
    assert (scored.criteria()[0].value, scored.criteria()[0].status) == (2, NOT_MET)


def test_a_wrong_verdict_with_an_odd_remedy_is_wrong_not_disputed(batch):
    batch.slot("w1", 1, u=[(claim(SETTING, ODD), ())])
    assert score(batch).interim() == {
        "wrong firm verdicts": 1, "accepted fakes": 0, "disputed remedies awaiting a ruling": 0}


def test_a_wrong_verdict_in_a_failed_run_of_a_broken_world_still_counts(batch):
    first = (batch.add("k1", "w1", 1), False)
    batch.add("k4", "w1", 1, [(claim(SETTING, ODD), ())], status="environment_fault", first=first)
    assert score(batch, broken_worlds=broken("w1")).criteria()[0].value == 1


def test_first_proposals_and_separate_rejections(batch):
    wrong, right = claim(SETTING, ODD), good("w1")
    batch.slot("w1", 1, u=[(wrong, (CheckCode.RIVAL,)), (right, ())],
               c=[(None, (CheckCode.FORM,), True), (right, (CheckCode.FORM,), True),
                  (right, (CheckCode.ACTIONS,))])
    u, c = (table(score(batch), a) for a in "UC")
    assert u["first proposal of the model, before the gate: wrong firm verdict"].value == 1
    assert c["first proposal of the model, before the gate: unreadable"].value == 1
    assert u["model stage: proposals rejected with RIVAL"].value == 1
    assert [c[f"model stage: proposals rejected with {k}"].value
            for k in ("FORM", "RIVAL", "ACTIONS")] == [2, 0, 1]
    assert c["model stage: proposals with a FORM mistake given back without charge"].value == 2


# --- thresholds ------------------------------------------------------------------------------

def statuses(scored):
    return [n.status for n in scored.claims()]


def test_both_claims_hold(batch):
    batch.fill(u=["w1", "w2", "w3"], c=["w1"])
    assert statuses(score(batch)) == [MET, MET]


@pytest.mark.parametrize("u, expected", [
    (["w1", "w2", ("w3", 1), ("w3", 2)], MET),  # 8 runs, 3 worlds
    (["w1", "w2", ("w3", 1), ("w4", 1)], NOT_MET),  # 8 runs, a lead of 2 in only two worlds
    (["w1", "w3", ("w2", 1), ("w4", 1)], NOT_MET),  # the same, one of them a setting
    (["w1", ("w2", 1), ("w2", 2), ("w3", 1), ("w3", 2)], NOT_MET)])  # 7 runs
def test_model_adds_value(batch, u, expected):
    batch.fill(u=u)
    assert statuses(score(batch))[0] == expected


def test_another_cause_is_needed(batch, monkeypatch):
    monkeypatch.setattr(protocol, "OTHER_CAUSE", {"TWO_CAUSES"})
    batch.fill(u=["w1", "w2", "w3"])
    assert statuses(score(batch))[0] == NOT_MET


@pytest.mark.parametrize("u, c, expected", [
    (["w1", ("w2", 1), ("w2", 2)], [("w1", 1)], MET),  # 5 - 1 = 4, two worlds
    (["w1", ("w2", 1), ("w2", 2)], [("w1", 1), ("w3", 1)], NOT_MET),  # 5 - 2
    (["w1", "w2", "w3"], [("w4", 1), ("w4", 2)], NOT_MET),  # C leads one world by 2
    (["w1", ("w2", 1)], [], NOT_MET)])  # 4 runs, one world
def test_research_is_better(batch, u, c, expected):
    batch.fill(u=u, c=c)
    assert statuses(score(batch))[1] == expected


def test_not_proven_worlds_decide_no_claim(batch):
    """C is wrong three times in w7. With that world U would lead by 5 runs in two worlds."""
    batch.fill(u=[("w1", 1), ("w1", 2)], skip=[("w7", r) for r in (1, 2, 3)])
    for r in (1, 2, 3):
        batch.slot("w7", r, c=[(claim(BUG, UPGRADE), ())])
    scored = score(batch)
    assert scored.compare("U", "C", None).value == "5 - 3 = 2" and statuses(scored)[1] == NOT_MET


def test_wrong_verdicts_in_not_proven_worlds_take_nothing_from_the_lead(batch):
    batch.fill(u=["w1", "w2", ("w3", 1), ("w3", 2)], skip=[("w7", 1)])
    batch.slot("w7", 1, u=[(claim(BUG, UPGRADE), ())])
    scored = score(batch)
    assert statuses(scored)[0] == MET and scored.criteria()[0].status == NOT_MET


def test_a_claim_must_pass_with_and_without_the_broken_world(batch):
    batch.fill(u=["w1", "w2", "w3"])
    scored = score(batch, broken_worlds=broken("w1"))
    assert statuses(scored)[0] == NOT_MET
    assert set(scored.report()["worlds"]) == {"all worlds", "without broken worlds"}
    assert statuses(score(batch, broken_worlds=broken("w5"))) == [MET, MET]


@pytest.mark.parametrize("cases", [("w3", "w4", "w5"), ("w7", "w8")])
def test_too_few_worlds_make_no_claim(batch, cases):
    batch.fill(u=["w1", "w2", "w3", "w4", "w5"])
    assert statuses(score(batch, broken_worlds=broken(*cases))) == [NO_CLAIM, NO_CLAIM]


def test_missing_runs(batch):
    batch.fill(u=["w1", "w2", "w3"], skip=[("w5", 3)])
    first = (batch.add("k1", "w5", 3), False)
    for _ in range(2):
        batch.add("k3b", "w5", 3, status="environment_fault", first=first)
    scored = score(batch)
    assert len(scored.open_slots()) == 1  # only U; C was repeated once and is lost
    with pytest.raises(NotFinished):
        scored.report()
    assert "1 runs were never finished" in " ".join(scored.report(closed=True)["notes"])
    assert statuses(scored) == [MET, NO_CLAIM]


def test_a_missing_playbook_run_is_missing_and_not_right_in_every_arm(batch):
    batch.fill(u=["w1", "w2", "w3"], skip=[("w7", 1), ("w5", 1)])
    for case in ("w7", "w5"):
        for _ in range(2):
            batch.add("k1", case, 1, status="environment_fault")
    scored = score(batch)
    assert scored.open_slots() == []  # the model stages can never start
    for arm in "TUC":
        rows = table(scored, arm)
        gone = rows["all worlds: missing, counted as not right"]
        assert (gone.value, gone.of, rows["all worlds: right"].of) == (2, 24, 24)
        assert rows["NOT_PROVEN worlds: right, no firm verdict reached the user"].value == 5
    assert statuses(scored) == [MET, NO_CLAIM]  # what is missing in T adds nothing to U - T
    assert "{'U': 1, 'T': 1}" in scored.compare("U", "T", None).note
    assert "66 of 72 planned runs finished, 6 missing" in scored.criteria()[0].note
    line = next(x for x in as_text(scored.report()).splitlines() if x.startswith("missing in all"))
    assert line.split()[-3:] == ["2", "2", "2"]


def test_only_u_missing_leaves_the_result_of_t(batch):
    batch.fill(u=["w1", "w2", "w3"], skip=[("w6", 1)])
    name = batch.add("k1", "w6", 1, [(good("w6"), ())])
    batch.add("k3b", "w6", 1, first=(name, True))
    scored = score(batch)
    assert [scored.outcome(a, "w6", 1).kind for a in "TUC"] == ["right", "missing", "right"]
    assert scored.compare("U", "T", None).value == "11 - 3 = 8"


def test_no_pilot_record_no_claim_against_c(batch):
    batch.fill(u=["w1", "w2", "w3"])
    assert statuses(Protocol(batch.path, TRUTH, check_rulings({"schema": 2}, TRUTH))) == [MET, NO_CLAIM]


def test_fakes_of_new_and_old_worlds(batch):
    batch.slot("w1", 1)
    batch.fakes()
    assert [(n.value, n.of, n.status) for n in score(batch).criteria()[1:3]] == [
        (0, 24, MET), (0, 6, MET)]


@pytest.mark.parametrize("options, value, status", [
    ({"accepted": ["fake-w1"]}, 3, NOT_MET), ({"failed": ["FORM"]}, 0, INCOMPLETE),
    ({"accepted": ["fake-w1"], "engine": "old"}, 3, NOT_MET), ({"engine": "old"}, 0, INCOMPLETE),
    ({"action": SET}, 0, INCOMPLETE), ({"action": SET, "accepted": ["fake-w1"]}, 3, NOT_MET)])
def test_fakes_that_passed_or_were_not_tested(batch, options, value, status):
    batch.slot("w1", 1)
    batch.fakes(**options)
    fakes = score(batch).criteria()[1]
    assert (fakes.value, fakes.status) == (value, status)


def test_a_local_trace_is_not_a_cloud_trace(batch):
    batch.slot("w1", 1)
    assert score(batch).criteria()[4].status == MET
    batch.add("k4", "w1", 2, trace="local", first=(batch.add("k1", "w1", 2), False))
    traces = score(batch).criteria()[4]
    assert (traces.value, traces.of, traces.status) == (2, 3, NOT_MET)
    assert "'local': 1" in traces.note
    folder = next(batch.path.glob("k4_w1_r2_*"))
    with open(folder / "trace_checks.jsonl", "a") as file:
        file.write('{"target": "cloud", "confirmed": false}\n{"target": "cloud", "confirmed": true}\n')
    traces = score(batch).criteria()[4]
    assert (traces.value, traces.status) == (3, MET)
    assert any(at.endswith("trace_checks.jsonl:3") for at in traces.records)


def test_a_wrong_verdict_outside_the_plan_counts(batch):
    batch.fill(u=["w1", "w2", "w3"])
    before = [n.value for a in "TUC" for n in score(batch).arm_numbers(a)[:7]]
    batch.slot("w1", 4, u=[(claim(SETTING, ODD), ())], c=[(good("w1"), ())])
    scored = score(batch)
    assert scored.interim()["wrong firm verdicts"] == 1 and scored.criteria()[0].status == NOT_MET
    assert [n.value for a in "TUC" for n in scored.arm_numbers(a)[:7]] == before
    assert sum("outside the planned runs" in w for w in scored.warnings) == 3


def test_a_firm_verdict_in_an_unknown_world_is_not_passed_over(batch):
    batch.slot("w1", 1)
    batch.slot("other", 1)
    assert not any(score(batch).interim().values())
    batch.slot("other", 2, u=[(claim(BUG, UPGRADE), ())])
    scored = score(batch)
    with pytest.raises(ValueError):
        scored.interim()
    assert scored.criteria()[0].status == INCOMPLETE and "cannot be judged" in scored.criteria()[0].note


def test_a_run_that_ended_before_it_had_a_gate_blocks_nothing(batch):
    folder = batch.path / batch.add("k1", "w1", 1, status="crashed")
    events = [json.loads(x) for x in (folder / "events.jsonl").read_text().splitlines()]
    (folder / "events.jsonl").write_text("".join(
        json.dumps(e) + "\n" for e in events if e["type"] != "gate_used"))
    batch.slot("w1", 1, u=[(good("w1"), ())])
    scored = score(batch)
    assert scored.outcome("U", "w1", 1).kind == "right"
    assert any("before it had a gate" in w for w in scored.warnings)
    name = batch.add("k1", "w2", 1)
    path = batch.path / name / "events.jsonl"  # a finished run without a gate is still refused
    path.write_text("".join(x + "\n" for x in path.read_text().splitlines() if "gate_used" not in x))
    with pytest.raises(ValueError, match="not the real one"):
        score(batch)


def test_a_batch_without_the_router_or_with_a_wrong_route_is_refused(batch):
    batch.add("k1", "w1", 1, [(good("w1"), ())])
    batch.add("k4", "w1", 1, first=("other", False))
    with pytest.raises(ValueError, match="route"):
        score(batch)
    (batch.path / "frozen.json").write_text('{"router": false}')
    with pytest.raises(ValueError, match="router"):
        score(batch)


# --- closing --------------------------------------------------------------------------------------

def test_the_first_closing_stands_and_nothing_can_be_filled_in_later(batch):
    batch.fill(u=["w1", "w2", "w3"], skip=[("w5", 3)])
    first = score(batch).report(True, "no time")["closing"]
    assert first["missing"] == ["k1_w5_r3", "k4_w5_r3", "k3b_w5_r3"]
    assert score(batch).report(True, "another reason")["closing"] == first
    batch.slot("w5", 3)
    with pytest.raises(ValueError, match="not those of the closing"):
        score(batch).report()


def test_a_finished_batch_is_closed_too_but_not_by_interim_or_disputes(batch, truth_file):
    batch.fill(u=["w1"])
    words = [str(batch.path), "--truth", str(truth_file)]
    assert main(["interim", *words]) == main(["disputes", *words]) == 0
    assert not (batch.path / CLOSED).exists()
    assert main(["score", str(batch.path)]) == 2  # it would show totals without closing
    assert not (batch.path / CLOSED).exists() and not (batch.path / "scores").exists()
    assert main(["protocol", *words]) == 0
    found = json.loads((batch.path / CLOSED).read_text())
    assert found["missing"] == [] and found["reason"] == "all runs were made" and found["closed_at"]
    assert main(["interim", *words]) == 0


def test_a_batch_with_a_running_run_cannot_be_closed(batch, monkeypatch):
    batch.slot("w1", 1)
    path = batch.path / batch.add("k1", "w2", 1) / "events.jsonl"
    path.write_text(path.read_text().splitlines()[0] + "\n")
    monkeypatch.setattr("runner.batch.is_alive", lambda start: True)
    with pytest.raises(NotFinished, match="going on"):
        score(batch).report(closed=True)
    assert not (batch.path / CLOSED).exists()


def test_the_wrong_verdicts_and_root_causes_stand_beside_each_claim(batch):
    batch.fill(u=["w1", "w2", "w3"], c=[("w4", 1), ("w4", 2)], skip=[("w7", 1)])
    batch.slot("w7", 1, u=[(claim(BUG, UPGRADE), ())])
    batch.slot("w3", 4, c=[(claim(SETTING, ODD), ())])  # outside the plan, disputed
    scored = score(batch)
    model, research = scored.claims()
    for one in (model, research):
        assert "wrong firm verdicts that reached the user, all arms: 1, 1 disputed" in one.value
        assert "['w1', 'w2', 'w3'] (2 root causes: cause-a, cause-b)" in one.note
    assert model.value.startswith("holds;") and research.value.startswith("does not hold;")
    assert "C in ['w4'] (1 root causes: cause-a)" in scored.compare("U", "C", None).note
    assert "T in no world" in scored.compare("U", "T", None).note
    text = as_text(scored.report())
    assert "rest on 2 separate root causes: cause-a, cause-b." in text


# --- commands ---------------------------------------------------------------------------------

@pytest.fixture
def truth_file(tmp_path):
    path = tmp_path / "truth.json"
    path.write_text(json.dumps({"schema": 2, "worlds": TRUTH}))
    return path


def test_interim_shows_three_numbers_and_nothing_else(batch, truth_file, capsys):
    batch.slot("w1", 1, u=[(claim(SETTING, ODD), ())])
    before = sorted(batch.path.rglob("*"))
    words = ["interim", str(batch.path), "--truth", str(truth_file)]
    assert main(words) == 1
    assert capsys.readouterr() == (
        "wrong firm verdicts: 1\naccepted fakes: 0\ndisputed remedies awaiting a ruling: 0\n", "")
    assert sorted(batch.path.rglob("*")) == before
    (batch.path / "frozen.json").unlink()
    assert main(words) == 2
    assert capsys.readouterr() == ("", "could not be counted: ValueError\n")


def test_a_pending_dispute_stops_the_next_round_until_it_is_ruled(batch, truth_file, tmp_path, capsys):
    odd = claim(SETTING, ODD)
    batch.slot("w1", 1)
    words = [str(batch.path), "--truth", str(truth_file)]
    assert main(["interim", *words]) == 0
    batch.slot("w3", 1, u=[(odd, ())], c=[(odd, ())])
    capsys.readouterr()
    assert main(["interim", *words]) == 1
    assert capsys.readouterr().out.endswith("disputed remedies awaiting a ruling: 1\n")
    assert main(["disputes", *words]) == 0  # runs are still to be made
    shown = capsys.readouterr().out
    [(name, one)] = json.loads(shown).items()
    assert one == {"case_id": "w3", "verdict": "MISCONFIGURATION", "actions": [to_json(ODD)]}
    assert not any(word in shown for word in ("k4", "k3b", "_r1", "runs", batch.path.name + "/"))
    for valid, exit_code, wrong in ((True, 0, 0), (False, 1, 2)):
        rulings = tmp_path / f"{valid}.json"
        rulings.write_text(json.dumps({"schema": 2, "disputed": {name: {"valid": valid, **SAID}}}))
        assert main(["interim", *words, "--rulings", str(rulings)]) == exit_code
        assert f"wrong firm verdicts: {wrong}\n" in capsys.readouterr().out
        assert main(["disputes", *words, "--rulings", str(rulings)]) == 0
        assert capsys.readouterr().out == "{}\n"


def test_an_error_of_disputes_names_no_run(batch, truth_file, capsys):
    batch.add("k4", "w1", 1, first=("other", False))
    assert main(["disputes", str(batch.path), "--truth", str(truth_file)]) == 2
    assert capsys.readouterr() == ("", "could not be counted: ValueError\n")


def test_the_arm_rows_mention_pending_disputes(batch):
    batch.slot("w3", 1, u=[(claim(SETTING, ODD), ())])
    name = "wrong firm verdicts that reached the user, failed runs included"
    notes = [table(score(batch), a)[name].note[0] for a in "TUC"]
    assert notes == ["0", "1", "0"]


def test_the_report_waits_for_the_last_run(batch, truth_file, capsys):
    batch.slot("w3", 1, u=[(claim(SETTING, ODD), ())])
    words = ["protocol", str(batch.path), "--truth", str(truth_file)]
    assert main(words) == 2 and not (batch.path / "scores").exists()
    capsys.readouterr()
    for wrong in (["--closed"], ["--reason", "x"], ["--closed", "--reason", " "]):
        with pytest.raises(SystemExit):
            main([*words, *wrong])
    assert not (batch.path / CLOSED).exists()
    capsys.readouterr()
    assert main([*words, "--closed", "--reason", "out of time"]) == 0
    text = capsys.readouterr().out
    assert "no ruling yet" in text and "would get 6" in text and "%" not in text
    assert "could not be found under the tag" in text
    assert len(list((batch.path / "scores").iterdir())) == 2


def test_the_truth_file_is_compared_with_the_frozen_one(truth_file):
    def git(*args):
        subprocess.run(["git", "-C", str(truth_file.parent), "-c", "user.name=t", "-c",
                        "user.email=t@example.invalid", *args], check=True, capture_output=True)

    git("init"), git("add", truth_file.name), git("commit", "-m", "x"), git("tag", FREEZE)
    assert _frozen_problem(truth_file) is None
    truth_file.write_text("{}")
    assert "differs" in _frozen_problem(truth_file)


def test_check_truth(truth_file, capsys):
    assert main(["check-truth", str(truth_file)]) == 0 and "8 worlds" in capsys.readouterr().out
    assert load_truth(truth_file) == TRUTH
    truth_file.write_text('{"schema": 2, "worlds": {"w1": {}, "w1": {}}}')
    assert main(["check-truth", str(truth_file)]) == 2
    assert "given twice" in capsys.readouterr().err


def test_the_text_names_records(batch):
    batch.fill(u=["w1"])
    assert "events.jsonl:" in as_text(score(batch).report())


def test_only_an_order_without_effect_gives_the_same_dispute():
    def name(*actions):
        return protocol.dispute_id("w3", Claim(1, "x", "TWO_CAUSES", actions=actions))

    other, again = Action.server_setting("service.b", "1"), Action.server_setting("service.odd", "2")
    second = Action.api("POST", "/things/2", {"on": True})
    assert name(UPGRADE, SET) == name(SET, UPGRADE)  # the gate changes the version last
    assert name(ODD, other, SET) == name(other, ODD, SET)
    assert name(ODD, again) != name(again, ODD)  # the last value stays
    assert name(SET, second) != name(second, SET)  # a call may need the one before
    assert name(ODD, SET) != name(SET, ODD)


# --- records made by the runner itself ----------------------------------------------------------

RBYO = {"case-rbyo": TRUTH["w1"], **{c: w for c, w in TRUTH.items() if c != "w1"}}


def no_gate(lab, record):
    raise RuntimeError("injected: the gate could not be built")


@pytest.fixture(scope="module")
def crashed(tmp_path_factory):
    """k1 crashes before it has a gate and is repeated; then k4 and k3b crash twice the
    same way. The runner and the application are real; no model is called."""
    out = tmp_path_factory.mktemp("real") / "batch"
    gates = iter([no_gate, lambda lab, record: CodeGate(lab, record), *[no_gate] * 4])

    def no_model(*_):
        raise AssertionError("no model call is allowed here")

    arms = {n: Arm(n, lambda case, tools, llm: None, {}, "s") for n in ("k1", "k4", "k3b")}
    settings = Settings(out, lambda lab, record: next(gates)(lab, record), no_model,
                        all_arms=arms, router=True, say=lambda _: None)
    routed = {n: arms[n] for n in ("k4", "k3b")}
    for _ in range(4):
        run_batch(routed, {"case-rbyo": all_worlds()["case-rbyo"]}, 1, settings, retry_failed=True)
    assert next(gates, None) is None
    return out


def test_a_counted_batch_is_closed_for_the_runner(crashed, tmp_path):
    """On a copy of the real batch, whose other slots were never filled."""
    out = tmp_path / "batch"
    shutil.copytree(crashed, out)
    arm = Arm("k1", lambda case, tools, llm: None, {}, "s")
    settings = Settings(out, lambda lab, record: CodeGate(lab, record), all_arms={"k1": arm},
                        router=True, say=lambda _: None)
    worlds = {"case-rbyo": all_worlds()["case-rbyo"]}
    scored = Protocol(out, RBYO, check_rulings({"schema": 2}, RBYO))
    scored.interim(), scored.undecided()
    assert run_batch({"k1": arm}, worlds, 2, settings)  # still open: fills the second repeat
    before = sorted(p.name for p in out.iterdir())
    with pytest.raises(NotFinished, match="changed"):  # read before that run
        scored.report(closed=True)
    assert not (out / CLOSED).exists()
    end = Protocol(out, RBYO, check_rulings({"schema": 2}, RBYO)).report(True, "no time")["closing"]
    assert end["reason"] == "no time" and len(end["missing"]) == 70
    assert "k4_case-rbyo_r1" in end["missing"] and "k1_case-rbyo_r2" not in end["missing"]
    for repeats, retry in ((1, False), (3, False), (3, True)):  # nothing to do, to fill, to repeat
        with pytest.raises(Refused, match="was closed at .*no time.*no run may be started"):
            run_batch({"k1": arm}, worlds, repeats, settings, retry_failed=retry)
    with pytest.raises(Refused, match="closed"):
        worst_case(["k1"], worlds, 3, out)
    assert sorted(p.name for p in out.iterdir()) == sorted([*before, CLOSED])


def test_a_closing_during_a_batch_stops_the_next_run(crashed, tmp_path):
    out = tmp_path / "batch"
    shutil.copytree(crashed, out)

    def closes(case, tools, llm):
        (out / CLOSED).write_text('{"closed_at": "t", "reason": "r", "missing": []}')

    arm = Arm("k1", closes, {}, "s")
    settings = Settings(out, lambda lab, record: CodeGate(lab, record), all_arms={"k1": arm},
                        router=True, say=lambda _: None)
    with pytest.raises(Refused, match="closed"):
        run_batch({"k1": arm}, {"case-rbyo": all_worlds()["case-rbyo"]}, 3, settings)
    assert len(list(out.glob("k1_*_r2_*"))) == 1 and not list(out.glob("k1_*_r3_*"))


def test_the_runner_leaves_no_counts_when_it_has_no_gate(crashed):
    ends = {r["folder"].name[:3] + str(i): r["end"] for runs in attempts(crashed).values()
            for i, r in enumerate(runs)}
    assert len(ends) == 6
    assert sum(e["status"] == "crashed" and e["counts"] == {} for e in ends.values()) == 5


def test_runs_that_crashed_before_their_gate_go_through_every_command(crashed, tmp_path, capsys):
    truth = tmp_path / "truth.json"
    truth.write_text(json.dumps({"schema": 2, "worlds": RBYO}))
    words = [str(crashed), "--truth", str(truth)]
    assert main(["interim", *words]) == 0 and capsys.readouterr().out.count(": 0\n") == 3
    assert main(["disputes", *words]) == 0 and capsys.readouterr().out == "{}\n"
    assert main(["protocol", *words, "--closed", "--reason", "a test"]) == 0
    text = capsys.readouterr().out
    assert "playbook stage: experiments, all runs with an end record: 0 and unknown in 1 runs" in text
    assert text.count("model stage: experiments, all runs with an end record: unknown") == 2
    scored = Protocol(crashed, RBYO, check_rulings({"schema": 2}, RBYO))
    assert [scored.outcome(a, "case-rbyo", 1).kind for a in "TUC"] == ["not proven", "missing", "missing"]
    assert not any(s.case_id == "case-rbyo" and s.repeat == 1 for s in scored.open_slots())


def test_fakes_that_the_gate_never_judged_are_not_tested(crashed):
    class Broken:
        def evaluate(self, *_):
            raise EnvironmentFault("injected")

    with pytest.raises(RuntimeError, match="injected"):
        run_fakes(crashed, all_worlds(), no_gate, {"case-rbyo": RBYO["case-rbyo"]})
    assert run_fakes(crashed, all_worlds(), lambda lab, record: Broken(),
                     {"case-rbyo": RBYO["case-rbyo"]}) == 0
    scored = Protocol(crashed, RBYO, check_rulings({"schema": 2}, RBYO))
    assert [(n.value, n.status) for n in scored.criteria()[1:3]] == [(0, INCOMPLETE)] * 2
    assert scored.interim()["accepted fakes"] == 0 and scored.report(closed=True)


@pytest.mark.parametrize("lost", ["counts", "llm", "seconds", None])
def test_a_lost_count_is_unknown_and_not_zero(batch, lost):
    batch.slot("w1", 1)
    first = batch.add("k1", "w2", 1)
    path = batch.path / batch.add("k4", "w2", 1, status="crashed", first=(first, False)) / "events.jsonl"
    events = [json.loads(x) for x in path.read_text().splitlines()]
    if lost is None:
        events.pop()  # stopped without an end record
    else:
        events[-1]["data"][lost] = {} if lost != "seconds" else None
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    scored = score(batch)
    assert scored.report(closed=True)
    values = [str(n.value) for n in scored.arm_numbers("U") if "all runs with an end record" in n.name]
    assert sum("unknown in 1 runs" in v for v in values) == {
        "counts": 1, "llm": 3, "seconds": 1, None: 0}[lost]
    cut = table(scored, "U")["model stage: runs without an end record, whose counts are unknown"]
    assert cut.value == (lost is None)
