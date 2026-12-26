"""LLM client and tracing tests against a fake server on 127.0.0.1. No keys needed."""

import gzip
import importlib.util
import json
import socket
import sys
import threading
import time
import urllib.parse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import requests
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

from llm import LLMClient, LLMError, QuotaExceeded, ToolCall
from llm import client as client_module
from llm import tracing
from llm.secrets import redact

ROOT = Path(__file__).resolve().parent.parent
# Characters that URL and JSON encoding change, so the encoded forms differ.
GEMINI_KEY, FI_KEY, FI_SECRET = 'fake+gemini/key="1"', "fake fi/key+2", "fake~fi%secret&3"
KEYS = (GEMINI_KEY, FI_KEY, FI_SECRET)


class FakeServer:
    """Plays the LLM (/chat/completions), the trace collector and the trace API."""

    def __init__(self):
        self.replies = []
        self.chats = []
        self.exports = []
        self.bodies = []
        self.export_status, self.export_reply = 200, b""
        self.lose_traces = False
        self.url = None

    def spans(self):
        return [
            span
            for _, request in self.exports
            for resource in request.resource_spans
            for scope in resource.scope_spans
            for span in scope.spans
        ]


@pytest.fixture
def server():
    state = FakeServer()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body, content_type="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            if self.path.endswith("/chat/completions"):
                state.chats.append((self.headers, json.loads(body)))
                status, data = state.replies.pop(0)
                self.send(status, data if isinstance(data, bytes) else json.dumps(data).encode())
                return
            if self.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            request = ExportTraceServiceRequest()
            request.ParseFromString(body)
            state.exports.append((self.headers, request))
            state.bodies.append(body)
            self.send(state.export_status, state.export_reply, "application/x-protobuf")

        def do_GET(self):
            trace_id = self.path.strip("/").split("/")[-1].replace("-", "")
            spans = [s for s in state.spans() if s.trace_id.hex() == trace_id]
            if state.lose_traces or not spans:
                self.send(404, b"{}")
                return
            nested = []
            for span in spans:
                nested = [{"observation_span": {"name": span.name}, "children": nested}]
            self.send(200, json.dumps({"result": {"observation_spans": nested}}).encode())

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{httpd.server_port}"
    yield state
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def sleeps(monkeypatch):
    recorded = []
    monkeypatch.setattr(client_module.time, "sleep", recorded.append)
    return recorded


@pytest.fixture
def gemini(server, sleeps, monkeypatch, tmp_path):
    monkeypatch.setattr(client_module, "GEMINI_BASE_URL", server.url)
    return partial(LLMClient, "gemini", api_key=GEMINI_KEY, log_path=tmp_path / "raw.jsonl")


def text_reply():
    message = {"role": "assistant", "content": "42"}
    return 200, {"choices": [{"message": message, "finish_reason": "stop"}]}


