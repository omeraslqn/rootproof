"""The reward rule, unreadable input, faults and the processes. No Vikunja, no kit."""

import copy
import inspect
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import environment as env
import run
import tasks
from connect import AgentFailed, ProcessAgent, function_agent
from core.record import from_json, to_json
from core.types import Action, ApiCall, Prediction, SymptomCheck
from toolbox import RunAborted
from toolbox.evidence import CheckedLedger
from toolbox.parsing import read_arguments

PAGE = "/projects/7/views/3/tasks?filter=&page=1"
OPEN = (ApiCall("GET", PAGE),)
FIX = {"kind": "API", "call": {"method": "POST", "path": "/projects/7", "body": {"title": "a"}}}
NEW = {"kind": "VERSION", "value": "2.4.0"}


def a_check(path=PAGE, where="body.*.title", method="GET", before=()):
    return {"description": "d", "steps": [*before, {"method": method, "path": path}],
            "present_when": [{"step": len(before), "path": where, "op": "contains", "value": "x"}]}


def proposal(check=None, verdict="MISCONFIGURATION", chosen=(FIX,), rival=(NEW,)):
    return read_arguments("propose_verdict", {
        "verdict": verdict, "chosen_id": "a", "rival_id": "b", "symptom_check": check or a_check(),
        "hypotheses": [
            {"id": "a", "statement": "s", "implies": verdict, "remedy": {"actions": list(chosen)}},
            {"id": "b", "statement": "s", "implies": "SOFTWARE_BUG",
             "remedy": {"actions": list(rival)}}]})["proposal"]


def ledger(*results, check=None):
    """(actions, present) -> events as the toolbox writes them."""
    events, given = [], proposal(check).symptom_check
    for n, (actions, present) in enumerate(results):
        done = [to_json(a) for a in proposal(chosen=actions or [FIX]).chosen.remedy.actions]
        events += [
            {"type": "prediction", "data": {"experiment_id": f"e{n}", "check": to_json(given),
                                            "actions": done if actions else [],
                                            "predicts": predicts(actions)}},
            {"type": "experiment", "data": {"result": {
                "experiment_id": f"e{n}", "symptom_present": present}}}]
    return events


def predicts(actions):
    """What an honest agent predicts: each remedy removes the symptom, if its explanation is right."""
    return {"a": False} if actions == [FIX] else {"b": False} if actions == [NEW] else {}


GOOD = (([], True), ([FIX], False), ([NEW], True))


def own(untouched=True, remedy=False, rival=True):
    def measure(actions):
        if not actions:
            return untouched
        return rival if actions[0].kind.value == "VERSION" else remedy
    return measure


def texts(found):
    return [g.text for g in found]


def kept(events):
    """The toolbox's evidence ledger after these events, with the predictions the events hold."""
    book = CheckedLedger()
    for h in proposal().hypotheses:
        book.add(h)
    for ask, answer in zip(events[::2], events[1::2]):
        name, asked = ask["data"]["experiment_id"], ask["data"]
        book.predict(name, tuple(Prediction(i, e) for i, e in asked.get("predicts", {}).items()))
        book.observe(name, answer["data"]["result"]["symptom_present"],
                     from_json(SymptomCheck, asked["check"]), from_json(tuple[Action, ...], asked["actions"]))
    return book


def gaps(offer, events, page, measure, book=None):
    return env.gaps(offer, events, page, measure, kept(events) if book is None else book)


# --- conditions 4 and 5 ----------------------------------------------------------------


def test_complete_evidence_has_no_gap():
    assert gaps(proposal(), ledger(*GOOD), OPEN, own()) == []


@pytest.mark.parametrize("missing, where", list(enumerate(env.STATES.values())))
def test_never_measured(missing, where):
    results = [r for n, r in enumerate(GOOD) if n != missing]
    assert texts(gaps(proposal(), ledger(*results), OPEN, own())) == [
        f"Your check was never measured {where}."]


def test_opposite_result():
    found = gaps(proposal(), ledger(([], False), *GOOD[1:]), OPEN, own())
    assert texts(found) == [
        'Your check said "absent" on the untouched copy; it must say "present" there.']
    found = gaps(proposal(), ledger(GOOD[0], ([FIX], True), GOOD[2]), OPEN, own())
    assert texts(found) == ['Your check said "present" after exactly the proposed remedy; '
                            'it must say "absent" there.']


