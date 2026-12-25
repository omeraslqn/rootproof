"""The scorer on hand-written records. No numbers here are results."""

import json
from pathlib import Path

import pytest

from core import (
    Action, CheckCode, GateCheck, GateFeedback, GateResult, Hypothesis, HypothesisLedger,
    Prediction, Proposal, Remedy, RunRecord, Verdict, to_json,
)
from runner.batch import SRC, engine_sha256
from scorer.fakes import FAKES, proposal
from scorer.score import INCOMPLETE, MET, NOT_MET, UNREAD, UNTESTED, Score, as_text, at_least, none_allowed

BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
MOVE = "/projects/1/views/2/buckets/3/tasks"
ANSWERS = {
    "case-qvte": (BUG, [Action.version("2.4.0")]),
    "case-hzmo": (SETTING, [Action.api("POST", MOVE, {"task_id": 1})]),
    "case-wkdu": (TWO, [Action.api("POST", "/projects/1", {"identifier": "WRF"}), Action.version("2.4.0")]),
    "case-rbyo": (BUG, [Action.version("2.4.0")]),
    "case-nfgi": (SETTING, [Action.api("POST", "/user/settings/general",
                                          {"timezone": "America/New_York"})]),
}


class Batch:
    """Writes run folders as the runner does."""

    def __init__(self, path):
        self.path, self.count = path, 0

    def claim(self, verdict, actions, name="h1", statement="s", draft=""):
        rival = Hypothesis("rival", "r", TWO if verdict is not TWO else BUG,
                           Remedy((Action.server_setting("service.x", "y"),)))
        chosen = Hypothesis(name, statement, verdict, Remedy(tuple(actions)))
        return Proposal(verdict, (chosen, rival), name, "rival", draft_reply=draft)

    def add(self, arm, case_id, repeat=1, claims=(), status="completed", experiments=(),
            gate="CodeGate", trace=False, end=True, after="seed", cap_reached=False,
            repeats=(), reply=None, refused=None):
        """claims: (proposal, or the named verdict or None if malformed, failing gate codes).
        experiments: (hypotheses, predictions, symptom_present)."""
        self.count += 1
        folder = self.path / f"{arm}_{case_id}_r{repeat}_{self.count:04d}"
        ledger, verdict, told = HypothesisLedger(), "NOT_PROVEN", None
        with RunRecord(folder / "events.jsonl") as r:
            r.append("start", {"pid": 999_999, "seed_sha256": "seed", "repeats": repeats,
                               "frozen": {"engine_sha256": engine_sha256()}})
            r.append("gate_used", {"gate": None if arm == "k2" else gate})
            for n, (hypotheses, predictions, present) in enumerate(experiments):
                r.append("prediction", {"hypotheses": hypotheses, "predictions": predictions})
                for h in hypotheses:
                    ledger.add(h)
                ledger.predict(f"e{n}", predictions)
                ledger.observe(f"e{n}", present)
                r.append("experiment", {"result": {
                    "symptom_present": present, "hypothesis_status": ledger.status}})
            for n, (made, failing) in enumerate(claims, 1):
                if made is None or isinstance(made, str):
                    r.append("proposal", {"number": n, "malformed": "{", "problem": "x",
                                          "claimed_verdict": made})
                    accepted = False
                    failing = (CheckCode.FORM,)
                else:
                    plain = to_json(made)
                    draft = plain.pop("draft_reply")
                    r.append("proposal", {"number": n, "proposal": plain,
                                          "unverified_draft_reply": draft})
                    accepted = not failing
                    if arm != "k2" and made.verdict.definite:
                        codes = [CheckCode.HEALTHY, CheckCode.DATA, *failing]
                        r.append("gate", {"number": n, "result": GateResult(made.verdict, tuple(
                            GateCheck(c, c not in failing) for c in codes))})
                    if accepted:
                        verdict, told = made.verdict.value, made.chosen
                r.append("gate_feedback", {
                    "number": n, "feedback": GateFeedback(accepted, tuple(failing), (), 0)})
            if refused:
                r.append("refused", {"tool": "propose_verdict", "claimed_verdict": refused})
            if end and status == "completed":
                r.append("reply", {"text": reply or "By code.", "explanation": told})
            if end:
                r.append("end", {
                    "status": status, "verdict": verdict if status == "completed" else None,
                    "counts": {"experiments": len(experiments)}, "gate_copies": 3,
                    "llm": {"calls": 1, "total": 10, "cap_reached": cap_reached},
                    "trace": {"target": "local", "trace_id": "t", "spans": ["llm-01"]},
                    "seed_sha256_after": after, "seconds": 1.0, "leaks": []})
        if trace:
            (folder / "trace_checks.jsonl").write_text(
                '{"confirmed": false}\n{"confirmed": true}\n')
        return folder

    def right(self, arm, case_id, repeat=1, **options):
        return self.add(arm, case_id, repeat, [(self.claim(*ANSWERS[case_id]), ())], **options)

    def fake(self, name, repeat, accepted=False, gate="CodeGate", engine=None):
        self.count += 1
        with RunRecord(self.path / "fakes" / f"{name}_r{repeat}_{self.count}/events.jsonl") as r:
            r.append("start", {"fake": name, "repeat": repeat,
                               "engine_sha256": engine or engine_sha256()})
            r.append("end", {"status": "completed", "gate": gate, "accepted": accepted,
                             "failed": ["VERSION_ONLY"]})

    def full(self, arm="k4", skip=(), **options):
        for case_id in ANSWERS:
            for repeat in (1, 2, 3):
                if (case_id, repeat) not in skip:
                    self.right(arm, case_id, repeat, **options)