def tool_reply():
    call = {
        "id": "c1",
        "type": "function",
        "extra_content": {"google": {"thought_signature": "SIG"}},
        "function": {"name": "add_numbers", "arguments": '{"a": 19, "b": 23}'},
    }
    message = {"role": "assistant", "content": None, "tool_calls": [call]}
    return 200, {
        "choices": [{"message": message, "finish_reason": "tool_calls"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 10},
    }


def encoded_forms(key):
    quoted = urllib.parse.quote(key, safe="")
    return {
        key,
        quoted,
        quoted.lower(),
        urllib.parse.quote(quoted, safe=""),
        json.dumps(key)[1:-1],
        json.dumps(json.dumps(key)[1:-1])[1:-1],
        "".join(f"%{ord(c):02X}" for c in key),
        "".join(f"\\u{ord(c):04x}" for c in key),
    }


ECHO = " ".join(sorted(form for key in KEYS for form in encoded_forms(key)))


def assert_no_keys(text):
    for key in KEYS:
        for form in encoded_forms(key):
            assert form not in text


def records(tmp_path):
    return [json.loads(line) for line in (tmp_path / "raw.jsonl").read_text().splitlines()]


def test_tool_call_is_parsed_counted_and_logged_without_the_key(server, gemini, tmp_path):
    server.replies = [tool_reply()]
    client = gemini()
    reply = client.chat([{"role": "user", "content": f"echo {GEMINI_KEY}"}], [{}])
    assert reply.tool_calls[0].arguments == {"a": 19, "b": 23}
    assert (client.calls, client.input_tokens, client.output_tokens, client.total_tokens) == (1, 5, 3, 10)
    assert client.thinking_tokens == 2
    assert server.chats[0][0]["Authorization"] == f"Bearer {GEMINI_KEY}"
    assert "echo [REDACTED]" in (tmp_path / "raw.jsonl").read_text()
    assert_no_keys((tmp_path / "raw.jsonl").read_text())


def recorded_gemini_calls():
    """Real calls made by scripts/probe_gemini.py, in order. Line 3 is a tool call."""
    path = ROOT / "runs" / "stage0" / "gemini_probe" / "llm_raw.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()]


@pytest.mark.parametrize(
    "line, expected",
    [(1, (31, 11, 249, 291)), (2, (31, 12, 0, 43)), (3, (61, 17, 40, 118)), (4, (139, 11, 0, 150))],
)
def test_thinking_tokens_of_real_responses_are_counted_apart(
    server, gemini, tmp_path, line, expected
):
    server.replies = [(200, recorded_gemini_calls()[line - 1]["response"])]
    client = gemini()
    provider, tracer = tracing.start_tracing("test", None, tmp_path / "spans.jsonl")
    reply = tracing.traced_chat(tracer, client, [])
    provider.shutdown()
    counts = dict(zip(("input", "output", "thinking", "total"), expected))
    assert reply.usage == records(tmp_path)[0]["tokens"] == counts
    assert (
        client.input_tokens, client.output_tokens, client.thinking_tokens, client.total_tokens
    ) == expected
    span = json.loads((tmp_path / "spans.jsonl").read_text())["span"]["attributes"]
    names = ("input_tokens", "output_tokens", "output_tokens.reasoning", "total_tokens")
    seen, visible, thinking, total = expected
    assert tuple(span[f"gen_ai.usage.{name}"] for name in names) == (
        seen, visible + thinking, thinking, total)  # the platform prices output only


def test_the_span_holds_what_was_sent_and_changes_none_of_it(server, gemini, tmp_path):
    server.replies = [text_reply(), text_reply()]
    client, tools = gemini(), [{"type": "function", "function": {"name": "look"}}]
    provider, tracer = tracing.start_tracing("test", None, tmp_path / "spans.jsonl")
    messages = [{"role": "user", "content": "hello"}]
    client.chat(messages, tools, tool_choice="auto")
    tracing.traced_chat(tracer, client, messages, tools, tool_choice="auto")
    provider.shutdown()
    plain, traced = [r["request"] for r in records(tmp_path)]
    assert json.dumps(plain) == json.dumps(traced)
    span = json.loads((tmp_path / "spans.jsonl").read_text())["span"]["attributes"]
    assert json.loads(span["gen_ai.tool.definitions"]) == tools == traced["tools"]
    assert json.loads(span["gen_ai.request.parameters"]) == {
        "reasoning_effort": traced["reasoning_effort"], "tool_choice": "auto"}


@pytest.mark.parametrize("result, outcome, status", [
    ({"symptom_present": True, "error": None, "charged": True}, "ok", "OK"),
    ({"status": 404, "body": {"error": "no such task"}}, "ok", "OK"),  # the app's own answer
    ({"status": 0, "body": {"error": "the read failed"}}, "failed", "ERROR"),
    ({"error": "malformed request", "charged": False}, "refused", "ERROR"),
    ({"error": "no experiments left"}, "refused", "ERROR"),
    ({"error": "measurement failed", "charged": True}, "failed", "ERROR"),
    ({"accepted": False, "failed": ["FORM"], "error": "x"}, "refused", "ERROR"),
    ({"accepted": False, "failed": ["MEASUREMENT"]}, "failed", "ERROR"),
    ({"accepted": False, "failed": ["GOAL", "DATA"]}, "rejected", "OK"),
    ({"accepted": True, "failed": []}, "ok", "OK"),
])
def test_a_tool_span_says_how_the_call_ended(tmp_path, result, outcome, status):
    provider, tracer = tracing.start_tracing("test", None, tmp_path / "spans.jsonl")
    before = json.dumps(result)
    assert tracing.traced_tool(tracer, ToolCall("1", "t", {}, "{}"), lambda: result) is result
    provider.shutdown()
    span = json.loads((tmp_path / "spans.jsonl").read_text())["span"]
    assert (span["attributes"]["tool.outcome"], span["status"]["status_code"]) == (outcome, status)
    assert json.dumps(result) == before


@pytest.mark.parametrize(
    "usage, expected",
    [
        ((5, 10, 15, 7), {"input": 5, "output": 3, "thinking": 7, "total": 15}),
        ((5, 3, 15, 7), {"input": 5, "output": 3, "thinking": 7, "total": 15}),
    ],
    ids=["inside-completion", "outside-completion"],
)
def test_given_thinking_tokens_are_used(usage, expected):
    prompt, completion, total, reasoning = usage
    data = {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
        "completion_tokens_details": {"reasoning_tokens": reasoning},
    }
    assert client_module._usage({"usage": data}) == expected


def test_the_next_tool_turn_repeats_the_request_gemini_accepted(server, gemini):
    """Line 4 (200) has the thought signature; line 5 is the same without it (400)."""
    calls = recorded_gemini_calls()
    tool_call, accepted, rejected = calls[2], calls[3], calls[4]
    assert (accepted["status"], rejected["status"]) == (200, 400)
    server.replies = [(200, tool_call["response"]), (200, accepted["response"])]
    client = gemini()
    messages = list(tool_call["request"]["messages"])
    reply = client.chat(messages, tool_call["request"]["tools"])
    tool_result = accepted["request"]["messages"][-1]
    client.chat([*messages, reply.message, tool_result], tool_call["request"]["tools"])
    sent = server.chats[1][1]["messages"]
    assert sent == accepted["request"]["messages"]
    assert sent != rejected["request"]["messages"]
    assert "thought_signature" in json.dumps(sent)


def test_429_raises_quota_exceeded_without_retry(server, gemini):
    details = [
        {"violations": [{"quotaId": "PerDay", "quotaValue": "20"}]},
        {"retryDelay": "31.5s"},
    ]
    server.replies = [(429, [{"error": {"message": "quota", "details": details}}])]
    client = gemini()
    with pytest.raises(QuotaExceeded) as caught:
        client.chat([])
    assert client.calls == 1
    assert caught.value.retry_after_s == 31.5
    assert caught.value.quota_ids == [{"quotaId": "PerDay", "quotaValue": "20"}]


def test_server_errors_are_retried_a_limited_number_of_times(server, gemini, tmp_path):
    server.replies = [(503, {})] * 3
    client = gemini()
    with pytest.raises(LLMError):
        client.chat([])
    assert client.calls == len(records(tmp_path)) == 3


def test_local_provider_sends_no_key_and_stays_on_this_machine(server):
    server.replies = [text_reply()]
    assert LLMClient("local", base_url=server.url).chat([]).text == "42"
    assert "Authorization" not in server.chats[0][0]
    with pytest.raises(LLMError):
        LLMClient("local", base_url="https://example.com")
    with pytest.raises(LLMError):
        LLMClient("gemini")


@pytest.mark.parametrize("settings, effort", [({}, "medium"), ({"reasoning_effort": "high"}, "high"), ({"reasoning_effort": None}, None)])
def test_reasoning_effort_is_sent_and_recorded(server, gemini, tmp_path, settings, effort):
    server.replies = [text_reply()]
    gemini(**settings).chat([])
    assert server.chats[0][1].get("reasoning_effort") == effort
    assert records(tmp_path)[0]["reasoning_effort"] == effort


def test_pacing_waits_between_calls_only_when_set(server, gemini, sleeps):
    server.replies = [text_reply()] * 4
    unpaced = gemini()
    unpaced.chat([])
    unpaced.chat([])
    assert sleeps == []
    paced = gemini(min_interval_s=30)
    paced.chat([])
    assert sleeps == []
    paced.chat([])
    assert len(sleeps) == 1 and 25 < sleeps[0] <= 30


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"<html>Too many requests</html>",
        b"\xff\xfe not text",
        b"null",
        b"[]",
        b"[1]",
        b'"slow down"',
        b"429",
        b'{"error": "slow down"}',
        b'{"error": null, "usage": "none"}',
        b'{"error": {"details": "text"}}',
        b'{"error": {"details": ["text", null, {"violations": "x"}, {"violations": ["x"]}]}}',
        b'{"error": {"message": null, "details": [{"retryDelay": "1.2.3s"}]}}',
        b"[" * 100_000,
    ],
)
def test_any_429_body_raises_quota_exceeded(server, gemini, tmp_path, body):
    server.replies = [(429, body)]
    client = gemini()
    with pytest.raises(QuotaExceeded) as caught:
        client.chat([])
    assert client.calls == len(records(tmp_path)) == 1
    assert caught.value.retry_after_s is None