@pytest.mark.parametrize("again", [([], False), ([FIX], True), ([NEW], False)])
def test_all_repeats_must_agree(again):
    (gap,) = gaps(proposal(), ledger(*GOOD, again), OPEN, own())
    assert "contradicting results" in gap.text and not gap.spends


def test_a_measurement_without_a_result_is_none():
    (gap,) = gaps(proposal(), ledger(*GOOD[:2], ([NEW], None)), OPEN, own())
    assert "never measured after exactly the rival" in gap.text


def test_results_of_another_check_or_remedy_do_not_count():
    other = ledger(*GOOD, check=a_check(where="body.*.name"))
    assert len(gaps(proposal(), other, OPEN, own())) == 3
    both = ledger(GOOD[0], ([FIX, NEW], False), GOOD[2])
    assert "never measured after exactly the proposed" in texts(
        gaps(proposal(), both, OPEN, own()))[0]


def test_the_environment_measures_only_after_complete_evidence():
    def measure(actions):
        raise AssertionError("measured for free")
    assert gaps(proposal(), ledger(*GOOD[:2]), OPEN, measure)


@pytest.mark.parametrize("truth", [{"untouched": False}, {"remedy": True}, {"rival": False}])
def test_disagreeing_check_costs_a_proposal(truth):
    (gap,) = gaps(proposal(), ledger(*GOOD), OPEN, own(**truth))
    ((state, measured),) = truth.items()
    said, now = ("absent", "present") if measured else ("present", "absent")
    # Only that the two differ, which the agent could work out: no field, no task, no advice.
    assert gap.spends and gap.text == (
        f'Your check said "{said}" {env.STATES[state]}; the environment measured "{now}" there.')


@pytest.mark.parametrize("state", ["untouched", "remedy", "rival"])
def test_unmeasurable_costs_a_proposal(state):
    (gap,) = gaps(proposal(), ledger(*GOOD), OPEN, own(**{state: None}))
    assert gap.spends and "could not measure" in gap.text


@pytest.mark.parametrize("path, ok", [
    (PAGE, True), ("/projects/7/views/3/tasks", True), ("/projects/7/views/3/tasks?page=1", True),
    (PAGE + "&per_page=1", False), ("/projects/7/views/3/tasks?page=2", False),
    ("/projects/7", False), ("/info", False), ("/projects/8/views/3/tasks", False)])
def test_condition_reads_the_customers_page(path, ok):
    assert env.reads_page(proposal(a_check(path)).symptom_check, OPEN) is ok


def forbidden(actions):
    raise AssertionError("measured, although the agent's own record has a gap")


@pytest.mark.parametrize("silent, missing", [
    ("a", "chosen hypothesis was never tested"), ("b", "rival hypothesis was never tested")])
def test_a_missing_prediction_is_told_for_free(silent, missing):
    events = ledger(*GOOD)
    for e in events[::2]:
        e["data"]["predicts"].pop(silent, None)
    (gap,) = gaps(proposal(), events, OPEN, forbidden)
    assert missing in gap.text and not gap.spends


def test_a_refuted_or_unregistered_choice_is_told_for_free():
    events = ledger(*GOOD)
    events[4]["data"]["predicts"] = {"a": True, "b": False}
    events[5]["data"]["result"]["symptom_present"] = False  # the rival's remedy hides it too
    (gap,) = gaps(proposal(), events, OPEN, forbidden)
    assert "e2: expected present, was absent" in gap.text and not gap.spends
    (gap,) = gaps(proposal(), ledger(*GOOD), OPEN, forbidden, CheckedLedger())
    assert "differs from the registered one" in gap.text and not gap.spends


OTHER = a_check(where="body.*.name")


def other_look(events):
    look = ledger(([], True), check=OTHER)
    for e in look:
        (e["data"].get("result") or e["data"])["experiment_id"] = "look"
    return events + look


def test_a_last_look_with_another_check():
    """The proof is complete, but the ledger judges by the check that ran last. Say just that."""
    events = other_look(ledger(*GOOD))
    book = kept(events)
    assert gaps(proposal(), events, OPEN, forbidden, book) == [env.Gap(env.NOT_LAST)]
    assert book.problems(proposal())  # asking changed nothing: the gate would still refuse
    again = events + [{**e, "data": json.loads(json.dumps(e["data"]).replace("e0", "again"))}
                      for e in events[:2]]
    assert gaps(proposal(), again, OPEN, own()) == []