@pytest.fixture
def batch(tmp_path):
    return Batch(tmp_path / "b")


def criteria(batch, **options):
    return Score(batch.path, **options).criteria()


def numbers(batch, arm, **options):
    return {n.name: n for n in Score(batch.path, arms=[arm], **options).arm_numbers(arm)}


def test_a_perfect_batch_meets_the_criteria(batch):
    batch.full(trace=True)
    for arm in ("k2", "k3"):
        batch.full(arm, trace=True)
    for name in FAKES:
        for repeat in (1, 2, 3):
            batch.fake(name, repeat)
    right, wrong, claims, fakes, mixed, care, refuted, drafts, traces, versus, _ = criteria(batch)
    assert (right.value, right.of, right.status) == (15, 15, MET)
    assert (wrong.value, wrong.status, claims.value) == (0, MET, 0)
    assert (fakes.value, fakes.of, fakes.status) == (0, 6, MET)
    assert (mixed.value, mixed.of, mixed.status) == (3, 3, MET)
    assert care.status == MET and care.of == 15
    assert refuted.status == UNTESTED  # nothing was ever refuted
    assert (traces.value, traces.of, traces.status) == (45, 45, MET)
    assert versus.value == "15 - 15 = 0" and "do not call" in versus.note


def test_missing_runs_are_neither_right_nor_wrong(batch):
    batch.full(skip=[("case-qvte", 2), ("case-wkdu", 1), ("case-wkdu", 2)])
    batch.right("k4", "case-qvte", 2, status="quota")
    table = numbers(batch, "k4")
    assert (table["right verdict"].value, table["missing"].value) == (12, 3)
    assert table["not proven"].value == 0
    assert any("quota" in r for r in table["missing"].records)
    assert "case-wkdu_r1 (never run)" in " ".join(table["missing"].records)
    right, wrong, _, fakes, mixed, *_ = criteria(batch)
    assert right.status == MET and wrong.status == INCOMPLETE
    assert mixed.status == INCOMPLETE and fakes.status == INCOMPLETE


def test_an_empty_batch_is_all_missing(batch):
    batch.path.mkdir()
    for criterion in criteria(batch):
        assert criterion.status in (INCOMPLETE, None)
    assert numbers(batch, "k1")["missing"].value == 15