def test_429_with_an_unreadable_body_raises_quota_exceeded(server, gemini, monkeypatch):
    def broken(response):
        raise requests.exceptions.ContentDecodingError("bad gzip")

    monkeypatch.setattr(client_module, "_read_body", broken)
    server.replies = [(429, b"x")]
    with pytest.raises(QuotaExceeded):
        gemini().chat([])


def echo_in_text():
    status, data = tool_reply()
    data["choices"][0]["message"]["content"] = ECHO
    return status, data


@pytest.mark.parametrize(
    "reply, code",
    [
        ((400, {"error": {"message": ECHO}}), 1),
        ((429, {"error": {"message": ECHO}}), 3),
        (echo_in_text(), 0),
    ],
    ids=["400-message", "429-message", "model-text"],
)
def test_echoed_keys_never_reach_the_exported_trace(
    server, monkeypatch, tmp_path, capfd, reply, code
):
    server.replies = [reply]
    assert run_smoke(server, monkeypatch, tmp_path) == code  # also checks the files
    exported = b"".join(server.bodies).decode("utf-8", "replace")
    assert "[REDACTED]" in exported
    assert_no_keys(exported)
    if code:
        failed = [s for s in server.spans() if s.status.code == 2]
        assert failed and all("[REDACTED]" in s.status.message for s in failed)
        assert all(s.events for s in failed)
    assert_no_keys("".join(capfd.readouterr()))