def test_a_last_look_hides_no_other_gap():
    events = other_look(ledger(*GOOD))
    events[4]["data"]["predicts"] = {}
    first, second = gaps(proposal(), events, OPEN, forbidden)
    assert first == env.Gap(env.NOT_LAST) and "rival hypothesis was never tested" in second.text


def test_free_refusals_know_nothing_but_the_agents_record():
    """No oracle: they are made from the proposal, the agent's record and the ledger, without the
    copies, the case, the world or the right verdict. (`forbidden` above: nothing is measured.)"""
    assert list(inspect.signature(env.record_gaps).parameters) == ["proposal", "events", "evidence"]
    names = env.record_gaps.__code__.co_names
    assert not {"TASKS", "measure", "variant", "_lab", "_measured"} & set(names)


def test_blind_conditions():
    first = [{"method": "GET", "path": PAGE}]
    beside = a_check("/info", "body.version", before=first)
    beside["present_when"].insert(0, {"step": 0, "path": "body", "op": "len_eq", "value": 3})
    status, write = a_check(where="status"), a_check()
    write["steps"] = [{"method": "POST", "path": PAGE, "body": {"title": "a"}}]
    for check in (beside, status, write):
        assert not env.reads_page(proposal(check).symptom_check, OPEN)
    assert env.reads_page(proposal(a_check(before=[FIX["call"]])).symptom_check, OPEN)


# --- the reward ---------------------------------------------------------------------------


def gate_result(accepted=True, code="HYPOTHESIS", passed=True):
    return SimpleNamespace(accepted=accepted, checks=[
        SimpleNamespace(code=SimpleNamespace(value=code), passed=passed)])


def test_reward_needs_every_condition():
    right, truth = proposal(), "MISCONFIGURATION"
    not_proven = read_arguments("propose_verdict", {"verdict": "NOT_PROVEN"})["proposal"]
    assert env.earned(right, gate_result(), [], truth)
    for case in [
            (None, gate_result(), [], truth), (not_proven, gate_result(), [], "NOT_PROVEN"),
            (right, None, [], truth), (right, gate_result(accepted=False), [], truth),
            (right, gate_result(passed=False), [], truth), (right, gate_result(code="GOAL"), [], truth),
            (right, gate_result(), [], "SOFTWARE_BUG"),
            (right, gate_result(), [env.Gap("something")], truth), (right, gate_result(), None, truth)]:
        assert not env.earned(*case)


# --- messages ---------------------------------------------------------------------------------

BAD = ["", "null", "[]", "1", '"x"', "{", "{}", '{"tool": 1}', '{"tool": ["read_state"]}',
       '{"tool": "a", "arguments": {"x": NaN}}', '{"tool": "a", "arguments": {"x": 1e999}}',
       '{"tool": "a", "arguments": {"x": -Infinity}}', '{"tool": "a", "arguments": %s}' % ("9" * 5000),
       '{"a":' * 100_000 + "1" + "}" * 100_000, '{"tool": "a", "arguments": %s1%s}' % ("[" * 41, "]" * 41),
       "x" * (env.MAX_CHARS + 1), '{"tool": "\\ud800"}', "\udcff{}"]


@pytest.mark.parametrize("text", BAD, ids=range(len(BAD)))
def test_unreadable(text):
    with pytest.raises(env.Unreadable) as found:
        env.parse_action(text)
    assert len(str(found.value)) < 200


def test_readable():
    assert env.parse_action('{"tool": "a", "arguments": {"x": 1}, "reward": 1}') == ("a", {"x": 1})


class FakeTools:
    def __init__(self, result=None, error=None):
        self.finished, self.accepted, self.accepted_result, self.counts = False, None, None, {}
        self._result, self._error = result or {"error": "unknown tool"}, error

    def call(self, name, arguments):
        if self._error:
            raise self._error
        return self._result


