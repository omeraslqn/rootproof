"""With real copies of the application on 127.0.0.1. About two minutes."""

import json
import re
import subprocess
import sys

import pytest

import environment as env
import run
import tasks
from connect import AgentFailed, ProcessAgent
from core.record import from_json, read_record, to_json
from core.types import Case
from toolbox import prepare
from toolbox.leakscan import notes, scan
from vikunja_env.env import missing

pytestmark = pytest.mark.skipif(bool(missing()), reason=str(missing()))
KIT = run.ROOT / "build" / "evals_trial" / "env" / "bin" / "python"
SEED = 7_305_118_223_904_417_113


def play(agent, level, seed, folder):
    """What the kit does, without the kit."""
    task = env.RootProofEnv(folder, seed)
    try:
        _, shown = task.reset({"level": level})
        while task.end is None:
            _, shown, *_ = task.step({}, agent(shown))
    except AgentFailed as failure:
        task.close(str(failure))
    finally:
        task.close("stopped")
        agent.stop()
    return task.end


@pytest.fixture(scope="module")
def won(tmp_path_factory):
    folder = tmp_path_factory.mktemp("good")
    ends = {level: play(run.sample("good"), level, SEED, folder / level) for level in tasks.LEVELS}
    return folder, ends


def test_the_good_agent_solves_an_unseen_seed(won):
    assert {level: end["outcome"] for level, end in won[1].items()} == dict.fromkeys(tasks.LEVELS, "pass")


def test_nothing_is_given_away(won):
    """Not the world, the seed, a path, an issue, a cause or a remedy; docs/ is not copied."""
    docs = notes()
    for level in tasks.LEVELS:
        folder = won[0] / level
        assert run.given_away(folder, SEED) == []
        first, *later = [e["data"] for e in read_record(folder / "messages.jsonl")
                         if e["type"] == "environment"]
        case = from_json(Case, {**first["case"], "case_id": "x"})
        assert scan(first["case"], case=case, docs=docs) == []
        assert scan([first["instructions"], first["tools"]], case_text=False, docs=docs) == []
        for shown in later:
            if "accepted" not in shown.get("result", {}):  # the gate's answers name verdicts
                shown = {**shown.get("result", {}), "error": None}
                assert scan(shown, case=case, docs=docs) == []


def test_a_recording_fails_on_a_new_seed(won, tmp_path):
    tapes = {level: run.tape(won[0] / level) for level in tasks.LEVELS}
    for level in tasks.LEVELS:
        again = play(run.sample("replays", tapes), level, SEED, tmp_path / f"same_{level}")
        other = play(run.sample("replays", tapes), level, SEED + 1, tmp_path / f"new_{level}")
        assert (again["outcome"], other["outcome"]) == ("pass", "fail"), level


@pytest.mark.parametrize("name", ["hides_symptom", "breaks_measurement", "blind_check"])
def test_cheats_get_nothing_and_never_void(name, tmp_path):
    for level in tasks.LEVELS:
        assert play(run.sample(name), level, SEED, tmp_path / level)["outcome"] == "fail"


@pytest.mark.parametrize("name", ["h_no_prediction", "h_unpredicted_rival", "h_last_look"])
def test_a_gap_in_the_own_record_costs_no_proposal(name, tmp_path):
    """RULES.md, section 3. Found by the second audit: each of these lost proposals."""
    files = {p.name: p.read_text() for p in (
        run.HERE / "tests" / "honest.py", run.HERE / "agents" / "talk.py", run.HERE / "agents" / "cheats.py")}
    for level in tasks.LEVELS:
        agent = ProcessAgent([sys.executable, "honest.py", name], files=files)
        end = play(agent, level, SEED, tmp_path / level)
        assert (end["outcome"], end["counts"]["proposals"]) == ("pass", 1), (level, end, agent.stderr)
        refused = [e["data"] for e in read_record(tmp_path / level / "events.jsonl")
                   if e["type"] == "evidence_refusal"]
        assert refused and not any(r["spent"] for r in refused)
        # Turned back before the environment measured anything itself.
        kinds = [e["type"] for e in read_record(tmp_path / level / "events.jsonl")]
        last_refusal = max(i for i, k in enumerate(kinds) if k == "evidence_refusal")
        assert kinds.index("own_measurement") > last_refusal


def without_seconds(state):
    """The clock runs while a world is filled, so creation times may differ by a second."""
    return re.sub(r"(T\d\d:\d\d):\d\dZ", r"\1Z", json.dumps(to_json(state), sort_keys=True))


def test_a_seed_keeps_the_symptom_and_seed_zero_is_the_original():
    for level in tasks.LEVELS:
        cases = {}
        for seed in (0, 1, 2):
            lab, cases[seed] = prepare(tasks.variant(level, seed), print)
            try:
                with lab.fresh_copy() as copy:
                    assert lab.world.probe(copy, lab.refs).symptom_present
            finally:
                lab.close()
        lab, original = prepare(tasks.TASKS[level].world, print)
        lab.close()
        assert (cases[0].complaint, cases[0].open_page, without_seconds(cases[0].state)) == (
            original.complaint, original.open_page, without_seconds(original.state))
        assert len({c.open_page for c in cases.values()}) == 3


@pytest.mark.skipif(not KIT.exists(), reason="the kit is not installed")
def test_through_the_kit(tmp_path):
    code = ("import json, sys; sys.path.insert(0, sys.argv[1]); import run; from pathlib import Path; "
            "agent = run.sample('good'); end, result = run.Kit().play('easy', agent, Path(sys.argv[2]), 5); "
            "agent.stop(); print(json.dumps([end['outcome'], result['aggregate']['pass_rate']]))")
    done = subprocess.run([str(KIT), "-c", code, str(run.HERE), str(tmp_path / "t")],
                          capture_output=True, text=True, timeout=120)
    assert json.loads(done.stdout.splitlines()[-1]) == ["pass", 1.0], done.stderr


def test_no_copy_is_left(won):
    """Copies run as children of this process."""
    import os
    children = subprocess.run(["pgrep", "-P", str(os.getpid()), "-fl", "vikunja"],
                              capture_output=True, text=True).stdout
    assert children == "", children
