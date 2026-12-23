"""Runner and quota ledger. The model is a local stub server and the gate a
fake one; the Vikunja copies are real."""

import json
import multiprocessing
import os
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from core import (
    Action, CheckCode, GateCheck, GateResult, Hypothesis, Proposal, Remedy, Verdict, read_record,
)
from gate import CodeGate
from runner import POLICIES, Arm, DailyLimit, QuotaLedger, dummy_arm, run_batch
from runner.__main__ import all_worlds, main
from runner.batch import Refused, Settings, Slot, attempts, own_action_failed, worst_case
from runner.llm import BACKOFF_S, CountingClient
from runner.quota import quota_day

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
            body = {"error": {"message": content}} if status != 200 else {
                "choices": [{"message": content if isinstance(content, dict) else
                             {"role": "assistant", "content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 18}}
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stub = SimpleNamespace(replies=[], requests=0,
                           url=f"http://127.0.0.1:{server.server_port}/v1")
    yield stub
    server.shutdown()


@pytest.fixture
def batch(tmp_path, model, monkeypatch):
    monkeypatch.setattr("runner.llm.BACKOFF_S", (0.0, 0.0, 0.0))
    clock = FakeClock()
    ledger = QuotaLedger(tmp_path / "quota" / "q.jsonl", clock, clock.sleep)

    def go(name, run, accept=True, repeats=1, prompts=None, sha="s", gate=None, **options):
        settings = Settings(
            tmp_path / "batch", gate or (lambda lab, record: FakeGate(accept)),
            lambda run_id, cap, log: CountingClient(
                "local", base_url=model.url, log_path=log, ledger=ledger, run=run_id, cap=cap),
            ledger, None, MODEL, say=lambda _: None)
        arm = Arm(name, run, prompts or {}, sha)
        done = run_batch({name: arm}, {CASE: all_worlds()[CASE]}, repeats, settings, **options)
        return done, attempts(settings.out).get(Slot(name, CASE, 1), [])

    go.ledger, go.out = ledger, tmp_path / "batch"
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
        "cap": 1, "calls": 1, "http_attempts": 1, "input": 10, "output": 5, "thinking": 3, "total": 18,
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


def test_retries_are_part_of_the_reservation(batch, model):
    held = []

    def looks(case, tools, llm):
        held.append(batch.ledger.reserved())
        one_call(case, tools, llm)

    batch("k3", looks), batch("k4", looks)
    assert held == [4, 100]  # every call may need four attempts
    batch.ledger.set_console_count(380, "test")
    done, runs = batch("k4", looks, repeats=2)
    assert not done and model.requests == 2  # 380 + 100 is not below 480


def test_retries_count_against_the_day_but_not_against_the_cap(batch, model):
    model.replies = [(503, "busy"), (500, "busy"), (529, "busy")]
    _, (run,) = batch("k3", one_call)  # an arm with one call
    end = run["end"]["llm"]
    assert run["status"] == "completed" and (end["calls"], end["http_attempts"]) == (1, 4)
    assert batch.ledger.used_today() == model.requests == 4 and batch.ledger.reserved() == 0


def test_after_four_server_errors_the_run_can_be_repeated(batch, model):
    model.replies = [(503, "busy")] * 4
    _, (run,) = batch("k3", one_call)
    assert run["status"] == "llm_error" and "503" in run["end"]["reason"]
    assert run["end"]["verdict"] is None and batch.ledger.used_today() == 4
    assert len(batch("k3", one_call)[1]) == 1  # only on request
    _, runs = batch("k3", one_call, retry_failed=True)
    assert [r["status"] for r in runs] == ["llm_error", "completed"]


def test_retries_wait_longer_each_time_and_stop_at_the_daily_limit(tmp_path, model, monkeypatch):
    pauses = []
    monkeypatch.setattr("runner.llm.time.sleep", pauses.append)
    ledger, _ = ledger_with(tmp_path)
    client = CountingClient("local", base_url=model.url, ledger=ledger, run="r", cap=1)
    model.replies = [(503, "busy")] * 3
    assert client.chat([]).text == "ok"
    assert pauses == list(BACKOFF_S) and pauses == sorted(set(pauses)) and len(pauses) == 3
    ledger.set_console_count(478, "test")
    model.replies = [(503, "busy")] * 4
    client = CountingClient("local", base_url=model.url, ledger=ledger, run="r", cap=1)
    with pytest.raises(DailyLimit):
        client.chat([])
    assert ledger.used_today() == 479 and client.calls == 1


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


def test_the_schema_probe_makes_one_request(batch, model, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("runner.__main__._environment", lambda: {"GEMINI_API_KEY": "none"})
    monkeypatch.setattr("runner.__main__.LEDGER", tmp_path / "probe.jsonl")
    monkeypatch.setattr("runner.__main__.CountingClient", lambda _, api_key, **options:
                        CountingClient("local", base_url=model.url, **options))
    call = {"id": "c", "type": "function", "function": {"name": "try_actions", "arguments": json.dumps(
        {"actions": [{"kind": "API", "call": {"method": "POST", "path": "/labels", "body": {}}}]})}}
    model.replies = [(200, {"role": "assistant", "content": "", "tool_calls": [call]}),
                     (400, "unknown keyword anyOf")]
    out = tmp_path / "probed"
    assert main(["probe", "--out", str(out)]) == 0 and model.requests == 1
    assert "arguments fit the schema" in capsys.readouterr().out
    assert main(["probe", "--out", str(out)]) == 1 and model.requests == 2
    assert "anyOf" in capsys.readouterr().err
    assert attempts(out) == {}  # not a run
    assert len((out / "schema_probe.jsonl").read_text().splitlines()) == 2


def test_giving_up_after_an_unjudged_claim_is_not_a_result_either(batch):
    def gives_up(case, tools, llm):
        tools.propose_verdict(PROPOSAL)
        tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))

    _, (run,) = batch("k1", gives_up, accept=None)
    assert run["status"] == "gate_measurement" and run["end"]["verdict"] is None


@pytest.mark.parametrize("ending", [None, Proposal(Verdict.NOT_PROVEN)])
def test_a_model_error_hidden_by_the_arm_is_not_a_result(batch, model, ending):
    model.replies = [(503, "busy")] * 4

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
    model.replies = [(503, "busy")] * 4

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


def test_a_prompt_over_the_limit_hidden_by_the_arm_is_not_a_result(batch, model):
    def too_long(case, tools, llm):
        try:
            llm.chat([{"role": "user", "content": "x" * 700_000}])
        except ValueError:
            tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))

    _, (run,) = batch("k4", too_long)
    assert run["status"] == "arm_error" and run["end"]["verdict"] is None
    assert model.requests == 0 and batch.ledger.used_today() == 0


def test_failed_runs_are_kept_and_repeated_only_on_request_and_once(batch):
    def crash(case, tools, llm):
        raise RuntimeError("bug in the arm")

    _, (run,) = batch("k1", crash)
    assert run["status"] == "arm_error" and "bug in the arm" in run["end"]["reason"]
    assert len(batch("k1", crash)[1]) == 1
    assert len(batch("k1", crash, retry_failed=True)[1]) == 2
    assert len(batch("k1", crash, retry_failed=True)[1]) == 2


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
    assert {"llm-01", "llm-03", "tool-read_state", "run-k4"} <= {s["name"] for s in spans}


def test_the_dummy_arm_runs_and_its_verdict_needs_the_gate(batch):
    _, (run,) = batch("dummy", dummy_arm.run, accept=False)
    assert run["end"]["verdict"] == "NOT_PROVEN" and run["end"]["counts"]["experiments"] == 4


def test_a_whole_run_with_the_real_gate(batch):
    _, (run,) = batch("dummy", dummy_arm.run, gate=lambda lab, rec: CodeGate(lab, rec, workers=3))
    events = read_record(run["folder"] / "events.jsonl")
    assert next(e["data"]["gate"] for e in events if e["type"] == "gate_used") == "CodeGate"
    assert run["end"]["gate_copies"] >= 12 and run["status"] == "completed"
    assert (run["folder"] / "gate.jsonl").stat().st_size > 10_000


def test_plan_counts_the_worst_case(tmp_path, capsys):
    plan = worst_case(["k1", "k2", "k3", "k4"], all_worlds(), 3, tmp_path / "none")
    assert {a: r["requests"] for a, r in plan.items()} == {"k1": 0, "k2": 15, "k3": 15, "k4": 375}
    assert main(["plan", "--out", str(tmp_path / "none")]) == 0
    assert "at most 405 model requests without retries, 1620 if" in capsys.readouterr().out
    assert POLICIES["k1"].experiments == POLICIES["k4"].experiments
    assert POLICIES["k1"].proposals == POLICIES["k4"].proposals