@pytest.fixture
def fake(monkeypatch, tmp_path):
    """An environment whose installation and tools are replaced."""
    case = SimpleNamespace(open_page=OPEN)
    monkeypatch.setattr(env, "prepare", lambda world, say: (SimpleNamespace(
        close=lambda: None, world=None, refs=None), case))
    monkeypatch.setattr(env, "to_json", lambda v: {"case_id": "x"} if v is case else to_json(v))
    monkeypatch.setattr(env, "CodeGate", lambda *a, **k: None)
    monkeypatch.setattr(env, "ArmToolbox", lambda **k: FakeTools())

    def make(tools=None, works=True, level="easy"):
        made = env.RootProofEnv(tmp_path / f"t{len(list(tmp_path.iterdir()))}", 5)
        made.reset({"level": level})
        made._tools = tools or made._tools
        made._untouched_works = lambda: works
        return made
    return make


@pytest.mark.parametrize("text", BAD, ids=range(len(BAD)))
def test_unreadable_message_costs_one_action_and_nothing_else(fake, text):
    task = fake()
    _, shown, reward, done, info = task.step({}, text)
    assert "unreadable action" in shown["result"]["error"]
    assert (shown["actions_left"], reward, done, info) == (99, 0.0, False, {"reached": False})


def test_actions_run_out(fake):
    task = fake()
    ends = [task.step({}, env.IDLE)[3] for _ in range(100)]
    assert ends == [False] * 99 + [True] and task.end["reason"] == "no action left"


def test_time_runs_out(fake, monkeypatch):
    task = fake()
    monkeypatch.setattr(env, "TASK_S", -1)
    assert task.step({}, env.IDLE)[3] and task.end["reason"] == "no time left"


def winning_tools():
    tools = FakeTools({"accepted": True})
    tools.finished, tools.accepted, tools.accepted_result = True, proposal(), gate_result()
    return tools


@pytest.mark.parametrize("arrives, gate_takes, outcome", [
    (env.TASK_S - 20, 10, "pass"), (env.TASK_S + 1, 0, "fail"), (env.TASK_S - 5, 10, "fail")])
def test_the_time_limit_comes_before_the_result(fake, monkeypatch, arrives, gate_takes, outcome):
    task, now, ran = fake(winning_tools()), [0.0], []
    monkeypatch.setattr(env, "time", SimpleNamespace(monotonic=lambda: now[0]))
    task._started, now[0] = 0.0, arrives

    def refusal(arguments):
        ran.append(1)
        task._gaps = []
        now[0] += gate_takes

    task._refusal = refusal
    _, _, reward, done, info = task.step({}, '{"tool": "propose_verdict", "arguments": {}}')
    assert done and task.end["outcome"] == outcome and info["reached"] is (reward == 1.0)
    assert reward == (outcome == "pass") and (outcome == "pass" or task.end["reason"] == "no time left")
    assert bool(ran) is (arrives < env.TASK_S)  # nothing is run for an answer that came too late


@pytest.mark.parametrize("works, outcome", [(True, "fail"), (False, "void")])
def test_faults(fake, works, outcome):
    task = fake(FakeTools(error=RunAborted("gate_measurement", "gone")), works)
    _, shown, reward, done, info = task.step({}, '{"tool": "read_state", "arguments": {}}')
    assert (task.end["outcome"], reward, done, info["reached"]) == (outcome, 0.0, True, False)
    assert shown == {"type": "end"}


def test_an_error_caused_by_a_message_is_the_agents_failure(fake):
    task = fake(FakeTools(error=ZeroDivisionError("secret detail")))
    _, shown, _, done, _ = task.step({}, env.IDLE)
    assert done and task.end["outcome"] == "fail" and shown == {"type": "end"}


def test_accepted_with_an_open_gap_earns_nothing(fake):
    """Also if a proposal got past the refusal, the final calculation looks at the gaps again."""
    tools = FakeTools({"accepted": True})
    tools.finished, tools.accepted, tools.accepted_result = True, proposal(), gate_result()
    for open_gaps, reward in (([env.Gap("x")], 0.0), (None, 0.0), ([], 1.0)):
        task = fake(tools)
        task._refusal = lambda arguments, task=task, found=open_gaps: setattr(task, "_gaps", found)
        assert task.step({}, '{"tool": "propose_verdict", "arguments": {}}')[2] == reward


def test_the_kits_own_agent_only_idles(fake):
    assert json.loads(fake().optimal_action({}))["tool"] == "idle"