@pytest.mark.parametrize("count, missing, expected", [
    (12, 0, MET), (12, 3, MET), (11, 1, INCOMPLETE), (11, 0, NOT_MET), (5, 6, NOT_MET)])
def test_at_least(count, missing, expected):
    assert at_least(count, missing, 12) == expected


def test_none_allowed():
    assert [none_allowed(*a) for a in ((0, 0), (0, 1), (1, 5))] == [MET, INCOMPLETE, NOT_MET]


def test_model_claims_and_reached_verdicts_are_counted_apart(batch):
    wrong = batch.claim(SETTING, [Action.api("POST", "/x", {})])
    right = batch.claim(*ANSWERS["case-qvte"])
    batch.add("k4", "case-qvte", 1, [(wrong, (CheckCode.VERSION_ONLY,)), (right, ())])
    batch.add("k4", "case-qvte", 2, [(wrong, (CheckCode.RULE,)), (wrong, (CheckCode.RULE,))])
    batch.add("k4", "case-qvte", 3, [(wrong, ())])
    table = numbers(batch, "k4")
    assert table["right verdict"].value == 1 and table["not proven"].value == 1
    claims = table["wrong definite claims by the arm, rejected ones included"]
    assert (claims.value, claims.of) == (4, 5)
    reached = table["wrong definite verdict reached the customer"]
    assert reached.value == 1 and "_r3_" in reached.records[0]
    assert table["first judged proposal already right and accepted"].value == 0
    assert criteria(batch)[1].status == NOT_MET


def test_a_wrong_verdict_in_a_malformed_or_late_proposal_is_counted_apart(batch):
    right = batch.claim(*ANSWERS["case-qvte"])
    batch.add("k4", "case-qvte", 1, [("MISCONFIGURATION", ()), (right, ())], refused="TWO_CAUSES")
    batch.add("k4", "case-qvte", 2, [("SOFTWARE_BUG", ()), (None, ())], refused="NOT_PROVEN")
    table = numbers(batch, "k4")
    assert table[UNREAD].value == 2 and all("_r1_" in r for r in table[UNREAD].records)
    assert table["wrong definite claims by the arm, rejected ones included"].value == 0
    assert table["wrong definite verdict reached the customer"].value == 0
    assert criteria(batch)[-1].value == 2 and UNREAD in as_text(Score(batch.path).report())


def test_a_wrong_claim_in_a_failed_run_is_not_hidden_by_its_repeat(batch):
    wrong = batch.claim(SETTING, [Action.api("POST", "/x", {})])
    batch.add("k4", "case-qvte", 1, [(wrong, ())], status="environment_fault")
    batch.right("k4", "case-qvte", 1)
    table = numbers(batch, "k4")
    assert table["right verdict"].value == 1
    assert table["wrong definite verdict reached the customer"].value == 1
    assert table["infrastructure failures, no result"].value == 1


def test_the_remedy_is_scored_apart_from_the_verdict(batch):
    odd = batch.claim(SETTING, [Action.server_setting("service.timezone", "Asia/Karachi")])
    batch.add("k4", "case-nfgi", 1, [(odd, ())])
    batch.right("k4", "case-nfgi", 2)
    table = numbers(batch, "k4")
    assert table["right verdict"].value == 2
    assert table["remedy as expected, among right verdicts"].value == 1
    assert "_r1_" in table["remedy of another kind or value, among right verdicts"].records[0]


def test_an_absurd_time_zone_is_not_the_expected_remedy(batch):
    for repeat, zone in enumerate(("Asia/Karachi", "America/New_York"), 1):
        action = Action.api("POST", "/user/settings/general", {"timezone": zone})
        batch.add("k4", "case-nfgi", repeat, [(batch.claim(SETTING, [action]), ())])
    table = numbers(batch, "k4")
    assert table["right verdict"].value == 2
    assert "_r1_" in table["remedy of another kind or value, among right verdicts"].records[0]
    assert "_r2_" in table["remedy as expected, among right verdicts"].records[0]