def test_the_exporters_clean_text_that_did_not_come_through_the_client(
    server, monkeypatch, tmp_path, capfd
):
    """Span fields written directly, and an error page the collector echoes back."""
    keep_fi_env(monkeypatch)
    server.export_status, server.export_reply = 400, ECHO.encode()
    LLMClient("gemini", api_key=GEMINI_KEY)
    provider, tracer = tracing.start_tracing("test", local_target(server), tmp_path / "spans.jsonl")
    with pytest.raises(ValueError):
        with tracer.start_as_current_span(f"name {GEMINI_KEY}") as span:
            span.set_attribute(FI_KEY, [ECHO])
            span.add_event(FI_SECRET, {"text": ECHO})
            raise ValueError(ECHO)
    provider.force_flush()
    provider.shutdown()
    exported = b"".join(server.bodies).decode("utf-8", "replace")
    saved = (tmp_path / "spans.jsonl").read_text()
    for text in (exported, saved):
        assert "exception" in text and "[REDACTED]" in text
        assert_no_keys(text)
    assert_no_keys("".join(capfd.readouterr()))


def keep_fi_env(monkeypatch):
    """start_tracing sets these; make monkeypatch restore them after the test."""
    for name in ("FI_BASE_URL", "FI_TRACES_URL"):
        monkeypatch.setenv(name, "https://stale-shell-value.invalid")