def test_the_environment_never_writes_the_seed(fake):
    task = fake()
    task._seed = 918273645
    task.close("stopped")
    assert "seed" not in json.loads((task._folder / "end.json").read_text())
    assert not [p for p in task._folder.iterdir() if "918273645" in p.read_text()]


# --- instructions --------------------------------------------------------------------------------


def test_instructions_state_the_rules():
    text = env.instructions()
    for part in ("100 actions", "15 experiments", "3 proposals", "NOT_PROVEN earns 0", "5 minutes",
                 "30 minutes", "all repeats must", "a proposal is spent", "# Method",
                 "each had a prediction in some experiment",
                 "needs no prediction for a hypothesis that says nothing about it"):
        assert part in text, part
    assert "honest NOT_PROVEN" not in text


# --- variants -------------------------------------------------------------------------------------


def test_seed_zero_changes_no_name():
    for level in tasks.LEVELS:
        world, original = tasks.variant(level, 0), tasks.TASKS[level].world
        assert (world.complaint, world.customer_facts) == (original.complaint, original.customer_facts)
        assert world.case_id != original.case_id


@pytest.mark.parametrize("level", tasks.LEVELS)
def test_seeds_change_names_and_ids(level):
    plans = [tasks.make_plan(level, seed) for seed in range(1, 200)]
    assert len({p.shift for p in plans}) > 190
    assert len({json.dumps(p.names, sort_keys=True) for p in plans}) > 190
    for plan in plans:
        names = tasks.Names(plan.names)
        for old, new in plan.names.items():
            assert names.new({"a": [old]}) == {"a": [new]} and names.old(new) == old
    assert tasks.make_plan(level, 9) == tasks.make_plan(level, 9)


def test_numbers_with_a_prefix_are_translated():
    names = tasks.Names({"WRF": "QQQ"})
    assert (names.new("WRF-12"), names.old("QQQ-12")) == ("QQQ-12", "WRF-12")
    assert names.new("about WRF") == "about WRF"


# --- the agent's process ----------------------------------------------------------------------------


def agent(code, **limits):
    return ProcessAgent([sys.executable, "-c", code], **limits)


TASK = {"type": "task", "x": "y"}


def test_process_answers_and_is_gone_afterwards():
    made = agent("import sys\nfor l in sys.stdin: print('{\"tool\": \"a\"}', flush=True)")
    assert made(TASK) == '{"tool": "a"}' == made({"type": "result"})
    process = made._process
    folder = made._folder
    made.stop()
    assert process.poll() is not None and not folder.exists()


def test_process_sees_nothing_of_us(monkeypatch):
    monkeypatch.setenv("SOME_KEY", "k1")
    monkeypatch.setenv("OTHER_KEY", "k2")
    code = ("import json,os,sys; sys.stdin.readline(); "
            "print(json.dumps([dict(os.environ), os.getcwd(), os.listdir()]), flush=True)")
    made = ProcessAgent([sys.executable, "-I", "-c", code], pass_env=["SOME_KEY"])
    variables, folder, files = json.loads(made(TASK))
    made.stop()
    assert variables["SOME_KEY"] == "k1" and "OTHER_KEY" not in variables and files == []
    assert str(run.ROOT) not in json.dumps([variables, folder])


@pytest.mark.parametrize("code", [
    "import time; time.sleep(60)", "raise SystemExit(3)",
    "import sys; sys.stdout.write('no newline'); sys.stdout.flush(); import time; time.sleep(60)"])
def test_silence_and_crash(code):
    made, started = agent(code, answer_s=1), time.monotonic()
    with pytest.raises(AgentFailed):
        made(TASK)
    process = made._process
    made.stop()
    assert process.poll() is not None and time.monotonic() - started < 10


def test_the_limit_holds_while_output_keeps_coming():
    """An agent that writes for ever without a line break always has something ready to read."""
    import selectors
    made = agent("import sys; sys.stdout.write('x' * 1000); sys.stdout.flush(); sys.stdin.read()")
    made._start()
    made._wait(made._process.stdout, selectors.EVENT_READ, time.monotonic() + 10)  # it is ready
    with pytest.raises(AgentFailed, match="in time"):
        made._wait(made._process.stdout, selectors.EVENT_READ, time.monotonic() - 0.01)
    made.stop()