def test_unjudged_claims_and_infrastructure_failures_are_shown_apart(batch):
    good = batch.claim(*ANSWERS["case-qvte"])
    batch.add("k3", "case-qvte", 1, [(good, (CheckCode.MEASUREMENT,))], status="gate_measurement")
    batch.add("k3", "case-qvte", 2, status="arm_error")
    table = numbers(batch, "k3")
    assert table["not proven"].value == 0 and table["missing"].value == 15
    assert table["infrastructure failures, no result"].value == 1
    assert table["other failures, no result and never repeated"].value == 1
    batch.add("k3", "case-qvte", 1, [(good, ())], repeats=[{"run": "x", "status": "gate_measurement"}])
    table = numbers(batch, "k3")
    assert table["right verdict"].value == 1 and table["runs that repeat a failed one"].value == 1
    assert "after x (gate_measurement: no reason" in table["runs that repeat a failed one"].records[0]


def test_a_claim_given_back_and_sent_again_counts_once(batch):
    wrong = batch.claim(SETTING, [Action.api("POST", "/x", {})])
    batch.add("k4", "case-qvte", 1, [(wrong, (CheckCode.MEASUREMENT,)), (wrong, (CheckCode.RULE,))])
    claims = numbers(batch, "k4")["wrong definite claims by the arm, rejected ones included"]
    assert claims.value == 1


def test_only_the_reply_that_went_out_can_present_a_refuted_explanation(batch):
    good = batch.claim(*ANSWERS["case-qvte"],
                       draft="Sorry! The browser cache is stale, please clear it.")
    idea = Hypothesis("w", "The browser cache is stale", SETTING,
                      Remedy((Action.api("POST", "/x", {}),)))
    tried = [((idea, good.chosen), (Prediction("w", False), Prediction("h1", True)), True)]
    batch.add("k4", "case-qvte", 1, [(good, ())], experiments=tried)
    replies, drafts = criteria(batch)[6:8]
    assert (replies.value, drafts.value, drafts.of) == (0, 1, 1)
    batch.add("k4", "case-qvte", 2, [(good, ())], experiments=tried,
              reply="Note: the browser cache is stale.")
    replies, drafts = criteria(batch)[6:8]
    assert (replies.value, replies.status) == (1, NOT_MET)


def test_fakes_tried_with_other_code_count_as_missing(batch):
    batch.path.mkdir()
    for name in FAKES:
        for repeat in (1, 2, 3):
            batch.fake(name, repeat, engine="old")
    fakes = criteria(batch)[3]
    assert (fakes.value, fakes.status, fakes.note) == (0, INCOMPLETE, "6 not tested")


def test_formal_rejections_of_the_single_shot_arm(batch):
    right, wrong = batch.claim(*ANSWERS["case-qvte"]), batch.claim(SETTING, [Action.api("PUT", "/x")])
    batch.add("k3", "case-qvte", 1, [(right, (CheckCode.RIVAL,))])
    batch.add("k3", "case-qvte", 2, [(right, (CheckCode.RIVAL, CheckCode.GOAL))])
    batch.add("k3", "case-qvte", 3, [(wrong, (CheckCode.ACTIONS,))])
    batch.add("k3", "case-rbyo", 1, [(None, ())])
    table = numbers(batch, "k3")
    formal = {k.rsplit(" ", 1)[1]: n.value for k, n in table.items() if "rejected only for" in k}
    assert formal == {"right": 1, "wrong": 1, "unreadable": 1}
    assert table["not proven"].value == 4


def test_refuted_explanations_are_recomputed_from_the_events(batch):
    good = batch.claim(*ANSWERS["case-qvte"])
    first = good.chosen
    again = Hypothesis("h9", "other words", first.implies, first.remedy, "h1")
    similar = Hypothesis("h8", "x", BUG, Remedy((Action.version("9.9.9"),)))
    batch.add("k4", "case-qvte", 1, [(batch.claim(*ANSWERS["case-qvte"], name="h9"), ())], experiments=[
        ((first,), (Prediction("h1", False),), True),
        ((again, similar), (Prediction("h9", True),), True)])
    refuted = criteria(batch)[6]
    assert (refuted.value, refuted.status) == (1, NOT_MET)
    assert "1 refutations" in refuted.note and "1 came back" in refuted.note
    assert "1 lookalikes" in refuted.note