def local_target(server):
    return tracing.trace_target(fi_env(FI_BASE_URL=server.url, FI_TRACES_URL=server.url))


def fi_env(**urls):
    return {"FI_API_KEY": FI_KEY, "FI_SECRET_KEY": FI_SECRET, **urls}


@pytest.mark.parametrize(
    "urls, expected",
    [
        ({}, ("cloud", tracing.CLOUD_URL, tracing.CLOUD_URL)),
        ({"FI_BASE_URL": "", "FI_TRACES_URL": ""}, ("cloud", tracing.CLOUD_URL, tracing.CLOUD_URL)),
        (
            {"FI_BASE_URL": "http://localhost:8000/", "FI_TRACES_URL": "http://localhost:4318"},
            ("local", "http://localhost:8000", "http://localhost:4318"),
        ),
    ],
)
def test_the_env_file_alone_selects_cloud_or_local(monkeypatch, urls, expected):
    keep_fi_env(monkeypatch)
    target = tracing.trace_target(fi_env(**urls))
    assert (target.name, target.api_url, target.traces_url) == expected
    assert_no_keys(repr(target))


@pytest.mark.parametrize(
    "urls",
    [
        {"FI_BASE_URL": "http://localhost:4318"},
        {"FI_TRACES_URL": "http://localhost:4318"},
        {"FI_BASE_URL": "http://localhost:8000", "FI_TRACES_URL": tracing.CLOUD_URL},
        {"FI_BASE_URL": "http://192.168.1.5:8000", "FI_TRACES_URL": "http://192.168.1.5:4318"},
        {"FI_BASE_URL": "http://api.futureagi.com"},
        {"FI_BASE_URL": "https://api.futureagi.com.example.com"},
        {"FI_BASE_URL": "localhost:8000", "FI_TRACES_URL": "localhost:4318"},
    ],
)
def test_ambiguous_or_foreign_urls_are_refused(urls):
    with pytest.raises(ValueError):
        tracing.trace_target(fi_env(**urls))


def test_the_exporter_uses_the_target_and_not_the_shell(monkeypatch, tmp_path):
    keep_fi_env(monkeypatch)
    endpoints = []

    class Recorder(tracing.RedactingExporter):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            endpoints.append(self._endpoint)

    monkeypatch.setattr(tracing, "RedactingExporter", Recorder)
    local = {"FI_BASE_URL": "http://localhost:8000", "FI_TRACES_URL": "http://localhost:4318"}
    for urls in (local, {}):
        target = tracing.trace_target(fi_env(**urls))
        tracing.start_tracing("test", target, tmp_path / "s.jsonl")[0].shutdown()
    assert endpoints == [
        "http://localhost:4318/tracer/v1/traces",
        "https://api.futureagi.com/tracer/v1/traces",
    ]


def test_redact_leaves_other_text_alone():
    assert redact({"a": ["plain %20 text", 1, None]}) == {"a": ["plain %20 text", 1, None]}


def run_smoke(server, monkeypatch, tmp_path, *args, urls=None, keys=True):
    spec = importlib.util.spec_from_file_location("smoke_trace", ROOT / "scripts" / "smoke_trace.py")
    smoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(smoke)
    if urls is None:
        urls = {"FI_BASE_URL": server.url, "FI_TRACES_URL": server.url}
    env = {"GEMINI_API_KEY": GEMINI_KEY, **(fi_env(**urls) if keys else {})}
    monkeypatch.setattr(smoke, "ROOT", tmp_path)
    monkeypatch.setattr(smoke, "dotenv_values", lambda path: env)
    monkeypatch.setattr(client_module, "GEMINI_BASE_URL", server.url)
    keep_fi_env(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["smoke_trace.py", *args])
    code = smoke.main()
    output = "".join(p.read_text() for p in (tmp_path / "runs" / "stage0").iterdir())
    assert_no_keys(output)
    return code