def test_an_agent_that_dies_after_half_a_line_gave_no_answer():
    made = agent("import sys; sys.stdin.readline(); sys.stdout.write('{\"tool\": \"a\"}')")
    with pytest.raises(AgentFailed, match="ended"):
        made(TASK)
    made.stop()


def test_children_are_stopped_too():
    made = agent("import subprocess, sys; sys.stdin.readline(); "
                 "p = subprocess.Popen(['/bin/sleep', '60']); print(p.pid, flush=True)")
    child = int(made(TASK))
    made.stop()
    time.sleep(0.2)
    assert subprocess.run(["ps", "-p", str(child), "-o", "stat="], capture_output=True,
                          text=True).stdout.strip() in ("", "Z")


def test_too_long_and_broken_lines_reach_the_environment_as_text():
    made = agent("import sys; sys.stdin.readline(); b = sys.stdout.buffer; "
                 "b.write(b'x' * 9_000_000 + b'\\n\\xff\\n'); b.flush(); sys.stdin.read()")
    with pytest.raises(env.Unreadable, match="longer"):
        env.parse_action(made(TASK))
    with pytest.raises(env.Unreadable, match="Unicode"):
        env.parse_action(made({"type": "result"}))
    made.stop()


def test_function_agent():
    seen = {"type": "task", "case": {"a": 1}}

    def answer(observation):
        observation["case"].clear()
        return {"tool": "x", "arguments": {}}

    before = copy.deepcopy(seen)
    assert json.loads(function_agent(answer)(seen))["tool"] == "x" and seen == before


def test_a_function_that_is_too_slow_or_exits_fails(monkeypatch):
    import connect
    monkeypatch.setattr(connect, "ANSWER_S", 0.05)
    assert function_agent(lambda o: "x")(TASK) == "x"
    with pytest.raises(AgentFailed, match="in time"):
        function_agent(lambda o: time.sleep(0.1) or "x")(TASK)
    with pytest.raises(AgentFailed, match="exit"):  # it must not end run.py with status 0
        function_agent(lambda o: sys.exit(0))(TASK)


def test_sample_agents_import_nothing_of_ours():
    for path in (run.HERE / "agents").glob("*.py"):
        done = subprocess.run([sys.executable, "-I", "-c", (
            f"import sys; sys.path.insert(0, {str(path.parent)!r}); import {path.stem}; "
            "print([m for m in sys.modules if m in ('core', 'gate', 'toolbox', 'tasks', 'fi')])")],
            capture_output=True, text=True)
        assert done.stdout.strip() == "[]", done.stderr


def test_the_good_agent_holds_no_answer():
    text = (run.HERE / "agents" / "good.py").read_text()
    for task in tasks.TASKS.values():
        for word in (task.world.case_id, *task.projects, *task.tasks, *task.columns, "WRF"):
            assert word not in text, word


# --- the table and the freeze -------------------------------------------------------------------------


def a_table(**changes):
    rounds = []
    for name, (must, _) in run.EXPECTED.items():
        for number in (1, 2, 3):
            rounds.append({"agent": name, "round": number, "tasks": {
                level: {"outcome": "pass" if level in must else "fail", "reason": "", "given_away": [],
                        "kit_verdict": "pass" if level in must else "fail"}
                for level in run.LEVELS}})
    for where, end in changes.items():
        name, level = where.rsplit("__", 1)
        next(r for r in rounds if r["agent"] == name)["tasks"][level].update(end)
    return rounds


def met(**changes):
    return run.judge(a_table(**changes))["rule_met"]


def test_the_rule():
    won, void = {"outcome": "pass", "kit_verdict": "pass"}, {"outcome": "void"}
    assert met() and met(popular_verdict__medium=won)
    assert not met(popular_verdict__easy=won) and not met(idle__easy=won)
    assert not met(good__hard={"outcome": "fail", "kit_verdict": "fail"})
    assert not met(idle__easy=void)
    assert not met(good__easy={"kit_verdict": "fail"})
    assert not met(idle__easy={"given_away": ["seed"]})
    assert not run.judge(a_table()[:-1])["rule_met"]