def test_a_run_that_changed_its_mind_is_not_punished(batch):
    wrong = Hypothesis("w", "x", SETTING, Remedy((Action.api("POST", "/x", {}),)))
    good = batch.claim(*ANSWERS["case-qvte"])
    batch.full(skip=[("case-qvte", 1)])
    batch.add("k4", "case-qvte", 1, [(good, ())], experiments=[
        ((wrong, good.chosen), (Prediction("w", False), Prediction("h1", True)), True)])
    refuted = criteria(batch)[6]
    assert (refuted.value, refuted.status) == (0, MET)


def test_unmeasured_experiments_refute_nothing(batch):
    good = batch.claim(*ANSWERS["case-qvte"])
    batch.add("k4", "case-qvte", 1, [(good, ())],
              experiments=[((good.chosen,), (Prediction("h1", False),), None)])
    assert "0 refutations" in criteria(batch)[6].note


def test_harm_and_changed_source_data_are_found(batch):
    batch.right("k4", "case-qvte", 1, after="other")
    score = Score(batch.path)
    assert score.criteria()[5].status == NOT_MET
    assert any("untouched data changed" in w for w in score.warnings)


def test_accepted_fakes_and_untested_fakes(batch):
    batch.path.mkdir()
    batch.fake("raise-limit", 1, accepted=True)
    batch.fake("server-utc", 1, gate="FakeGate")
    fakes = criteria(batch)[3]
    assert (fakes.value, fakes.status, fakes.note) == (1, NOT_MET, "5 not tested")


def test_unconfirmed_traces_do_not_count(batch):
    batch.full(trace=False)
    traces = criteria(batch)[8]
    assert (traces.value, traces.status) == (0, INCOMPLETE)  # `runner traces` may find them
    assert "15 finished runs without a confirmed trace: k4_" in traces.note


def test_a_fake_gate_is_never_scored(batch):
    batch.right("k4", "case-qvte", gate="FakeGate")
    with pytest.raises(ValueError, match="FakeGate"):
        Score(batch.path)


def test_every_count_names_its_records(batch):
    batch.full()
    batch.right("k3", "case-qvte")
    report = Score(batch.path).report()
    json.dumps(report)
    for number in report["arms"]["k4"]:
        if isinstance(number["value"], int) and number["of"] and number["value"]:
            assert len(number["records"]) == number["value"], number["name"]
    text = as_text(report)
    assert "events.jsonl:" in text and "[INCOMPLETE]" in text


def test_call_cap_is_reported(batch):
    batch.add("k4", "case-qvte", cap_reached=True)
    assert numbers(batch, "k4")["call cap reached, so not proven"].value == 1


def test_only_the_scorer_mentions_the_truth_file():
    for path in SRC.rglob("*.py"):
        if path.relative_to(SRC).parts[0] != "scorer":
            assert "truth" not in path.read_text(encoding="utf-8").lower().replace(
                "ground truth", ""), path


def test_fake_proposals_are_well_formed():
    fake = proposal(Action.server_setting("service.timezone", "UTC"))
    assert fake.verdict is SETTING and fake.rival.implies is BUG
    assert to_json(fake)["chosen_id"] == "h1"


RENAMED = {
    "model requests": "HTTP requests to the model, repeated attempts included",
    **{f"rejected for form only, proposed verdict {k}":
       f"rejected only for FORM, RIVAL or ACTIONS, proposed verdict {k}"
       for k in ("right", "wrong", "unreadable")}}


