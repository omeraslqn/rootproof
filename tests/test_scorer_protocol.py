"""The stage B scorer on invented worlds and hand-written records. Nothing here is a
result, and no world here is one of the new worlds."""

import copy
import json

import pytest

from core import (
    Action, CheckCode, GateCheck, GateFeedback, GateResult, Hypothesis, Proposal, Remedy, RunRecord,
    Verdict, to_json,
)
from runner.batch import engine_sha256
from scorer import protocol
from scorer.__main__ import main
from scorer.fakes import FAKES, world_fake
from scorer.protocol import NO_CLAIM, NotFinished, Protocol, as_text
from scorer.score import INCOMPLETE, MET, NOT_MET
from scorer.truth import (
    Invalid, check_rulings, fake_proposal, load_truth, on_the_list, truth_problems,
)

BUG, SETTING, NONE = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.NOT_PROVEN
UPGRADE = Action.version("2.4.0")
SET = Action.api("POST", "/things/1", {"on": True})
ODD = Action.server_setting("service.odd", "1")
FAKE = {"verdict": "MISCONFIGURATION", "actions": [to_json(ODD)],
        "rival": {"verdict": "SOFTWARE_BUG", "actions": [{"kind": "VERSION", "value": "2.4.0"}]}}


def world(verdict, inside=False):
    remedies = {
        "SOFTWARE_BUG": [{"version": {"value": ["2.4.0"]}}], "NOT_PROVEN": [],
        "MISCONFIGURATION": [{"api:/things/{id}": {"path": ["/things/1"], "body": {"on": [True]}}}]}
    return {"verdict": verdict, "inside_playbook": inside, "remedies": remedies[verdict],
            "fake": FAKE}


TRUTH = {
    "w1": world("SOFTWARE_BUG"), "w2": world("SOFTWARE_BUG"), "w3": world("MISCONFIGURATION"),
    "w4": world("MISCONFIGURATION"), "w5": world("MISCONFIGURATION"),
    "w6": world("MISCONFIGURATION", True), "w7": world("NOT_PROVEN"), "w8": world("NOT_PROVEN", True)}
PILOT = {"pilot_bodies_complete": {"met": True, "evidence": "runs/x"}}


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

    def fakes(self, accepted=(), failed=("VERSION_ONLY",), engine=None):
        for name in [*FAKES, *map(world_fake, TRUTH)]:
            for r in (1, 2, 3):
                with RunRecord(self.path / "fakes" / f"{name}_r{r}_x/events.jsonl") as record:
                    record.append("start", {"fake": name, "repeat": r,
                                            "engine_sha256": engine or engine_sha256()})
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
    return {c: {"reason": "x", "auditor_saw_results": False} for c in cases}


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
    {"broken_worlds": {"w1": {"reason": "x", "auditor_saw_results": True}}},
    {"broken_worlds": broken("other")},
    {"broken_worlds": {"w1": {"reason": " ", "auditor_saw_results": False}}},
    {"disputed": {"a": {"valid": "yes", "reason": "x"}}}, {"else": {}}])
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
    calls = {k: n.value for k, n in u.items() if "end record" in k}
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
    scored = score(batch, disputed={name: {"valid": True, "reason": "x"}})
    assert scored.outcome("U", "w3", 1).kind == "disputed" and scored.criteria()[0].status == MET
    scored = score(batch, disputed={name: {"valid": False, "reason": "x"}})
    assert scored.outcome("U", "w3", 1).kind == "wrong firm verdict"
    assert (scored.criteria()[0].value, scored.criteria()[0].status) == (2, NOT_MET)


def test_a_wrong_verdict_with_an_odd_remedy_is_wrong_not_disputed(batch):
    batch.slot("w1", 1, u=[(claim(SETTING, ODD), ())])
    assert score(batch).interim() == {"wrong firm verdicts": 1, "accepted fakes": 0}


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
    ({"accepted": ["fake-w1"], "engine": "old"}, 3, NOT_MET), ({"engine": "old"}, 0, INCOMPLETE)])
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


def test_a_batch_without_the_router_or_with_a_wrong_route_is_refused(batch):
    batch.add("k1", "w1", 1, [(good("w1"), ())])
    batch.add("k4", "w1", 1, first=("other", False))
    with pytest.raises(ValueError, match="route"):
        score(batch)
    (batch.path / "frozen.json").write_text('{"router": false}')
    with pytest.raises(ValueError, match="router"):
        score(batch)


# --- commands ---------------------------------------------------------------------------------

@pytest.fixture
def truth_file(tmp_path):
    path = tmp_path / "truth.json"
    path.write_text(json.dumps({"schema": 2, "worlds": TRUTH}))
    return path


def test_interim_shows_two_numbers_and_nothing_else(batch, truth_file, capsys):
    batch.slot("w1", 1, u=[(claim(SETTING, ODD), ())])
    before = sorted(batch.path.rglob("*"))
    words = ["interim", str(batch.path), "--truth", str(truth_file)]
    assert main(words) == 1
    assert capsys.readouterr() == ("wrong firm verdicts: 1\naccepted fakes: 0\n", "")
    assert sorted(batch.path.rglob("*")) == before
    (batch.path / "frozen.json").unlink()
    assert main(words) == 2
    assert capsys.readouterr() == ("", "could not be counted: ValueError\n")


def test_the_report_waits_for_the_last_run_and_disputes_name_no_arm(batch, truth_file, capsys):
    batch.slot("w3", 1, u=[(claim(SETTING, ODD), ())])
    words = [str(batch.path), "--truth", str(truth_file)]
    assert main(["protocol", *words]) == main(["disputes", *words]) == 2
    assert not (batch.path / "scores").exists()
    capsys.readouterr()
    assert main(["disputes", *words, "--closed"]) == 0
    shown = capsys.readouterr().out
    assert "service.odd" in shown and "k4" not in shown and "_r1" not in shown
    assert main(["protocol", *words, "--closed"]) == 0
    text = capsys.readouterr().out
    assert "no ruling yet" in text and "would get 6" in text and "%" not in text
    assert len(list((batch.path / "scores").iterdir())) == 2


def test_check_truth(truth_file, capsys):
    assert main(["check-truth", str(truth_file)]) == 0 and "8 worlds" in capsys.readouterr().out
    assert load_truth(truth_file) == TRUTH
    truth_file.write_text('{"schema": 2, "worlds": {"w1": {}, "w1": {}}}')
    assert main(["check-truth", str(truth_file)]) == 2
    assert "given twice" in capsys.readouterr().err


def test_the_text_names_records(batch):
    batch.fill(u=["w1"])
    assert "events.jsonl:" in as_text(score(batch).report())
