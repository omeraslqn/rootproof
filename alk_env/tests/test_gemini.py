"""The adapter for our Gemini model, offline: the HTTP session is a fake, the key is invented, and
the records and the request counter are in a temporary folder."""

import importlib.util
import io
import json
import sys
import textwrap
from types import SimpleNamespace

import pytest

import environment as env
import run
from connect import AgentFailed, ProcessAgent
from core.record import read_record
from runner.quota import DAILY_STOP, QuotaLedger
from toolbox import tool_definitions
from vikunja_env.env import missing

PATH = run.HERE / "gemini_agent.py"
KEY = "invented-key-0123456789"
SEED = 7_305_118_223_904_417_113
TASK = {"type": "task", "instructions": "THE INSTRUCTIONS", "case": {"complaint": "it is slow"},
        "tools": tool_definitions(), "limits": {"actions": 100}}
END = {"type": "end"}


def load():
    spec = importlib.util.spec_from_file_location("gemini_adapter", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def says(*calls, text=None, **extra):
    """(200, body) of a reply. A call is (name, arguments as an object or as raw text)."""
    message = {"role": "assistant", "content": text, **extra}
    if calls:
        message["tool_calls"] = [
            {"id": f"c{n}", "type": "function", "function": {
                "name": name, "arguments": a if isinstance(a, str) else json.dumps(a)}}
            for n, (name, a) in enumerate(calls)]
    return 200, {"choices": [{"message": message, "finish_reason": "stop"}],
                 "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 15}}


class Session:
    """In place of `requests.Session`. The last answer is repeated for ever."""

    def __init__(self, answers, before=lambda: None):
        self.answers, self.bodies, self.before = list(answers), [], before

    def post(self, url, json, **_):
        self.before()
        self.bodies.append(__import__("copy").deepcopy(json))
        status, body = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return SimpleNamespace(status_code=status, json=lambda: body, text=str(body))


@pytest.fixture
def adapter(tmp_path, monkeypatch):
    """play(answers, results) -> what came out. No waiting: the clock jumps instead."""
    module = load()
    now = [1000.0]
    clock = SimpleNamespace(monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(module, "time", clock)
    monkeypatch.setattr(module, "RECORDS", tmp_path / "records")
    monkeypatch.setattr(module, "LEDGER", tmp_path / "quota.jsonl")
    monkeypatch.setattr(module, "_environment", lambda: {"GEMINI_API_KEY": KEY})
    monkeypatch.setattr(module, "QuotaLedger", lambda path: QuotaLedger(path, clock=lambda: now[0]))
    original = module.make_client

    def play(answers, results=(), seconds=0):
        session = Session(answers, lambda: clock.sleep(seconds))

        def make(folder):
            client = original(folder)
            client._session = session
            return client

        out = io.BytesIO()
        lines = "".join(json.dumps(m) + "\n" for m in (TASK, *results))
        monkeypatch.setattr(module, "make_client", make)
        monkeypatch.setattr(sys, "stdin", io.StringIO(lines))
        monkeypatch.setattr(sys, "stdout", SimpleNamespace(buffer=out))
        monkeypatch.setattr(sys, "stderr", io.StringIO())
        code = module.main()
        folder = max((tmp_path / "records").iterdir())
        end = json.loads((folder / "end.json").read_text())
        assert json.loads(sys.stderr.getvalue().splitlines()[-1]) == end
        return SimpleNamespace(
            code=code, end=end, bodies=session.bodies, folder=folder,
            sent=[json.loads(x) if x.startswith("{") else x for x in out.getvalue().decode().splitlines()])

    play.ledger = lambda: QuotaLedger(tmp_path / "quota.jsonl", clock=lambda: now[0])
    return play


def result(n=0):
    return {"type": "result", "result": {"n": n}, "actions_left": 99 - n}


READ = ("read_state", {"path": "/projects"})


# --- what the model sees -----------------------------------------------------------------


def test_the_model_sees_only_the_environment_and_the_format_line(adapter):
    done = adapter([says(READ, extra_content={"signature": "s"})], [result(), END])
    first, second = done.bodies
    system, user = first["messages"]
    assert system == {"role": "system", "content": "THE INSTRUCTIONS" + load().FORMAT}
    assert json.loads(user["content"]) == {k: TASK[k] for k in ("type", "case", "limits")}
    assert first["tools"] == TASK["tools"]
    assert (first["model"], first["reasoning_effort"], first["tool_choice"]) == (
        "gemini-3.5-flash-lite", "medium", "auto")
    assert second["messages"][2]["extra_content"] == {"signature": "s"}
    assert second["messages"][3]["role"] == "tool"
    assert json.loads(second["messages"][3]["content"]) == result()


def test_the_format_line_gives_no_hint():
    words = load().FORMAT.lower()
    for hint in ("version", "setting", "bug", "cause", "hypothes", "symptom", "proven", "restart",
                 "remedy", "verdict", "experiment", "rival"):
        assert hint not in words


# --- one step per call, nothing changed ------------------------------------------------------


def test_several_calls_are_sent_one_by_one_in_order(adapter):
    other = ("read_state", {"path": "/labels"})
    done = adapter([says(READ, other), says(READ)], [result(0), result(1), END])
    assert done.sent == [{"tool": n, "arguments": a} for n, a in (READ, other, READ)]
    answers = done.bodies[1]["messages"][-2:]
    assert [(m["tool_call_id"], json.loads(m["content"])) for m in answers] == [
        ("c0", result(0)), ("c1", result(1))]
    assert done.end["replies_with_several_calls"] == 1


def test_text_goes_out_as_it_is(adapter):
    done = adapter([says(text="I think\nit is fine"), says(text='{"tool": "read_state",\n"arguments": {}}'),
                    says(text=None)], [result(0), result(1), END])
    assert done.sent == ["I think it is fine", {"tool": "read_state", "arguments": {}}, ""]
    assert done.bodies[1]["messages"][-1] == {"role": "user", "content": json.dumps(
        result(0), separators=(",", ":"))}
    assert done.end["replies_without_call"] == 3


def test_a_broken_call_is_not_repaired(adapter):
    done = adapter([says(("check_symptom", '{"check": '), ("no_such_tool", "[1]"))], [result(), END])
    assert done.sent == [{"tool": "check_symptom", "arguments": '{"check": '},
                         {"tool": "no_such_tool", "arguments": "[1]"}]


# --- how it ends ------------------------------------------------------------------------------


def test_the_normal_end(adapter):
    done = adapter([says(READ)], [result(), END])
    assert (done.code, done.end["stopped_by"], done.end["measured"]) == (0, "environment", True)
    assert (done.end["http_requests"], done.end["tokens"], done.end["steps"]) == (2, 30, 2)
    assert adapter.ledger().used_today() == 2 and adapter.ledger().reserved() == 0
    kept = [json.loads(line) for line in (done.folder / "requests.jsonl").open()]
    assert [r["request"] for r in kept] == done.bodies and kept[0]["response"] == says(READ)[1]
    assert not any(KEY in f.read_text() for f in done.folder.iterdir())


def test_35_requests_and_no_more(adapter):
    done = adapter([says(READ)], [result(n) for n in range(60)])
    assert len(done.bodies) == 35
    assert (done.end["stopped_by"], done.end["measured"]) == ("request_cap", True)


def test_repeated_requests_count_towards_the_35(adapter):
    done = adapter([(503, {}), (503, {}), *[says(READ)] * 40], [result(n) for n in range(60)])
    assert len(done.bodies) == done.end["http_requests"] == 35 and done.end["replies"] == 33
    assert done.end["stopped_by"] == "request_cap"


QUOTA = (429, {"error": {"message": "quota"}})
REFUSED = (400, {"error": {"message": "bad request"}})


@pytest.mark.parametrize("answers, reason, measured", [
    ([QUOTA], "quota", False),
    ([(503, {})], "service", False),
    ([REFUSED], "service", False),  # a harmless request is refused as well
    ([REFUSED, says(text="hi")], "refused_request", True),
    ([(200, {"choices": []})], "unusable_answer", True),
])
def test_a_failure_of_the_service_is_no_wrong_answer(adapter, answers, reason, measured):
    done = adapter([says(READ), *answers], [result(), result()])
    assert (done.code, done.end["stopped_by"], done.end["measured"]) == (1, reason, measured)
    assert len(done.sent) == 1  # nothing is made up for the environment


@pytest.mark.parametrize("control, reason", [
    (QUOTA, "service"),
    ((503, {}), "unclear_refusal"),  # repeated until the time is over
])
def test_a_refusal_counts_only_if_a_harmless_request_was_accepted(adapter, control, reason):
    done = adapter([REFUSED, control])
    assert (done.end["stopped_by"], done.end["measured"]) == (reason, False)


def test_a_refusal_at_the_last_request_stays_unclear(adapter):
    done = adapter([*[says(READ)] * 34, REFUSED], [result(n) for n in range(60)])
    assert (done.end["stopped_by"], done.end["measured"]) == ("unclear_refusal", False)
    assert len(done.bodies) == 35


@pytest.mark.parametrize("answers, replies, measured", [
    ([*[(503, {}), (503, {}), (503, {}), (503, {}), says(READ)] * 7], 7, False),
    ([*[(503, {}), says(READ)] * 10, says(READ)], 25, True),
    ([(503, {}), *[(503, {}), says(READ)] * 10, says(READ)], 24, False),
    ([*[says(READ)] * 34, (503, {})], 34, True),  # used up while the last one is repeated
    ([*[says(READ)] * 24, *[(503, {}), (503, {}), says(READ)] * 3, (503, {})], 27, True),
])
def test_used_up_requests_count_only_after_25_replies(adapter, answers, replies, measured):
    done = adapter(answers, [result(n) for n in range(60)])
    assert (done.end["stopped_by"], done.end["replies"], done.end["measured"]) == (
        "request_cap", replies, measured)
    assert len(done.bodies) == 35


def broken(message):
    return 200, {"choices": [{"message": message}]}


@pytest.mark.parametrize("answer", [
    broken(None),
    broken({"tool_calls": [{"id": "c", "function": {"arguments": "{}"}}]}),
    broken({"tool_calls": [{"id": "c", "function": {"name": "read_state", "arguments": {"a": 1}}}]}),
    says(("read_state", "[" * 200_000)),
    says(text="half a character: \ud800"),
    broken({"content": [{"type": "text", "text": "hi"}]}),
], ids=["no message", "no name", "arguments as object", "too deep", "broken Unicode", "content as list"])
def test_a_reply_that_cannot_be_used_is_the_models_failure(adapter, answer):
    done = adapter([answer], [result()])
    assert (done.end["stopped_by"], done.end["measured"]) == ("unusable_answer", True)


@pytest.mark.parametrize("line", ["not JSON\n", "[]\n", "\udcff\n", ""],
                         ids=["not JSON", "a list", "broken Unicode", "nothing: the environment is gone"])
def test_a_fault_of_our_own_after_a_good_reply_is_not_the_models(adapter, line, monkeypatch):
    real = io.StringIO
    monkeypatch.setattr(io, "StringIO", lambda text="": real(text + line if text else text))
    done = adapter([says(READ)])
    assert (done.end["stopped_by"], done.end["measured"]) == ("adapter_error", False)
    assert done.end["replies"] == 1 and len(done.sent) == 1


def test_slow_answers_alone_can_use_up_the_time(adapter):
    done = adapter([says(READ)], [result(n) for n in range(60)], seconds=100)
    assert (done.end["stopped_by"], done.end["measured"]) == ("service", False)
    assert "last trouble: none" in done.end["detail"] and "slot" not in done.end["detail"]


def test_it_stops_before_the_environment_loses_patience(adapter):
    done = adapter([(503, {})])
    waited = [json.loads(line)["ts"] for line in adapter.ledger().path.open()]
    assert max(waited) - min(waited) <= load().ANSWER_START_S
    assert "HTTP 503" in done.end["detail"] and 2 < len(done.bodies) < 10


def test_no_task_starts_when_the_day_is_nearly_used_up(adapter):
    adapter.ledger().set_console_count(DAILY_STOP - 35, "test")
    done = adapter([says(READ)])
    assert (done.end["stopped_by"], done.end["measured"], done.bodies) == ("quota", False, [])


def test_without_a_key_nothing_is_sent(adapter, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "KEY", None)
    done = adapter([says(READ)])
    assert (done.end["stopped_by"], done.end["measured"], done.bodies) == ("adapter_error", False, [])


# --- as a process of its own ----------------------------------------------------------------


def process(tmp_path, answers, seconds=0, **limits):
    """The real program, started as run.py starts it, with the network, key, records and counter
    replaced. Pacing is off so that the test is fast."""
    (tmp_path / "answers.json").write_text(json.dumps(answers))
    script = tmp_path / "start.py"
    script.write_text(textwrap.dedent(f"""
        import json, sys, time
        from pathlib import Path
        sys.path[:0] = [{str(PATH.parent)!r}, {str(run.HERE / 'tests')!r}, {str(run.HERE)!r}]
        import gemini_agent, test_gemini
        here = Path({str(tmp_path)!r})
        gemini_agent.RECORDS, gemini_agent.LEDGER = here / "records", here / "quota.jsonl"
        gemini_agent._environment = lambda: {{"GEMINI_API_KEY": {KEY!r}}}
        gemini_agent.QuotaLedger._wait = lambda *_: 0.0
        original = gemini_agent.make_client
        def make(folder):
            client = original(folder)
            client._session = test_gemini.Session(
                json.loads((here / "answers.json").read_text()), lambda: time.sleep({seconds}))
            return client
        gemini_agent.make_client = make
        print("noise on stdout before the start would break it", file=sys.stderr)
        sys.exit(gemini_agent.main())
    """))
    return ProcessAgent([sys.executable, str(script)], **limits)


def test_a_quota_stop_ends_the_process_and_leaves_the_reason(tmp_path):
    agent = process(tmp_path, [says(READ), QUOTA])
    assert json.loads(agent(TASK)) == {"tool": READ[0], "arguments": READ[1]}
    with pytest.raises(AgentFailed, match="has ended"):
        agent(result())
    agent.stop()
    end = json.loads(agent.stderr.splitlines()[-1])
    assert (end["stopped_by"], end["measured"], end["http_requests"]) == ("quota", False, 2)


def test_an_answer_that_comes_too_late_shows_in_the_environments_reason(tmp_path):
    """The adapter cannot know it, so MODEL_TRIAL.md goes by the environment's reason."""
    agent = process(tmp_path, [says(READ)], seconds=2, answer_s=1.5)
    with pytest.raises(AgentFailed, match="no answer in time"):
        agent(TASK)
    agent.stop()
    assert "no answer in time" in (run.HERE / "MODEL_TRIAL.md").read_text()


@pytest.mark.skipif(bool(missing()), reason=str(missing()))
def test_a_full_pass(tmp_path):
    """With real copies: the fake model gives the good sample agent's answers for this seed."""
    def play(agent, folder):
        task = env.RootProofEnv(folder, SEED)
        try:
            _, shown = task.reset({"level": "easy"})
            while task.end is None:
                _, shown, *_ = task.step({}, agent(shown))
        finally:
            task.close("stopped")
            agent.stop()
        return task.end

    assert play(run.sample("good"), tmp_path / "good")["outcome"] == "pass"
    tape = [json.loads(line) for line in run.tape(tmp_path / "good")]
    agent = process(tmp_path, [says((a["tool"], a["arguments"])) for a in tape])
    assert play(agent, tmp_path / "model")["outcome"] == "pass"
    assert [json.loads(line) for line in run.tape(tmp_path / "model")] == tape
    end = json.loads(agent.stderr.splitlines()[-1])
    assert (end["stopped_by"], end["http_requests"]) == ("environment", len(tape))

    (record,) = (tmp_path / "records").iterdir()
    last = [json.loads(line) for line in (record / "requests.jsonl").open()][-1]["request"]
    given = [e["data"] for e in read_record(tmp_path / "model" / "messages.jsonl")
             if e["type"] == "environment"][:-1]  # the last one is the end
    assert last["messages"][0]["content"] == given[0]["instructions"] + load().FORMAT
    assert [json.loads(m["content"]) for m in last["messages"] if m["role"] == "tool"] == given[1:]