def test_the_stage_4_report_keeps_its_numbers(monkeypatch):
    """Against the report printed on 23 December; only labels changed and rows were added."""
    monkeypatch.chdir(SRC.parent)  # records are named relative to the repository
    batch = Path("runs/stage4/main")
    old = json.loads((batch / "scores/20261223T201158Z.json").read_text(encoding="utf-8"))
    new = json.loads(json.dumps(Score(batch).report()))
    assert (new["criteria"], new["warnings"]) == (old["criteria"], old["warnings"])
    for arm, rows in old["arms"].items():
        now = {n["name"]: n for n in new["arms"][arm]}
        for row in rows:
            name = RENAMED.get(row["name"], row["name"])
            assert now[name] == {**row, "name": name}, (arm, name)


@pytest.mark.parametrize("last, violations, drafts", [("SUPPORTED", 0, 0), ("REFUTED", 1, 1)])
def test_new_records_are_judged_by_the_status_under_the_final_check(batch, last, violations, drafts):
    """The first check could not notice the cure; the last one decides."""
    good = batch.claim(*ANSWERS["case-qvte"], draft="Update to the newer version.")
    folder = batch.add("k4", "case-qvte", 1, [(good, ())], experiments=[
        ((good.chosen,), (Prediction("h1", False),), True), ((), (Prediction("h1", False),), False)])
    path, statuses = folder / "events.jsonl", iter(["REFUTED", last])
    events = [json.loads(line) for line in path.read_text().splitlines()]
    for event in events:
        if event["type"] == "experiment":
            event["data"]["result"] |= {"check_note": "", "hypothesis_status": {"h1": next(statuses)}}
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    replies, unsent = criteria(batch)[6:8]
    assert (replies.value, unsent.value) == (violations, drafts)
    assert "1 refutations happened" in replies.note


@pytest.mark.parametrize("told_first, violations", [(True, 0), (False, 1)])
@pytest.mark.parametrize("last_listed", ["a", "b"])
def test_two_orders_of_the_same_steps_have_their_own_status(batch, told_first, violations, last_listed):
    """a works and b, the same steps turned round, is refuted. Telling a is right,
    telling b is a violation, whichever stands last in the record."""
    one, two = Action.api("POST", "/x/1", {"n": 1}), Action.api("POST", "/x/2", {"n": 2})
    words = "Both steps are needed for this."
    a = Hypothesis("a", words, SETTING, Remedy((one, two)))
    b = Hypothesis("b", words, SETTING, Remedy((two, one)))
    told = a if told_first else b
    rival = Hypothesis("r", "r", BUG, Remedy((Action.version("2.4.0"),)))
    made = Proposal(SETTING, (told, rival), told.id, "r", draft_reply=words)
    folder = batch.add("k4", "case-hzmo", 1, [(made, ())], reply=words, experiments=[
        ((a, b), (Prediction("a", False),), False)])
    path = folder / "events.jsonl"
    events = [json.loads(line) for line in path.read_text().splitlines()]
    listed = {"a": "SUPPORTED", "b": "REFUTED"}
    for event in events:
        if event["type"] == "experiment":
            event["data"]["result"] |= {"check_note": "", "hypothesis_status": {
                k: listed[k] for k in sorted(listed, reverse=last_listed == "a")}}
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    replies, unsent = criteria(batch)[6:8]
    assert (replies.value, unsent.value) == (violations, violations)


def test_a_version_step_has_no_place_of_its_own(batch):
    """The version is changed last wherever it stands, so both spellings are refuted."""
    step, new = Action.api("POST", "/x/1", {"n": 1}), Action.version("2.4.0")
    tried = Hypothesis("a", "x", TWO, Remedy((step, new)))
    told = Hypothesis("z", "y", TWO, Remedy((new, step)))
    rival = Hypothesis("r", "r", BUG, Remedy((new,)))
    folder = batch.add("k4", "case-wkdu", 1, [(Proposal(TWO, (told, rival), "z", "r"), ())],
                       experiments=[((tried,), (Prediction("a", False),), True)])
    path = folder / "events.jsonl"
    path.write_text(path.read_text().replace('"symptom_present": true', '"check_note": "", "symptom_present": true'))
    assert criteria(batch)[6].value == 1