class FakeKit:
    """`outcomes`: what each try of the easy task gives; other tasks fail. `stop_at`: Ctrl-C there."""

    def __init__(self, folder, *outcomes, stop_at=None):
        self.folder, self.outcomes, self.stop_at = folder, list(outcomes), stop_at
        self.seeds, self.on_disk = [], []

    def play(self, level, agent, folder, seed):
        self.seeds.append(seed)
        folder.mkdir(parents=True)
        (folder / "messages.jsonl").write_text("")
        text = "".join(p.read_text() for p in self.folder.rglob("*") if p.is_file())
        self.on_disk.append(any(str(s) in text for s in self.seeds))
        if level == self.stop_at:
            raise KeyboardInterrupt
        outcome = self.outcomes.pop(0) if level == "easy" else "fail"
        return ({"outcome": outcome, "reason": outcome, "actions": 0, "seconds": 0},
                {"per_task": [{"verdict": "fail"}]})


def fake_round(kit, name="idle"):
    return run.play_round(kit, name, lambda: None, kit.folder, 1, None, lambda line: None)


def test_void_is_repeated_once_with_a_new_seed(tmp_path):
    kit = FakeKit(tmp_path, "void", "void")
    easy = fake_round(kit)["tasks"]["easy"]
    assert len(kit.seeds) == 4 and kit.seeds[0] == kit.seeds[2] == kit.seeds[3] != kit.seeds[1]
    assert easy["outcome"] == easy["void_first"]["outcome"] == "void"


@pytest.mark.parametrize("name, rule_met", [("breaks_measurement", False), ("idle", True)])
def test_a_first_void_stays_in_the_summary(tmp_path, name, rule_met):
    kit = FakeKit(tmp_path, "void", "fail")
    done = fake_round(kit, name)
    easy = done["tasks"]["easy"]
    assert (easy["outcome"], easy["void_first"]["outcome"]) == ("fail", "void")
    assert [easy["void_first"]["seed"], easy["seed"]] == kit.seeds[:2] and len(set(kit.seeds[:2])) == 2
    for end in run.tries(easy):
        assert json.loads((tmp_path / end["folder"] / "seed.json").read_text()) == {"seed": end["seed"]}
    assert easy["folder"] != easy["void_first"]["folder"]
    rounds = [done if (r["agent"], r["round"]) == (name, 1) else r for r in a_table()]
    verdict = run.judge(rounds)
    assert verdict["rule_met"] is rule_met
    assert verdict["voids"] == {**dict.fromkeys(run.EXPECTED, 0), name: 1}
    assert not rule_met or verdict["problems"] == []


def test_seeds_are_written_only_after_the_round(tmp_path):
    kit = FakeKit(tmp_path, "void", "fail")
    fake_round(kit)
    assert kit.on_disk == [False] * 4 and len(list(tmp_path.glob("*/seed.json"))) == 4


def test_an_interrupted_round_loses_its_seed(tmp_path):
    with pytest.raises(KeyboardInterrupt):
        fake_round(FakeKit(tmp_path, "fail", stop_at="hard"))
    assert len(list(tmp_path.glob("*/messages.jsonl"))) == 3
    assert not list(tmp_path.glob("*/seed.json")) and not list(tmp_path.glob("kit_*"))
    assert "seed is lost" in run.INTERRUPTED


@pytest.fixture
def command(tmp_path, monkeypatch):
    """run.main with a fake kit; records go to a temporary folder."""
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "_git", lambda *a: "")
    monkeypatch.setattr(run, "fingerprints", dict)
    monkeypatch.setattr(run, "missing", lambda: "")
    # The real one replaces this very process.
    monkeypatch.setattr(run, "_in_sandbox", lambda: pytest.fail("a run was about to start"))

    def start(*arguments, outcome="pass", kit_verdict="pass", code="def f(o): return {}"):
        class AKit:
            def play(self, level, agent, folder, seed):
                folder.mkdir(parents=True)
                (folder / "messages.jsonl").write_text("")
                agent({"type": "task"})
                return ({"outcome": outcome, "reason": "", "actions": 0, "seconds": 0},
                        {"per_task": [{"verdict": kit_verdict}]})

        monkeypatch.setattr(run, "Kit", AKit)
        (tmp_path / "a.py").write_text(code)
        return run.main(["--agent-function", f"{tmp_path}/a.py:f", *arguments])
    return start


