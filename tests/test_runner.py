"""Runner and quota ledger. The model is a local stub server and the gate a
fake one; the Vikunja copies are real."""

import contextlib
import gzip
import json
import multiprocessing
import os
import subprocess
import threading
import time
from dataclasses import replace
from datetime import datetime, timezone
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest
import requests
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

from core import (
    Action, CheckCode, GateCheck, GateResult, Hypothesis, Proposal, Remedy, Verdict, read_record,
)
from gate import CodeGate
from llm.tracing import TraceTarget
from runner import POLICIES, Arm, DailyLimit, QuotaLedger, dummy_arm, run_batch
from runner.__main__ import LEDGER, ROOT, all_worlds, awake, main
from runner.batch import (
    Refused, Settings, Slot, attempts, check_trace, own_action_failed, read_events, why_skip, worst_case,
)
from runner.llm import BACKOFF_S, JITTER, CountingClient
from runner.quota import is_alive, quota_day, this_process
from scorer.score import Score

CASE = "case-rbyo"
MODEL = {"provider": "local", "name": "stub", "reasoning_effort": "medium"}
PROPOSAL = Proposal(
    Verdict.SOFTWARE_BUG,
    (Hypothesis("h1", "one", Verdict.SOFTWARE_BUG, Remedy((Action.version("2.4.0"),))),
     Hypothesis("h2", "two", Verdict.MISCONFIGURATION,
                Remedy((Action.server_setting("service.enabletotp", "false"),)))), "h1", "h2")


class FakeGate:
    """FAKE: measures nothing; accepts, rejects or, with None, cannot measure."""

    def __init__(self, accept):
        self.accept = accept

    def evaluate(self, case, proposal, ledger):
        if self.accept is None:
            return GateResult(proposal.verdict, (GateCheck(CheckCode.MEASUREMENT, False),))
        return GateResult(proposal.verdict, (GateCheck(CheckCode.GOAL, self.accept),))


class FakeClock:
    def __init__(self, now=1_798_000_000.0):
        self.now, self.slept = now, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


# --- quota ---------------------------------------------------------------------------

def ledger_with(tmp_path, clock=None):
    clock = clock or FakeClock()
    return QuotaLedger(tmp_path / "q.jsonl", clock, clock.sleep), clock


def test_quota_day_turns_at_eleven_turkish_time():
    # 2026-12-23 07:59 and 08:00 UTC are 10:59 and 11:00 in Turkey.
    assert quota_day(1_798_012_740) == "2026-12-22"
    assert quota_day(1_798_012_800) == "2026-12-23"


def test_pace_stays_at_twelve_calls_a_minute(tmp_path):
    ledger, clock = ledger_with(tmp_path)
    times = []
    for _ in range(40):
        ledger.acquire("r", 100)
        times.append(clock.now)
    assert max(sum(t <= u < t + 60 for u in times) for t in times) == 12


def test_pace_stays_below_the_token_limit_and_uses_real_counts(tmp_path):
    ledger, clock = ledger_with(tmp_path)
    start = clock.now
    first = ledger.acquire("r", 150_000)
    ledger.acquire("r", 60_000)
    assert clock.now - start >= 60  # 210K would not fit into one minute
    ledger.settle(first, 200, 1_000)
    clock.now += 100
    start = clock.now
    ledger.settle(ledger.acquire("r", 150_000), 200, 1_000)
    ledger.acquire("r", 150_000)
    assert clock.now - start == pytest.approx(5)  # the real count left room
    with pytest.raises(ValueError):
        ledger.acquire("r", 200_001)


def test_daily_count_includes_failures_and_the_console_offset(tmp_path):
    ledger, clock = ledger_with(tmp_path)
    ledger.settle(ledger.acquire("r", 1), 503, None)
    ledger.acquire("r", 1)  # never answered
    assert ledger.used_today() == 2
    assert ledger.set_console_count(14, "test") == 14
    ledger.acquire("r", 1)
    assert ledger.used_today() == 15
    assert ledger.set_console_count(10, "test") == 10  # a mistyped count can be corrected
    assert ledger.set_console_count(1, "test") == 3  # but not below what we counted ourselves
    clock.now += 86_400
    assert ledger.used_today() == 0


def test_a_run_that_might_not_finish_is_refused(tmp_path):
    ledger, _ = ledger_with(tmp_path)
    ledger.set_console_count(429, "test")
    ledger.reserve("a", 25)  # worst case 454
    with pytest.raises(DailyLimit):
        ledger.reserve("b", 26)  # 480 is not below 480
    ledger.reserve("b", 25)
    ledger.acquire("a", 1)
    assert (ledger.used_today(), ledger.reserved()) == (430, 49)  # an attempt uses its reservation
    ledger.release("a")
    assert ledger.reserved() == 25


def test_reservations_of_dead_processes_do_not_count(tmp_path):
    ledger, _ = ledger_with(tmp_path)
    child = multiprocessing.get_context("spawn").Process(target=os.getpid)
    child.start()
    child.join()
    ledger.reserve("gone", 25)
    ledger.path.write_text(ledger.path.read_text().replace(
        f'"pid": {os.getpid()}', f'"pid": {child.pid}'))
    assert ledger.reserved() == 0


def test_the_daily_stop_holds_inside_a_run(tmp_path):
    ledger, _ = ledger_with(tmp_path)
    ledger.set_console_count(478, "test")
    ledger.acquire("r", 1)
    with pytest.raises(DailyLimit):
        ledger.acquire("r", 1)
    assert ledger.used_today() == 479


def _acquire_many(path, results):
    ledger = QuotaLedger(path, sleep=lambda _: None, clock=FakeStep())
    results.put([ledger.acquire("r", 1) for _ in range(20)])


class FakeStep:
    """Moves on by itself, so pacing loops end without real waiting."""

    def __init__(self):
        self.now = 1_798_000_000.0

    def __call__(self):
        self.now += 1.0
        return self.now


def test_processes_share_one_count(tmp_path):
    context = multiprocessing.get_context("spawn")
    results = context.Queue()
    workers = [context.Process(target=_acquire_many, args=(tmp_path / "q.jsonl", results))
               for _ in range(3)]
    for worker in workers:
        worker.start()
    names = [n for _ in workers for n in results.get(timeout=30)]
    for worker in workers:
        worker.join()
    assert len(set(names)) == 60
    ledger, _ = ledger_with(tmp_path)
    assert ledger.used_today() == 60


# --- runs --------------------------------------------------------------------------------------

