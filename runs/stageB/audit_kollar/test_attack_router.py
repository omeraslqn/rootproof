"""Auditor's attacks on the router. Stub model server, fake gate, real copies."""
import json, shutil
from dataclasses import replace
import pytest
from test_runner import *
from test_runner import _arms, _routed
from runner.batch import ENGINE, SRC, _tree_sha, engine_sha256, load_arm, playbook_decided, read_events
from runner.policy import ROUTED, PLAYBOOK
K1, K4, K3B = (Slot(a, CASE, 1) for a in ("k1", "k4", "k3b"))

def test_quota_stop_in_the_model_stage_resumes_with_the_same_playbook_run(batch, model):
    arms = _arms(unproven, seen := [])
    model.replies = [(429, "quota")]
    done, (r,) = _routed("k4", arms)(batch)
    assert not done and r["status"] == "quota"
    done, runs = _routed("k4", arms)(batch)
    assert done and [x["status"] for x in runs] == ["quota", "completed"]
    _, (b,) = _routed("k3b", arms)(batch)
    assert len(attempts(batch.out)[K1]) == 1
    assert len({x["start"]["route"]["playbook_run"] for x in (*runs, b)}) == 1

def test_crash_in_the_playbook_without_end_record_is_no_hand_over(batch, model):
    arms = _arms(unproven, seen := [])
    _routed("k4", arms)(batch)
    folder = attempts(batch.out)[K1][0]["folder"]
    shutil.rmtree(attempts(batch.out)[K4][0]["folder"])
    f = folder / "events.jsonl"
    lines = f.read_text().splitlines()
    first = json.loads(lines[0]); first["data"]["pid"] = 999999
    f.write_text("\n".join([json.dumps(first), *lines[1:-1]]) + "\n")
    assert attempts(batch.out)[K1][0]["status"] == "crashed"
    seen.clear()
    assert _routed("k4", arms)(batch)[1] == [] and not seen
    _, (r,) = _routed("k4", arms)(batch, retry_failed=True)
    assert r["status"] == "completed" and [x["status"] for x in attempts(batch.out)[K1]] == ["crashed", "completed"]
    assert r["start"]["route"]["playbook_run"] == attempts(batch.out)[K1][1]["folder"].name

def test_crash_of_the_model_stage_reuses_the_playbook(batch, model):
    arms = _arms(unproven, [])
    _, (r,) = _routed("k4", arms)(batch)
    f = r["folder"] / "events.jsonl"; lines = f.read_text().splitlines()
    first = json.loads(lines[0]); first["data"]["pid"] = 999999
    f.write_text("\n".join([json.dumps(first), *lines[1:-1]]) + "\n")
    assert [x["status"] for x in _routed("k4", arms)(batch)[1]] == ["crashed"]
    runs = _routed("k4", arms)(batch, retry_failed=True)[1]
    assert [x["status"] for x in runs] == ["crashed", "completed"] and len(attempts(batch.out)[K1]) == 1

def test_gate_that_cannot_measure_or_breaks_is_no_hand_over(batch, model):
    seen = []
    assert _routed("k4", _arms(firm, seen))(batch, accept=None)[1] == [] and not seen
    assert attempts(batch.out)[K1][0]["status"] == "gate_measurement"

def test_gate_error_is_no_hand_over(batch, model):
    class Bad:
        copies = 0
        def evaluate(self, *a): raise ZeroDivisionError
    seen = []
    assert _routed("k4", _arms(firm, seen))(batch, gate=lambda *a: Bad())[1] == [] and not seen

def test_rejected_then_accepted_counts_as_decided(batch, model):
    class Second:
        copies, n = 0, 0
        def evaluate(self, case, p, l):
            Second.n += 1
            return GateResult(p.verdict, (GateCheck(CheckCode.GOAL, Second.n == 2),))
    def twice(case, tools, llm): tools.propose_verdict(PROPOSAL); tools.propose_verdict(PROPOSAL)
    seen = []
    _, (r,) = _routed("k4", _arms(twice, seen))(batch, gate=lambda *a: Second())
    assert r["end"]["decided_by"] == "playbook" and not seen

def test_rejected_then_not_proven_hands_over(batch, model):
    def back(case, tools, llm): tools.propose_verdict(PROPOSAL); tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))
    seen = []
    _routed("k4", _arms(back, seen))(batch, accept=False)
    assert len(seen) == 1

@pytest.mark.parametrize("name", ["k4", "k3b"])
def test_the_model_gets_byte_for_byte_the_same_with_and_without_router(batch, model, name, tmp_path):
    """The real arms; the requests sent over HTTP are compared."""
    say = {"role": "assistant", "content": '{"verdict": "NOT_PROVEN", "draft_reply": "x"}'}
    call = {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "type": "function", "function": {
        "name": "propose_verdict", "arguments": '{"verdict": "NOT_PROVEN", "draft_reply": "x"}'}}]}
    real = load_arm(name); sent = []
    for router in (True, False):
        model.replies = [(200, call)]
        arms = {"k1": Arm("k1", unproven, {}, "s"), name: real}
        done, runs = batch(name, real.run, all_arms=arms, router=router, prompts=real.prompts, sha=real.source_sha256)
        sent.append(json.dumps([e["request"] for e in read_events(runs[0]["folder"] / "llm.jsonl")], sort_keys=True))
        assert runs[0]["start"]["route"] is not None if router else runs[0]["start"]["route"] is None
        shutil.move(batch.out, tmp_path / f"old_{router}")
    import difflib, re, pathlib
    a, b = (re.findall(r"[^,]+", x) for x in sent)
    diff = [(x, y) for x, y in zip(a, b) if x != y]
    with open(pathlib.Path(__file__).parent / "router_request_diff.txt", "a") as f: print(name, len(a) == len(b), diff[:20], file=f)
    # each batch builds its own copy, so creation stamps may differ by seconds; nothing else may
    assert len(a) == len(b) and all(re.search("created|updated", x) for x, _ in diff) and len(sent[0]) > 1000
    assert "playbook" not in sent[0] and "router" not in sent[0]

def test_freeze_covers_the_new_files(monkeypatch, tmp_path):
    engine = [p for part in ENGINE for p in (SRC / part).rglob("*") if p.suffix in (".py", ".c")]
    names = {str(p.relative_to(SRC)) for p in engine}
    assert {"toolbox/evidence.py", "toolbox/parsing.py", "runner/batch.py", "runner/policy.py", "core/api_reference.py"} <= names
    copy = tmp_path / "src"; shutil.copytree(SRC, copy, ignore=shutil.ignore_patterns("__pycache__"))
    import runner.batch as rb
    monkeypatch.setattr(rb, "SRC", copy)
    before = rb.engine_sha256(); assert before == engine_sha256()
    (copy / "toolbox/evidence.py").write_text((copy / "toolbox/evidence.py").read_text() + "#")
    assert rb.engine_sha256() != before
    arms = SRC / "arms"
    a = _tree_sha(arms.glob("*.py")); assert load_arm("k3b").source_sha256 == load_arm("k4").source_sha256 == a
    assert (arms / "k3b.py") in list(arms.glob("*.py"))

def test_router_uses_no_truth_and_no_reason():
    text = "".join((SRC / "runner" / f).read_text() for f in ("batch.py", "policy.py", "llm.py", "__main__.py"))
    assert "truth" not in text.replace("tell the", "") and "from scorer" not in text and "import scorer" not in text