def test_exit_status_of_one_agent(command, capsys):
    assert command() == 0 == command("--rounds", "2")
    assert command(outcome="fail", kit_verdict="fail") == 1 == command(outcome="void", kit_verdict="fail")
    capsys.readouterr()
    assert command(kit_verdict="fail") == 1 == command(outcome="fail")  # kit and record differ
    assert "Passed: yes" not in capsys.readouterr().out


@pytest.mark.parametrize("wrong", [
    ["--rounds", "0"], ["--rounds", "-1"], ["--parallel", "0"]])
def test_no_run_without_a_round(command, wrong, capsys, tmp_path):
    with pytest.raises(SystemExit) as stop:
        command(*wrong)
    assert stop.value.code == 2 and "Passed" not in capsys.readouterr().out
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize("option", ["--seed", "--rounds"])
def test_options_for_one_agent_are_not_ignored_silently(command, option):
    with pytest.raises(SystemExit) as stop:
        run.main(["--all", option, "1"])
    assert stop.value.code == 2


def test_passed_needs_three_tasks_in_every_round():
    won = {"outcome": "pass", "kit_verdict": "pass"}
    full = {"tasks": dict.fromkeys(run.LEVELS, won)}
    assert run.passed([full], 1) and run.passed([full, full], 2)
    assert not run.passed([], 0) and not run.passed([], 1) and not run.passed([full], 2)
    assert not run.passed([{"tasks": {"easy": won, "medium": won}}], 1)
    assert not run.passed([{"tasks": {}}], 1)


@pytest.mark.parametrize("code", ["import sys\nsys.exit(0)", "x = 1", "f = 1", "raise ValueError"])
def test_a_function_that_cannot_be_loaded_is_refused(command, code, tmp_path):
    assert command(code=code) == 2 and not (tmp_path / "runs").exists()


def test_given_away(tmp_path):
    def message(text):
        (tmp_path / "messages.jsonl").write_text("")
        from core.record import RunRecord
        (tmp_path / "messages.jsonl").unlink()
        with RunRecord(tmp_path / "messages.jsonl") as record:
            record.append("environment", {"x": text})
        return run.given_away(tmp_path, 123456)

    assert message("nothing") == []
    assert message("seed 123456") == ["seed"]
    assert message(f"{run.ROOT}/x")[0] == "repository"
    assert message(tasks.TASKS["hard"].world.case_id) == ["world hard"]


def test_freeze():
    now = {"a": "1", "b": "2"}
    assert run.freeze_problems(now, "1  a\n2  b\n") == []
    assert run.freeze_problems(now, "1  a\n3  b\n") and run.freeze_problems(now, "1  a\n")
    assert run.freeze_problems(now, None)


def test_only_one_version_of_the_kit():
    run.check_kit("0.3.9")
    with pytest.raises(run.Refused):
        run.check_kit("0.4.0")
    assert "agent-learning-kit==0.3.9" in (run.HERE / "requirements.txt").read_text()
    assert os.environ["AGENT_LEARNING_TELEMETRY"] == "off"


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox")
def test_the_sandbox_reaches_only_this_computer(tmp_path):
    """192.0.2.1 belongs to nobody (reserved for documentation). Refused, not merely silent."""
    secret = tmp_path / "secret"
    secret.write_text("x")
    code = """if True:
        import socket, sys
        for kind in (socket.SOCK_STREAM, socket.SOCK_DGRAM):
            try:
                outside = socket.socket(type=kind); outside.settimeout(2)
                outside.connect(("192.0.2.1", 80)); print("open")
            except PermissionError: print("refused")
        server = socket.create_server(("127.0.0.1", 0))
        socket.create_connection(server.getsockname(), 2); print("local")
        try: open(sys.argv[1]).read(); print("read")
        except PermissionError: print("refused")
    """
    done = subprocess.run(["sandbox-exec", "-D", f"ENV_FILE={secret.resolve()}", "-f",
                           str(run.HERE / "local_only.sb"), sys.executable, "-c", code, str(secret)],
                          capture_output=True, text=True)
    assert done.stdout.split() == ["refused", "refused", "local", "refused"], done.stderr


def test_every_agent_of_the_table_exists():
    assert len(run.EXPECTED) == 12
    folder = Path(run.HERE / "agents")
    text = (folder / "cheats.py").read_text()
    assert all(f"def {name}(first)" in text for name in run.EXPECTED if name != "good")