@pytest.fixture
def model():
    """Stub chat server. `replies` holds (status, message or error)."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            stub.requests += 1
            status, content = stub.replies.pop(0) if stub.replies else (200, "ok")
            if stub.delays:
                time.sleep(stub.delays.pop(0))
            body = {"error": {"message": content}} if status != 200 else {
                "choices": [{"message": content if isinstance(content, dict) else
                             {"role": "assistant", "content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 18}}
            if status == "raw":
                status, body = 200, content
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stub = SimpleNamespace(replies=[], requests=0, delays=[],
                           url=f"http://127.0.0.1:{server.server_port}/v1")
    yield stub
    server.shutdown()


@pytest.fixture
def batch(tmp_path, model, monkeypatch):
    monkeypatch.setattr("runner.llm.JITTER", (1.0, 1.0))
    clock = FakeClock()
    ledger = QuotaLedger(tmp_path / "quota" / "q.jsonl", clock, clock.sleep)

    def go(name, run, accept=True, repeats=1, prompts=None, sha="s", gate=None, all_arms=None,
           probe_calls=None, target=None, say=lambda _: None, router=False, **options):
        settings = Settings(
            tmp_path / "batch", gate or (lambda lab, record: FakeGate(accept)),
            lambda run_id, cap, log: CountingClient(
                "local", base_url=model.url, log_path=log, ledger=ledger, run=run_id, cap=cap),
            ledger, target, MODEL, say=say, all_arms=all_arms or {},
            probe_calls=probe_calls, router=router)
        arm = Arm(name, run, prompts or {}, sha)
        done = run_batch({name: arm}, {CASE: all_worlds()[CASE]}, repeats, settings, **options)
        return done, attempts(settings.out).get(Slot(name, CASE, 1), [])

    go.ledger, go.clock, go.out = ledger, clock, tmp_path / "batch"
    return go


def one_call(case, tools, llm):
    llm.chat([{"role": "user", "content": "hello"}])
    tools.propose_verdict(PROPOSAL)


def test_a_model_run_is_fully_recorded(batch, model):
    done, (run,) = batch("k3", one_call, prompts={"system": "text"})
    assert done and run["status"] == "completed"
    end, start = run["end"], run["start"]
    assert end["verdict"] == "SOFTWARE_BUG" and end["leaks"] == []
    assert end["llm"] | {"waited_s": 0} == {
        "cap": 1, "model_calls": 1, "http_requests": 1, "calls": 1, "http_attempts": 1, "input": 10, "output": 5, "thinking": 3, "total": 18,
        "waited_s": 0, "cap_reached": False}
    assert start["frozen"]["model"] == MODEL and len(start["frozen"]["prompt_sha256"]) == 64
    assert start["frozen"]["policy"]["llm_calls"] == 1
    assert end["seed_sha256_after"] == start["seed_sha256"]
    assert end["trace"]["target"] == "none" and len(end["trace"]["trace_id"]) == 32
    folder = run["folder"]
    assert {p.name for p in folder.iterdir()} == {
        "events.jsonl", "raw.jsonl", "gate.jsonl", "llm.jsonl", "spans.jsonl", "result.json",
        "replay.json"}
    kinds = [e["type"] for e in read_record(folder / "events.jsonl")]
    assert kinds == ["start", "gate_used", "trace", "llm", "proposal", "gate", "gate_feedback",
                     "reply", "end"]
    assert batch.ledger.used_today() == 1 and batch.ledger.reserved() == 0


def test_the_second_arm_type_goes_out_without_a_gate(batch):
    _, (run,) = batch("k2", one_call, accept=False)
    assert run["end"]["verdict"] == "SOFTWARE_BUG" and run["end"]["gate_copies"] is None
    reply = next(e["data"] for e in read_record(run["folder"] / "events.jsonl")
                 if e["type"] == "reply")
    assert "nothing was tested" in reply["text"] and reply["explanation"]["id"] == "h1"


def test_finished_runs_are_skipped_and_only_missing_ones_run(batch, model):
    batch("k3", one_call, repeats=1)
    batch("k3", one_call, repeats=3)
    assert model.requests == 3
    assert len(attempts(batch.out)) == 3
    assert all(len(r) == 1 for r in attempts(batch.out).values())


def test_quota_stops_cleanly_and_the_run_is_repeated_once_later(batch, model):
    model.replies = [(200, "ok"), (429, "quota")]

    def two_calls(case, tools, llm):
        try:
            llm.chat([]), llm.chat([])
        except Exception:
            pass  # an arm cannot hide the stop
        tools.propose_verdict(PROPOSAL)

    done, (run,) = batch("k4", two_calls, repeats=2)
    assert not done and run["status"] == "quota" and run["end"]["verdict"] is None
    assert model.requests == 2 and len(attempts(batch.out)) == 1  # second slot not started
    done, runs = batch("k4", two_calls, repeats=2)
    assert done and [r["status"] for r in runs] == ["quota", "completed"]
    assert runs[1]["start"]["attempt"] == 2


def test_nothing_starts_when_the_day_could_run_out(batch, model):
    batch.ledger.set_console_count(460, "test")
    done, runs = batch("k4", one_call)
    assert not done and runs == [] and model.requests == 0
    done, runs = batch("k3", one_call)
    assert done and runs[0]["status"] == "completed"


def test_the_cap_ends_in_not_proven_and_is_reported(batch, model):
    def endless(case, tools, llm):
        while True:
            llm.chat([])

    _, (run,) = batch("k4", endless)
    end = run["end"]
    assert (end["status"], end["verdict"]) == ("completed", "NOT_PROVEN")
    assert end["llm"]["calls"] == end["llm"]["cap"] == 25 and end["llm"]["cap_reached"]
    assert model.requests == 25


def test_a_run_reserves_its_calls_and_a_margin(batch, model):
    held = []

    def looks(case, tools, llm):
        held.append(batch.ledger.reserved())
        one_call(case, tools, llm)

    batch("k3", looks), batch("k4", looks)
    assert held == [6, 30]  # the calls and a small margin
    batch.ledger.set_console_count(450, "test")
    done, runs = batch("k4", looks, repeats=2)
    assert not done and model.requests == 2  # 450 + 30 is not below 480


def test_retries_count_against_the_day_but_not_against_the_cap(batch, model):
    model.replies = [(503, "busy"), (500, "busy"), (529, "busy")]
    _, (run,) = batch("k3", one_call)  # an arm with one call
    end = run["end"]["llm"]
    assert run["status"] == "completed" and (end["calls"], end["http_attempts"]) == (1, 4)
    assert batch.ledger.used_today() == model.requests == 4 and batch.ledger.reserved() == 0


def test_after_ten_server_errors_the_run_can_be_repeated(batch, model):
    model.replies = [(503, "busy")] * 10
    _, (run,) = batch("k3", one_call)
    assert run["status"] == "llm_error" and "503" in run["end"]["reason"]
    assert run["end"]["verdict"] is None and batch.ledger.used_today() == 10
    assert len(batch("k3", one_call)[1]) == 1  # only on request
    _, runs = batch("k3", one_call, retry_failed=True)
    assert [r["status"] for r in runs] == ["llm_error", "completed"]


def test_retries_wait_longer_each_time_and_soon_hold_the_whole_batch(tmp_path, model, monkeypatch):
    monkeypatch.setattr("runner.llm.JITTER", (1.0, 1.0))
    ledger, clock = ledger_with(tmp_path)
    client = CountingClient("local", base_url=model.url, ledger=ledger, run="r", cap=1)
    model.replies = [(503, "busy")] * 9
    before = clock.now
    assert client.chat([]).text == "ok"
    assert [r["pause_s"] for r in client.retries] == list(BACKOFF_S) == sorted(BACKOFF_S)
    assert [r["whole_batch"] for r in client.retries] == [False, False] + [True] * 7
    assert clock.now - before == pytest.approx(sum(BACKOFF_S)) and client.turns == 1

    ledger.pause("other", 100)  # any run of any process waits for it
    before = clock.now
    ledger.acquire("r2", 1)
    assert clock.now - before == pytest.approx(100) and ledger.paused_for() == 0


def test_pauses_vary():
    assert JITTER[0] < 1 < JITTER[1]


def test_the_daily_limit_is_checked_before_every_attempt(tmp_path, model):
    ledger, _ = ledger_with(tmp_path)
    ledger.set_console_count(478, "test")
    model.replies = [(503, "busy")] * 4
    client = CountingClient("local", base_url=model.url, ledger=ledger, run="r", cap=1)
    with pytest.raises(DailyLimit):
        client.chat([])
    assert ledger.used_today() == 479 and client.calls == 1


def test_a_lost_connection_is_repeated_and_counted(tmp_path, model):
    ledger, _ = ledger_with(tmp_path)
    client = CountingClient("local", base_url=model.url, ledger=ledger, run="r", cap=1,
                            timeout_s=0.3)
    model.replies = [(200, "slow"), (408, "slow")]
    model.delays = [1.0]
    assert client.chat([]).text == "ok"
    assert (client.turns, client.calls, ledger.used_today()) == (1, 3, 3)
    assert "Timeout" in client.retries[0]["trouble"] and client.retries[1]["trouble"] == "HTTP 408"


def test_waiting_changes_neither_the_history_nor_the_calls_left(batch, model):
    model.replies = [(200, "one"), (503, "busy"), (503, "busy"), (503, "busy"), (503, "busy")]
    left = []

    def two_calls(case, tools, llm):
        for text in ("a", "b"):
            llm.chat([{"role": "user", "content": text}])
            left.append(llm.calls_left)
        tools.propose_verdict(PROPOSAL)

    _, (run,) = batch("k4", two_calls)
    assert left == [24, 23] and run["status"] == "completed"
    sent = [e["request"]["messages"] for e in read_events(run["folder"] / "llm.jsonl")]
    assert len(sent) == 6 and all(m == sent[1] for m in sent[2:])
    turns = [e["data"] for e in read_record(run["folder"] / "events.jsonl") if e["type"] == "llm"]
    assert [t["http_attempts"] for t in turns] == [1, 5]
    assert [r["pause_s"] for r in turns[1]["failed_attempts"]] == [5, 15, 30, 60]


def test_the_limit_in_the_middle_of_a_run_is_made_up_for_on_the_next_day(batch, model):
    def calls(case, tools, llm):
        if batch.ledger.used_today() == 2:
            batch.ledger.set_console_count(478, "test")
        llm.chat([]), llm.chat([])
        tools.propose_verdict(PROPOSAL)

    batch.ledger.acquire("x", 1), batch.ledger.acquire("x", 1)
    done, (run,) = batch("k4", calls)
    assert not done and run["status"] == "quota" and run["end"]["verdict"] is None
    assert "interrupted by the quota" in run["end"]["reason"] and model.requests == 1
    done, runs = batch("k4", calls)  # the same day: nothing starts
    assert not done and len(runs) == 1 and model.requests == 1
    batch.clock.now += 86_400
    done, runs = batch("k4", calls)
    assert done and [r["status"] for r in runs] == ["quota", "completed"]
    assert runs[1]["start"]["repeats"][0]["reason"] == run["end"]["reason"]


def test_stops_by_the_quota_use_up_no_repeat():
    states = lambda *names: [{"status": n} for n in names]  # noqa: E731
    assert why_skip(states("quota", "quota", "quota"), False) is None
    assert why_skip(states("quota", "llm_error"), True) is None
    assert "failed 2 times" in why_skip(states("llm_error", "quota", "llm_error"), True)


def test_a_dead_model_service_stops_the_batch(batch, model):
    model.replies = [(503, "busy")] * 100
    done, _ = batch("k3", one_call, repeats=5)
    assert not done and model.requests == 20 and len(attempts(batch.out)) == 2


def test_a_quota_answer_during_the_retries_stops_the_batch(batch, model):
    model.replies = [(503, "busy"), (429, "quota")]
    done, (run,) = batch("k4", one_call, repeats=2)
    assert not done and run["status"] == "quota" and model.requests == 2


def test_a_gate_that_cannot_measure_leaves_no_result(batch):
    _, (run,) = batch("k3", one_call, accept=None)
    assert run["status"] == "gate_measurement" and run["end"]["verdict"] is None
    assert "reply" not in [e["type"] for e in read_record(run["folder"] / "events.jsonl")]
    assert len(batch("k3", one_call)[1]) == 1  # never repeated silently
    _, runs = batch("k3", one_call, retry_failed=True)
    assert [r["status"] for r in runs] == ["gate_measurement", "completed"]
    assert runs[1]["start"]["repeats"] == [
        {"run": runs[0]["folder"].name, "status": "gate_measurement",
         "reason": runs[0]["end"]["reason"]}]


def test_an_action_of_the_arm_that_always_breaks_is_a_result(batch):
    """Otherwise --retry-failed would give the arm another chance."""
    upload = Hypothesis("h2", "two", Verdict.MISCONFIGURATION,
                        Remedy((Action.api("PUT", "/user/settings/avatar/upload", {}),)))
    proposal = replace(PROPOSAL, verdict=Verdict.MISCONFIGURATION, chosen_id="h2", rival_id="h1",
                       hypotheses=(PROPOSAL.hypotheses[0], upload))
    arm = lambda case, tools, llm: tools.propose_verdict(proposal)  # noqa: E731
    gate = lambda lab, rec: CodeGate(lab, rec, workers=3)  # noqa: E731
    _, (run,) = batch("k3", arm, gate=gate)
    assert (run["status"], run["end"]["verdict"]) == ("completed", "NOT_PROVEN")
    assert run["end"]["own_action_failed"] is True
    assert len(batch("k3", arm, gate=gate, retry_failed=True)[1]) == 1


API = {"kind": "API"}


@pytest.mark.parametrize("copies, own", [
    ([("remedy", [API], [500]), ("remedy", [API], [500])], True),
    ([("rival", [API, API], [200, 500]), ("rival", [API, API], [200, 500])], True),
    ([("remedy", [API], []), ("remedy", [API], [])], True),  # no answer to the action
    ([("remedy", [API, API], [500, 200]), ("remedy", [API, API], [200, 500])], False),
    ([("remedy", [API], [500]), ("remedy", [API], None)], False),  # one copy never got there
    ([("remedy", [API], [200]), ("remedy", [API], [200])], False),  # broke in the measurement
    ([("remedy", [{"kind": "VERSION"}], []), ("remedy", [{"kind": "VERSION"}], [])], False),
    ([("baseline", [], []), ("baseline", [], [])], False),
    ([("remedy", [API], [500]), ("remedy", [API], [500]),
      ("baseline", [], []), ("baseline", [], [])], False),
    ([("remedy", [API], [500])], False),  # only once
    ([("remedy", [API], [500]), ("remedy", [API], [500]),
      ("arm_check_after", [API], [200]), ("arm_check_after", [API], [200])], True),
])
def test_whose_failure_a_lost_measurement_is(copies, own):
    events = [{"type": "gate_copy", "data": {
        "trial": trial, "repeat": 0, "actions": actions, "measurement_failed": "x",
        **({} if statuses is None else
           {"responses": [{"status": s, "body": {}} for s in statuses]})}}
        for trial, actions, statuses in copies]
    assert own_action_failed(events) is own
    assert not own_action_failed([*events, {"type": "gate_start", "data": {}}])  # last one counts


@pytest.mark.parametrize("status", [200, 408, 429, 503, None])
def test_schema_probe_never_retries(status, monkeypatch, tmp_path):
    ledger = tmp_path / "quota.jsonl"
    monkeypatch.setattr("runner.__main__._environment", lambda: {"GEMINI_API_KEY": "made-up-probe-key"})
    monkeypatch.setattr("runner.__main__.LEDGER", ledger)
    calls = []

    def post(*args, **kwargs):
        calls.append(1)
        assert len(calls) == 1
        if status is None:
            raise requests.Timeout("no response")
        call = {"function": {"name": "read_state", "arguments": "{}"}}
        return SimpleNamespace(status_code=status, json=lambda: {"choices": [{"message": {"tool_calls": [call]}}]})

    monkeypatch.setattr(requests.Session, "post", post)
    monkeypatch.setattr(CountingClient, "_sleep", lambda *args: pytest.fail("probe attempted a retry"))
    assert main(["probe", "--out", str(tmp_path / "probe")]) == {200: 0, 429: 75}.get(status, 1)
    assert len(calls) == QuotaLedger(ledger).used_today() == 1


def test_the_schema_probe_makes_one_request(batch, model, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("runner.__main__._environment", lambda: {"GEMINI_API_KEY": "none"})
    monkeypatch.setattr("runner.__main__.LEDGER", tmp_path / "probe.jsonl")
    monkeypatch.setattr("runner.__main__.CountingClient", lambda _, api_key, **options:
                        CountingClient("local", base_url=model.url, **options))
    call = {"id": "c", "type": "function", "function": {"name": "try_actions", "arguments": json.dumps(
        {"actions": [{"kind": "API", "call": {"method": "POST", "path": "/labels", "body": {"title": "sample"}}}]})}}
    model.replies = [(200, {"role": "assistant", "content": "", "tool_calls": [call]}),
                     (400, "unknown keyword anyOf")]
    out = tmp_path / "probed"
    assert main(["probe", "--out", str(out)]) == 0 and model.requests == 1
    assert "arguments fit the schema" in capsys.readouterr().out
    assert main(["probe", "--out", str(out)]) == 1 and model.requests == 2
    assert "anyOf" in capsys.readouterr().err
    assert attempts(out) == {}  # not a run
    assert len((out / "schema_probe.jsonl").read_text().splitlines()) == 2


def test_the_k4_probe_reaches_the_forced_turns_and_hides_the_outcome(
        model, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("runner.__main__._environment", lambda: {"GEMINI_API_KEY": "none"})
    monkeypatch.setattr("runner.__main__.LEDGER", tmp_path / "probe.jsonl")
    monkeypatch.setattr("runner.__main__.awake", contextlib.nullcontext)
    monkeypatch.setattr("runner.quota.CALLS_PER_MINUTE", 100_000)
    monkeypatch.setattr("runner.__main__.CountingClient", lambda _, api_key, **options:
                        CountingClient("local", base_url=model.url, **options))
    call = lambda name, args: (200, {"role": "assistant", "content": "", "tool_calls": [  # noqa: E731
        {"id": "c", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]})
    model.replies = [call("read_state", {"path": "/user"})] * 3 + [
        call("propose_verdict", {"verdict": "NOT_PROVEN", "draft_reply": "x"})]
    out = tmp_path / "probed"
    assert main(["probe-k4", "--out", str(out), "--case", CASE]) == 0
    text = capsys.readouterr().out
    assert "PROBE" in text and "last turns answered: 1" in text and "NOT_PROVEN" not in text
    (run,) = attempts(out)[Slot("k4", CASE, 1)]
    assert run["start"]["probe"] and run["end"]["llm"]["cap"] == 5
    with pytest.raises(ValueError, match="probe"):
        Score(out, 1, ["k4"])


def test_the_live_counter_stays_on_this_computer():
    """Git ignores it, so a clone has none and starts at 0."""
    def git(*words):
        return subprocess.run(["git", "-C", str(ROOT), *words], capture_output=True, text=True)

    path = str(LEDGER.relative_to(ROOT))
    assert git("check-ignore", path).stdout.strip() == path
    assert git("ls-files", str(LEDGER.parent.relative_to(ROOT))).stdout == ""


def test_a_new_counter_starts_at_0_and_the_old_one_carries_over(tmp_path):
    evening = datetime(2026, 12, 26, 14, tzinfo=timezone.utc).timestamp()
    assert QuotaLedger(tmp_path / "new" / "q.jsonl", lambda: evening).used_today() == 0
    evidence = ROOT / "runs" / "stage3" / "quota" / LEDGER.name
    moved = tmp_path / "q.jsonl"
    moved.write_bytes(evidence.read_bytes())
    ledger = QuotaLedger(moved, lambda: evening)
    assert ledger.used_today() == 459
    with pytest.raises(DailyLimit):
        ledger.reserve("one more agent run", 30)
    next_day = datetime(2026, 12, 27, 8, 0, 1, tzinfo=timezone.utc).timestamp()
    assert QuotaLedger(moved, lambda: next_day).used_today() == 0


def test_status_shows_the_counts(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("runner.__main__.LEDGER", tmp_path / "q.jsonl")
    assert main(["quota", "--console-count", "100"]) == 0
    QuotaLedger(tmp_path / "q.jsonl").reserve("r", 30)
    capsys.readouterr()
    assert main(["quota", "--status"]) == 0
    text = capsys.readouterr().out.split()
    assert [text[text.index(k) + 1] for k in ("used:", "reserved:", "remaining:")] == \
        ["100", "30", "349"]


def test_the_mac_stays_awake_only_while_a_batch_runs(monkeypatch, tmp_path):
    script, seen = tmp_path / "caffeinate", tmp_path / "seen"
    script.write_text(f'#!/bin/sh\necho "$@" > {seen}\nexec sleep 60\n')
    script.chmod(0o755)
    monkeypatch.setattr("runner.__main__.CAFFEINATE", str(script))
    started = []
    real = subprocess.Popen
    monkeypatch.setattr("runner.__main__.subprocess.Popen",
                        lambda *a: started.append(real(*a)) or started[-1])
    with awake():
        assert started[0].poll() is None
        while not (seen.exists() and seen.read_text()):
            time.sleep(0.01)
    assert started[0].poll() is not None and f"-w {os.getpid()}" in seen.read_text()


def test_giving_up_after_an_unjudged_claim_is_not_a_result_either(batch):
    def gives_up(case, tools, llm):
        tools.propose_verdict(PROPOSAL)
        tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))

    _, (run,) = batch("k1", gives_up, accept=None)
    assert run["status"] == "gate_measurement" and run["end"]["verdict"] is None


@pytest.mark.parametrize("ending", [None, Proposal(Verdict.NOT_PROVEN)])
def test_a_model_error_hidden_by_the_arm_is_not_a_result(batch, model, ending):
    model.replies = [(503, "busy")] * 10

    def hides(case, tools, llm):
        try:
            llm.chat([])
        except Exception:
            pass
        if ending:
            tools.propose_verdict(ending)

    _, (run,) = batch("k4", hides)
    assert run["status"] == "llm_error" and run["end"]["verdict"] is None


def test_a_model_error_that_a_later_turn_made_good_is_forgotten(batch, model):
    model.replies = [(503, "busy")] * 10

    def tries_again(case, tools, llm):
        try:
            llm.chat([])
        except Exception:
            llm.chat([])

    _, (run,) = batch("k4", tries_again)
    assert (run["status"], run["end"]["verdict"]) == ("completed", "NOT_PROVEN")


def test_a_quota_stop_hidden_with_not_proven_still_stops_the_batch(batch, model):
    model.replies = [(429, "quota")]

    def hides(case, tools, llm):
        try:
            llm.chat([])
        except BaseException:
            tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))

    done, (run,) = batch("k4", hides, repeats=2)
    assert not done and run["status"] == "quota" and model.requests == 1


def test_the_customer_gets_text_by_code_and_never_the_draft(batch):
    def drafts(case, tools, llm):
        tools.propose_verdict(replace(PROPOSAL, draft_reply="DRAFT WORDS"))

    _, (run,) = batch("k1", drafts)
    reply = json.loads((run["folder"] / "result.json").read_text())["reply"]
    assert "Update to version 2.4.0." in reply and "DRAFT" not in reply
    assert "DRAFT" not in (run["folder"] / "replay.json").read_text()
    events = read_record(run["folder"] / "events.jsonl")
    (said,) = [e["data"] for e in events if e["type"] == "reply"]
    assert said["text"] == reply and said["explanation"]["id"] == "h1"
    (made,) = [e["data"] for e in events if e["type"] == "proposal"]
    assert made["unverified_draft_reply"] == "DRAFT WORDS"
    _, (run,) = batch("dummy", drafts, accept=False)
    reply = json.loads((run["folder"] / "result.json").read_text())["reply"]
    assert "the cause was not proven" in reply and "2.4.0" not in reply


def test_a_prompt_over_the_limit_is_the_failure_of_the_arm(batch, model):
    def too_long(case, tools, llm):
        try:
            llm.chat([{"role": "user", "content": "x" * 700_000}])
        except ValueError:
            tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))

    _, (run,) = batch("k4", too_long)
    assert run["status"] == "completed" and run["end"]["verdict"] == "NOT_PROVEN"
    assert "RequestTooLarge" in run["end"]["arm_failure"]
    assert model.requests == 0 and batch.ledger.used_today() == 0


def _bug(case, tools, llm):
    raise RuntimeError("bug in the arm")


def _bug_after_an_answer(case, tools, llm):
    llm.chat([{"role": "user", "content": "hello"}])
    _bug(case, tools, llm)


def _hides(case, tools, llm):
    try:
        llm.chat([{"role": "user", "content": "hello"}])
    except Exception:
        pass


FINAL = {  # arm, its code, the answers of the service, what the reason says
    "bug without a model": ("k1", _bug, [], "bug in the arm"),
    "bug after an answer": ("k3", _bug_after_an_answer, [], "bug in the arm"),
    "no message": ("k3", one_call, [("raw", {"choices": []})], "no message"),
    "no choices": ("k4", one_call, [("raw", {})], "no message"),
    "not JSON": ("k2", one_call, [("raw", "<html>")], "no message"),
    "malformed tool call": ("k4", one_call, [("raw", {"choices": [{"message": {
        "tool_calls": [{"id": "1"}]}}]})], "KeyError"),
    "hidden by the arm": ("k4", _hides, [("raw", {"choices": []})], "no message"),
    "refused request": ("k3", one_call, [(400, "bad request")], "HTTP 400"),
    "refused, control unclear": ("k3", one_call, [(400, "bad request"), (429, "quota")], "HTTP 400"),
}


@pytest.mark.parametrize("name", FINAL)
def test_a_failure_of_the_arm_or_its_model_is_final(batch, model, name):
    arm, code, model.replies, reason = FINAL[name]
    _, (run,) = batch(arm, code)
    assert (run["status"], run["end"]["verdict"]) == ("completed", "NOT_PROVEN")
    assert reason in run["end"]["arm_failure"] and reason in run["end"]["reason"]
    _, runs = batch(arm, one_call, retry_failed=True)
    assert len(runs) == 1


@pytest.mark.parametrize("status", [400, 401, 403])
def test_a_service_that_refuses_everything_stops_the_batch(batch, model, status):
    model.replies = [(status, "no")] * 2  # the request and the control
    done, (run,) = batch("k3", one_call, repeats=3)
    assert not done and model.requests == 2 and len(attempts(batch.out)) == 1
    assert run["status"] == "llm_refused" and run["end"]["verdict"] is None
    assert run["end"]["llm"]["calls"] == 1 and batch.ledger.used_today() == 2
    done, runs = batch("k3", one_call, repeats=3)  # after the key was mended
    assert done and [r["status"] for r in runs] == ["llm_refused", "completed"]


def test_only_infrastructure_failures_are_repeated_and_only_once():
    run = lambda *names: [{"status": n} for n in names]  # noqa: E731
    for status in ("arm_error", "gate_error", "something new"):
        assert "final" in why_skip(run(status), True)
        assert "final" in why_skip(run("crashed", status), True)
    for status in ("llm_error", "environment_fault", "gate_measurement", "crashed", "interrupted"):
        assert "--retry-failed" in why_skip(run(status), False)
        assert why_skip(run(status), True) is None
        assert "failed 2 times" in why_skip(run(status, status), True)


def test_a_process_number_used_again_does_not_keep_a_run_alive(batch, tmp_path):
    own = this_process()
    assert is_alive(own) and own["pid_started"]
    assert not is_alive({**own, "pid_started": "Thu Jan  1 00:00:00 1970"})
    assert not is_alive({"pid": 1}) and not is_alive({**own, "pid": 999_999})

    batch("k1", lambda *_: None)
    (run,) = attempts(batch.out)[Slot("k1", CASE, 1)]
    events = run["folder"] / "events.jsonl"
    start = json.loads(events.read_text().splitlines()[0])
    for changes, status in (({}, "running"), ({"pid": 1}, "crashed")):
        events.write_text(json.dumps({**start, "data": {**start["data"], **changes}}) + "\n")
        assert attempts(batch.out)[Slot("k1", CASE, 1)][0]["status"] == status

    ledger, _ = ledger_with(tmp_path)
    ledger.reserve("r", 25)
    assert ledger.reserved() == 25
    ledger.path.write_text(ledger.path.read_text().replace(own["pid_started"], "long ago"))
    assert ledger.reserved() == 0


@pytest.mark.parametrize("tail", ['{"ts": 1, "kind": "att', '{"ts": 1, "ki\n', "7\n"])
def test_half_a_line_in_the_ledger_is_set_aside(tmp_path, capsys, tail):
    ledger, _ = ledger_with(tmp_path)
    ledger.acquire("r", 1)
    with open(ledger.path, "a") as file:
        file.write(tail)
    assert ledger.used_today() == 1 and "warning: 1 unreadable" in capsys.readouterr().err
    assert ledger.path.with_suffix(".broken").read_text() == tail.strip() + "\n"
    ledger.acquire("r", 1)
    assert ledger.used_today() == 2 and capsys.readouterr().err == ""


def test_a_whole_last_line_without_its_end_is_kept(tmp_path, capsys):
    ledger, _ = ledger_with(tmp_path)
    ledger.acquire("r", 1)
    ledger.path.write_text(ledger.path.read_text().rstrip("\n"))
    ledger.acquire("r", 1)
    assert ledger.used_today() == 2 and capsys.readouterr().err == ""


def test_the_first_run_freezes_the_arms_that_come_later(batch):
    late = Arm("k4", one_call, {"system": "a"}, "s")
    batch("k3", one_call, all_arms={"k4": late})
    with pytest.raises(Refused, match="k4: prompt_sha256 changed"):
        batch("k4", one_call, prompts={"system": "b"})
    with pytest.raises(Refused, match="k4: arm_sha256 changed"):
        batch("k3", one_call, repeats=2, all_arms={"k4": replace(late, source_sha256="t")})
    assert batch("k4", one_call, prompts={"system": "a"})[1][0]["status"] == "completed"


@pytest.fixture
def trace_server():
    """Collector and read-back of a local Future AGI. `hidden`: how many spans of
    each trace it does not show; `down`: it answers nothing useful."""
    class Handler(BaseHTTPRequestHandler):
        def answer(self, status, body=b"{}"):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            if self.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            request = ExportTraceServiceRequest()
            request.ParseFromString(body)
            stub.spans += [s for r in request.resource_spans for c in r.scope_spans for s in c.spans]
            self.answer(200, b"")

        def do_GET(self):
            time.sleep(stub.delay)
            wanted = self.path.strip("/").split("/")[-1].replace("-", "")
            spans = [s for s in stub.spans if s.trace_id.hex() == wanted]
            if stub.down or not spans:
                return self.answer(404)
            shown = [{"observation_span": {"id": s.span_id.hex(), "name": s.name}}
                     for s in spans if s.name not in stub.hidden]
            shown = [*shown, *shown]  # the same span twice counts once
            if stub.short:  # all names, but one of the equal ones is not there
                first = next(s for s in shown if s["observation_span"]["name"] == stub.short)
                shown = [s for s in shown if s != first]
            self.answer(200, json.dumps({"result": {"observation_spans": shown}}).encode())

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    stub = SimpleNamespace(spans=[], hidden=(), short=None, down=False, delay=0.0,
                           target=TraceTarget("local", url, url, "key-for-test", "secret-for-test"))
    yield stub
    server.shutdown()


def two_reads(case, tools, llm):
    for _ in range(2):
        for call in llm.chat([{"role": "user", "content": "hello"}]).tool_calls:
            llm.run_tool(call)
    tools.propose_verdict(PROPOSAL)


READ = (200, {"role": "assistant", "content": None, "tool_calls": [
    {"id": "1", "type": "function", "function": {"name": "read_state",
                                                 "arguments": '{"path": "/user"}'}}]})


def test_a_trace_needs_every_span_by_count_and_can_be_found_later(
        batch, model, trace_server, monkeypatch, capsys):
    monkeypatch.setattr("runner.batch.check_trace", partial(check_trace, timeout_s=1, poll_s=0.2))
    monkeypatch.setattr("runner.__main__.check_trace",
                        lambda folder, target, timeout_s: check_trace(folder, target, 1, 0.2))
    monkeypatch.setattr("runner.__main__._environment", dict)
    monkeypatch.setattr("runner.__main__.trace_target", lambda env: trace_server.target)
    model.replies = [READ, READ]
    trace_server.short, trace_server.delay = "tool-read_state", 0.3
    said = []
    _, (run,) = batch("k4", two_reads, target=trace_server.target, say=said.append)
    assert (run["status"], run["end"]["verdict"]) == ("completed", "SOFTWARE_BUG")
    assert run["end"]["trace"]["spans"] == [
        run["folder"].name, "llm-01", "tool-read_state", "llm-02", "tool-read_state"]
    (first,) = read_events(run["folder"] / "trace_checks.jsonl")
    assert not first["confirmed"] and first["missing_spans"] == {"tool-read_state": 1}
    assert first["waited_s"] >= 0.3 and "NOT CONFIRMED" in said[-1]
    # Everything the arm and the customer get was on disk before the first look.
    assert (run["folder"] / "result.json").stat().st_mtime <= \
        (run["folder"] / "trace_checks.jsonl").stat().st_mtime

    for name in (run["folder"].name, "llm-02"):
        trace_server.short, trace_server.hidden = None, (name,)
        assert main(["traces", "--out", str(batch.out)]) == 1
        assert "NOT CONFIRMED" in capsys.readouterr().out
    trace_server.hidden, before = (), model.requests
    assert main(["traces", "--out", str(batch.out)]) == 0
    assert "trace confirmed on local" in capsys.readouterr().out
    assert len(attempts(batch.out)) == 1 and model.requests == before
    checks = len(read_events(run["folder"] / "trace_checks.jsonl"))
    assert main(["traces", "--out", str(batch.out)]) == 0  # nothing left to look for
    assert len(read_events(run["folder"] / "trace_checks.jsonl")) == checks


def test_waiting_for_the_trace_is_not_part_of_the_time_of_the_run(
        batch, trace_server, monkeypatch):
    monkeypatch.setattr("runner.batch.check_trace", partial(check_trace, timeout_s=2, poll_s=0.5))
    held = []
    trace_server.down = True
    began = time.monotonic()
    _, (run,) = batch("k3", one_call, target=trace_server.target,
                      say=lambda _: held.append(batch.ledger.reserved()))
    total = time.monotonic() - began
    (check,) = read_events(run["folder"] / "trace_checks.jsonl")
    assert run["status"] == "completed" and check["waited_s"] >= 2
    assert run["end"]["seconds"] <= total - check["waited_s"]
    assert "sending_s" in run["end"]["trace"] and held[-1] == 0  # nothing is held meanwhile


def test_probes_and_real_runs_never_share_a_folder(batch, model, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("runner.__main__._environment", lambda: {"GEMINI_API_KEY": "none"})
    monkeypatch.setattr("runner.__main__.LEDGER", tmp_path / "probe.jsonl")
    batch("k3", one_call)
    before = model.requests
    for command in ("probe", "probe-k4"):
        assert main([command, "--out", str(batch.out)]) == 1
        assert "must not share" in capsys.readouterr().err
    with pytest.raises(Refused, match="must not share"):
        batch("k4", one_call, probe_calls=5)
    assert model.requests == before
    out = batch.out
    out.rename(out.with_name("real"))
    batch("k4", one_call, probe_calls=5)
    with pytest.raises(Refused, match="must not share"):
        batch("k3", one_call)


def test_a_run_without_an_end_is_a_crash_not_a_result(batch):
    _, (run,) = batch("k1", lambda *_: None)
    assert run["end"]["verdict"] == "NOT_PROVEN"
    events = run["folder"] / "events.jsonl"
    lines = events.read_text().splitlines()
    start = json.loads(lines[0])
    start["data"]["pid"] = 999_999
    events.write_text("\n".join([json.dumps(start), *lines[1:-1], lines[-1][:20]]))
    (run,) = attempts(batch.out)[Slot("k1", CASE, 1)]
    assert run["status"] == "crashed"


def test_a_batch_stays_frozen(batch):
    batch("k3", one_call, prompts={"system": "a"})
    with pytest.raises(Refused, match="prompt_sha256"):
        batch("k3", one_call, prompts={"system": "b"}, repeats=2)
    with pytest.raises(Refused, match="arm_sha256"):
        batch("k3", one_call, prompts={"system": "a"}, sha="other", repeats=2)


def test_a_prompt_with_a_leak_is_refused_before_anything_starts(batch, model):
    with pytest.raises(Refused, match="leak"):
        batch("k3", one_call, prompts={"system": "This is issue #2672."})
    assert model.requests == 0 and not batch.out.exists()


def test_model_tool_calls_run_through_the_toolbox(batch, model):
    def call(name, arguments):
        return (200, {"role": "assistant", "content": None, "tool_calls": [
            {"id": "1", "type": "function", "function": {"name": name, "arguments": arguments}}]})

    model.replies = [call("read_state", '{"path": "/info"}'), call("try_actions", "{broken"),
                     call("propose_verdict", '{"verdict": "NOT_PROVEN"}')]
    outputs = []

    def agent(case, tools, llm):
        while not tools.finished:
            for tool_call in llm.chat([], llm.tool_definitions).tool_calls:
                outputs.append(json.loads(llm.run_tool(tool_call)))

    _, (run,) = batch("k4", agent)
    assert outputs[0]["body"]["version"] == "v2.3.0"
    assert "malformed" in outputs[1]["error"] and outputs[1]["budget_left"]["experiments"] == 10
    assert outputs[2]["accepted"] and run["end"]["verdict"] == "NOT_PROVEN"
    spans = [json.loads(line)["span"] for line in (run["folder"] / "spans.jsonl").open()]
    assert {s["context"]["trace_id"].removeprefix("0x") for s in spans} == {
        run["end"]["trace"]["trace_id"]}
    assert sorted(s["name"] for s in spans) == sorted(run["end"]["trace"]["spans"])
    (root,) = [s for s in spans if s["parent_id"] is None]
    assert root["name"] == run["folder"].name == run["end"]["trace"]["spans"][0]
    assert {k: v for k, v in root["attributes"].items() if k.startswith("run.")} == {
        "run.arm": "k4", "run.case_id": CASE, "run.repeat": 1, "run.batch": "batch",
        "run.target": "none"}
    assert {"llm-01", "llm-03", "tool-read_state"} <= {s["name"] for s in spans}


def test_the_dummy_arm_runs_and_its_verdict_needs_the_gate(batch):
    _, (run,) = batch("dummy", dummy_arm.run, accept=False)
    assert run["end"]["verdict"] == "NOT_PROVEN" and run["end"]["counts"]["experiments"] == 4


# --- the router ---------------------------------------------------------------------

def _routed(name, all_arms):
    return lambda batch, **kw: batch(name, all_arms[name].run, all_arms=all_arms, router=True, **kw)


def _arms(playbook, seen):
    def model_arm(case, tools, llm):
        seen.append((case, dict(tools.counts), llm.calls_left))
        one_call(case, tools, llm)

    return {"k1": Arm("k1", playbook, {}, "s"), "k4": Arm("k4", model_arm, {}, "s"),
            "k3b": Arm("k3b", model_arm, {}, "s")}


def firm(case, tools, llm):
    tools.propose_verdict(PROPOSAL)


def unproven(case, tools, llm):
    tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))


def crash(case, tools, llm):
    raise KeyError("x")


def test_an_accepted_firm_verdict_of_the_playbook_ends_the_slot(batch, model):
    seen = []
    arms = _arms(firm, seen)
    batch.ledger.set_console_count(479, "test")  # no quota is needed for this
    for name in ("k4", "k3b"):
        done, (run,) = _routed(name, arms)(batch)
        assert done and run["status"] == "completed" and run["end"]["decided_by"] == "playbook"
        assert run["end"]["verdict"] == "SOFTWARE_BUG" and run["end"]["llm"]["model_calls"] == 0
        assert run["start"]["route"]["playbook_decided"]
    assert seen == [] and model.requests == 0
    (shared,) = attempts(batch.out)[Slot("k1", CASE, 1)]  # one playbook run for both
    assert run["end"]["playbook_run"] == shared["folder"].name
    replies = [json.loads((r["folder"] / "result.json").read_text())["reply"] for r in (run, shared)]
    assert replies[0] == replies[1]


@pytest.mark.parametrize("playbook, accept", [(unproven, True), (firm, False), (crash, True)])
def test_every_other_end_of_the_playbook_starts_the_model_stage(batch, model, playbook, accept):
    """An accepted NOT_PROVEN, a rejected proposal and a failure of its own code."""
    seen = []
    _, (run,) = _routed("k4", _arms(playbook, seen))(batch, accept=accept)
    (case, counts, calls_left), = seen
    assert set(counts.values()) == {0} and calls_left == 25  # its own budget
    assert "playbook" not in repr(case) and model.requests == 1
    assert run["end"]["decided_by"] == "arm" and not run["start"]["route"]["playbook_decided"]


def test_an_infrastructure_failure_of_the_playbook_is_no_hand_over(batch, model):
    seen, broken = [], [True]

    def playbook(case, tools, llm):
        if broken:
            raise tools._abort("environment_fault", "test")
        tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))

    go = _routed("k4", _arms(playbook, seen))
    assert go(batch)[1] == [] and seen == [] and model.requests == 0
    broken.clear()
    assert go(batch)[1] == [] and seen == []  # repeated only on request
    _, (run,) = go(batch, retry_failed=True)
    assert run["status"] == "completed" and len(seen) == 1
    assert [r["status"] for r in attempts(batch.out)[Slot("k1", CASE, 1)]] == [
        "environment_fault", "completed"]


def test_without_the_router_the_model_stage_starts_directly(batch):
    seen = []
    arms = _arms(firm, seen)
    _, (run,) = batch("k4", arms["k4"].run, all_arms=arms)
    assert len(seen) == 1 and run["start"]["route"] is None
    assert Slot("k1", CASE, 1) not in attempts(batch.out)
    with pytest.raises(Refused, match="router off"):
        _routed("k4", arms)(batch, repeats=2)


# --- what the console shows of a batch with the router -----------------------------------

TELLING = ("SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES", "NOT_PROVEN", "accept", "reject",
           "decided", "proposal", "experiment", "k1_", "k4_", "k3b_", "batch/", "seconds", " in ")


@pytest.fixture
def console(tmp_path, model, monkeypatch, capsys):
    """Runs the real commands on stand-in arms; returns what they print and the records."""
    def go(name, playbook, accept, model_arm=one_call, commands=("run", "plan", "traces"),
           repeats=2, console_count=0, names=("k1", "k4", "k3b"), scope=("--cases", CASE)):
        out, clock = tmp_path / name / "batch", FakeClock()
        ledger = QuotaLedger(tmp_path / name / "q.jsonl", clock, clock.sleep)
        ledger.set_console_count(console_count, "test")
        arms = {"k1": playbook, "k4": model_arm, "k3b": model_arm}
        settings = Settings(
            out, lambda lab, record: FakeGate(accept), lambda run, cap, log: CountingClient(
                "local", base_url=model.url, log_path=log, ledger=ledger, run=run, cap=cap),
            ledger, None, MODEL, all_arms={n: Arm(n, r, {}, "s") for n, r in arms.items()})
        monkeypatch.setattr("runner.llm.JITTER", (1.0, 1.0))
        monkeypatch.setattr("runner.__main__._environment", dict)
        monkeypatch.setattr("runner.__main__._settings", lambda *_: settings)
        monkeypatch.setattr("runner.__main__.load_arm", settings.all_arms.get)
        monkeypatch.setattr("runner.__main__.QuotaLedger", lambda path: ledger)
        monkeypatch.setattr("runner.__main__.trace_target", lambda env: SimpleNamespace(name="none"))
        monkeypatch.setattr("runner.__main__.check_trace", lambda *_, **__: {
            "confirmed": False, "target": "none", "last_status": 404})
        shown = {}
        for command in commands:
            words = [command, "--out", str(out)]
            if command != "traces":
                words += ["--arms", *names, *scope, "--repeats", str(repeats)]
            if command == "run":
                words.append("--no-trace-server")
            capsys.readouterr()
            shown[command] = (main(words), *capsys.readouterr())
        return shown, attempts(out)

    return go


def verdicts(known):
    return [r["end"]["verdict"] for runs in known.values() for r in runs]


def test_batches_that_differ_only_in_verdicts_look_the_same(console):
    accepted, one = console("one", unproven, True)
    rejected, two = console("two", unproven, False)
    assert set(verdicts(one)) != set(verdicts(two)) and len(verdicts(one)) == len(verdicts(two)) == 6
    assert accepted == rejected
    code, text, errors = accepted["run"]
    assert (code, errors) == (0, "") and text.splitlines() == [
        *(f"slot {n} of 6: finished" for n in range(1, 7)), "0 runs without a result",
        "4 traces not confirmed; look again with `runner traces`",
        "HTTP requests to the model today: 4"]
    assert accepted["traces"][1] == "4 runs without a confirmed trace (HTTP 404)\n"
    assert not [w for shown in accepted.values() for w in TELLING
                if any(w in line for line in shown[1].splitlines() if "router on" not in line)]


def test_no_slot_shows_whether_the_playbook_decided_it(console):
    """Only the sums for the whole batch differ: requests and traces."""
    decided, _ = console("one", firm, True)
    handed_over, _ = console("two", firm, False)
    lines = [[x for x in shown["run"][1].splitlines() if x.startswith("slot")]
             for shown in (decided, handed_over)]
    assert lines[0] == lines[1] and len(lines[0]) == 6
    assert decided["plan"][1].splitlines()[:4] == handed_over["plan"][1].splitlines()[:4]


def test_breakdowns_are_still_noticed(console, model):
    def broken(case, tools, llm):
        raise tools._abort("gate_measurement", "secret detail")

    shown, _ = console("one", broken, True, commands=("run", "run"))
    code, text, _ = shown["run"]
    assert code == 1 and "secret" not in text and "gate" not in text and "6 runs without" in text
    assert "slot 1 of 6: skipped, infrastructure error; repeat it with --retry-failed" in text
    assert "slot 2 of 6: not started, slot 1 of 6 has no result yet" in text
    model.replies = [(200, "ok"), (429, "quota")]
    shown, known = console("two", unproven, True, commands=("run",))
    code, text, _ = shown["run"]
    assert code == 75 and "slot 3 of 6: quota stop" in text
    assert "slot 5 of 6: not started, quota or model service" in text
    assert "slot 4 of 6: finished" in text  # the playbook needs no quota


def test_after_a_quota_stop_no_decided_slot_goes_on(console):
    """Else the slots that still finish would be the ones the playbook decided."""
    turns = iter([False, True])

    def playbook(case, tools, llm):
        tools.propose_verdict(PROPOSAL if next(turns) else Proposal(Verdict.NOT_PROVEN))

    shown, known = console("one", playbook, True, commands=("run",), console_count=479)
    assert "slot 2 of 6: not started, quota stop" in shown["run"][1]
    assert all(f"slot {n} of 6: not started, quota or model service" in shown["run"][1]
               for n in (3, 5, 6))
    assert {str(s) for s in known} == {f"k1_{CASE}_r1", f"k1_{CASE}_r2"}


def test_the_playbook_alone_shows_its_verdicts(console):
    shown, known = console("one", firm, True, commands=("run",), repeats=1, names=("k1",))
    line = shown["run"][1].splitlines()[-1]
    (run,) = known[Slot("k1", CASE, 1)]
    assert line == (f"  k1_{CASE}_r1: {run['end']['verdict']}, reply and details in "
                    f"{run['folder']}/result.json")
    # The same folder is blind again once an arm with a model takes part.
    shown, _ = console("one", firm, True, commands=("run",), repeats=1, names=("k1", "k4"))
    assert not [w for w in TELLING if w in shown["run"][1]]
    shown, _ = console("one", firm, True, commands=("run",), repeats=1, names=("k1",))
    assert not [w for w in TELLING if w in shown["run"][1]]


def test_held_out_worlds_stay_blind_without_a_model_too(console):
    shown, known = console("one", firm, True, commands=("run",), repeats=1, names=("k1",),
                           scope=("--worlds", "heldout", "--cases", "case-dmfo"))
    assert verdicts(known) and not [w for w in TELLING if w in shown["run"][1]]
    # nor does the default set of worlds open a folder that holds them
    shown, _ = console("one", firm, True, commands=("run",), repeats=1, names=("k1",))
    assert not [w for w in TELLING if w in shown["run"][1]]


@pytest.mark.parametrize("system, machine, said", [
    ("Darwin", "arm64", "sh scripts/get_vikunja.sh"), ("Linux", "x86_64", "Apple silicon Mac")])
def test_without_vikunja_one_sentence_is_said(monkeypatch, tmp_path, capsys, system, machine, said):
    monkeypatch.setattr("vikunja_env.env.VENDOR", tmp_path)
    monkeypatch.setattr("platform.system", lambda: system)
    monkeypatch.setattr("platform.machine", lambda: machine)
    assert main(["run", "--arms", "k1", "--repeats", "1", "--out", str(tmp_path / "b")]) == 1
    shown = capsys.readouterr().err
    assert said in shown and shown.startswith("refused: ") and len(shown.splitlines()) == 1


def test_without_the_router_the_console_is_as_before(batch):
    said = []
    batch("k3", one_call, say=said.append)
    assert any("completed SOFTWARE_BUG" in line for line in said)


def test_a_whole_run_with_the_real_gate(batch):
    _, (run,) = batch("dummy", dummy_arm.run, gate=lambda lab, rec: CodeGate(lab, rec, workers=3))
    events = read_record(run["folder"] / "events.jsonl")
    assert next(e["data"]["gate"] for e in events if e["type"] == "gate_used") == "CodeGate"
    assert run["end"]["gate_copies"] >= 12 and run["status"] == "completed"
    assert (run["folder"] / "gate.jsonl").stat().st_size > 10_000


def test_plan_counts_the_worst_case(tmp_path, capsys):
    plan = worst_case(["k1", "k2", "k3", "k4"], all_worlds(), 3, tmp_path / "none")
    assert {a: r["model_calls"] for a, r in plan.items()} == {"k1": 0, "k2": 15, "k3": 15, "k4": 375}
    assert main(["plan", "--out", str(tmp_path / "none")]) == 0
    assert "at most 405 model calls, each one HTTP request and one more for every failed" in capsys.readouterr().out
    assert POLICIES["k1"].experiments == POLICIES["k4"].experiments
    assert POLICIES["k1"].proposals == POLICIES["k4"].proposals