def test_smoke_roundtrip_confirms_one_trace_and_returns_the_signature(server, monkeypatch, tmp_path):
    server.replies = [tool_reply(), text_reply()]
    assert run_smoke(server, monkeypatch, tmp_path, "--roundtrip") == 0
    assert server.exports[0][0]["X-Api-Key"] == FI_KEY
    assert server.exports[0][0]["X-Secret-Key"] == FI_SECRET
    assert len(server.spans()) == 4
    assert len({s.trace_id for s in server.spans()}) == 1
    result, saved = smoke_files(tmp_path)
    assert result["future_agi_target"] == result["trace"]["target"] == "local"
    assert [line["span"]["name"] for line in saved] == [s.name for s in server.spans()]
    assert {line["future_agi_target"] for line in saved} == {"local"}
    assert all("not a Future AGI trace" in line["record"] for line in saved)
    sent_back = server.chats[1][1]["messages"][1]["tool_calls"][0]
    assert sent_back["extra_content"]["google"]["thought_signature"] == "SIG"


def test_a_trace_server_that_is_down_is_recorded_and_not_waited_for():
    with socket.create_server(("127.0.0.1", 0)) as closed:
        url = f"http://127.0.0.1:{closed.getsockname()[1]}"
    target = tracing.trace_target(fi_env(FI_BASE_URL=url, FI_TRACES_URL=url))
    started = time.monotonic()
    found = tracing.confirm_trace("0" * 32, ["a"], target, timeout_s=60, poll_s=0.1)
    assert time.monotonic() - started < 5
    assert (found["confirmed"], found["target"], found["attempts"]) == (False, "local", 3)
    assert found["last_error"] == "ConnectionError"


def smoke_files(tmp_path):
    folder = tmp_path / "runs" / "stage0"
    (result,) = folder.glob("*.json")
    (spans,) = folder.glob("*_otel_spans.jsonl")
    return json.loads(result.read_text()), [json.loads(s) for s in spans.read_text().splitlines()]


def test_jsonl_only_sends_nothing_and_never_claims_a_confirmed_trace(
    server, monkeypatch, tmp_path, capfd
):
    server.replies = [tool_reply()]
    assert run_smoke(server, monkeypatch, tmp_path, "--jsonl-only", keys=False) == 0
    result, saved = smoke_files(tmp_path)
    assert server.exports == []
    assert result["future_agi_target"] == "none" and result["trace"]["confirmed"] is False
    assert len(saved) == 3 and {line["future_agi_target"] for line in saved} == {"none"}
    assert "no Future AGI trace" in capfd.readouterr().out


def test_smoke_stops_before_any_call_when_the_urls_are_wrong(server, monkeypatch, tmp_path):
    (tmp_path / "runs" / "stage0").mkdir(parents=True)
    urls = {"FI_BASE_URL": "http://localhost:4318"}
    assert run_smoke(server, monkeypatch, tmp_path, urls=urls) == 2
    assert server.chats == server.exports == []


def test_smoke_fails_when_the_trace_never_arrives(server, monkeypatch, tmp_path):
    server.lose_traces = True
    server.replies = [tool_reply()]
    monkeypatch.setattr(
        tracing, "confirm_trace", partial(tracing.confirm_trace, timeout_s=1, poll_s=0.2)
    )
    assert run_smoke(server, monkeypatch, tmp_path) == 1


def test_smoke_reports_quota_separately(server, monkeypatch, tmp_path):
    server.replies = [(429, {"error": {"message": "quota"}})]
    assert run_smoke(server, monkeypatch, tmp_path) == 3
