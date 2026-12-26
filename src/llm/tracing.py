"""Manual spans sent to Future AGI (cloud or self-hosted), a check that a trace
really reached the server, and a local OpenTelemetry JSONL copy of every span.

The JSONL file is not a Future AGI trace: it proves only that the span was made.
"""

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import requests
from fi_instrumentation import FITracer, HTTPSpanExporter, register
from fi_instrumentation.fi_types import FiSpanKindValues, ProjectType, SpanAttributes
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import Event, ReadableSpan
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import Status, StatusCode

from .secrets import add_secrets, redact

CLOUD_URL = "https://api.futureagi.com"
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
UNREACHABLE_AFTER = 3
JSONL_RECORD = "OpenTelemetry JSONL span; local file, not a Future AGI trace"


@dataclass(frozen=True)
class TraceTarget:
    """One Future AGI server. `name` is "cloud" or "local" (self-hosted here)."""

    name: str
    api_url: str  # keys, projects and trace read-back
    traces_url: str  # where spans are sent
    api_key: str = field(repr=False)
    secret_key: str = field(repr=False)

    @property
    def headers(self):
        return {"X-Api-Key": self.api_key, "X-Secret-Key": self.secret_key}


def trace_target(env):
    """Choose cloud or local from the .env values alone. No URLs means cloud.

    A self-hosted install serves its API and its trace collector on different
    ports, so local needs both URLs. Anything ambiguous is an error, so keys
    never go to a server that was not meant.
    """
    api_url = (env.get("FI_BASE_URL") or CLOUD_URL).strip().rstrip("/")
    traces_url = (env.get("FI_TRACES_URL") or api_url).strip().rstrip("/")
    names = {_server_name(api_url), _server_name(traces_url)}
    if len(names) != 1 or None in names:
        raise ValueError("FI_BASE_URL and FI_TRACES_URL must both be Future AGI Cloud or both be on this machine")
    name = names.pop()
    if name == "local" and not env.get("FI_TRACES_URL"):
        raise ValueError("local Future AGI also needs FI_TRACES_URL (the collector, usually port 4318)")
    return TraceTarget(name, api_url, traces_url, env["FI_API_KEY"], env["FI_SECRET_KEY"])


def _server_name(url):
    if url == CLOUD_URL:
        return "cloud"
    parts = urlsplit(url)
    return "local" if parts.scheme == "http" and parts.hostname in LOOPBACK else None


class RedactingExporter(HTTPSpanExporter):
    """Last gate before the network: cleans every text field of every span.

    Exception events and status descriptions are written by OpenTelemetry itself,
    so cleaning only what our code sets would miss them.
    """

    def export(self, spans, *args, **kwargs):
        return super().export([_redacted_span(span) for span in spans], *args, **kwargs)


class JsonlExporter(SpanExporter):
    """Append every span to a local file, one redacted JSON object per line."""

    def __init__(self, path, target_name):
        self.path = Path(path)
        self.target_name = target_name

    def export(self, spans):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            for span in spans:
                record = {
                    "record": JSONL_RECORD,
                    "future_agi_target": self.target_name,
                    "span": json.loads(_redacted_span(span).to_json()),
                }
                file.write(json.dumps(record, ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS


def _redacted_span(span):
    return ReadableSpan(
        name=redact(span.name),
        context=span.context,
        parent=span.parent,
        resource=Resource(redact(dict(span.resource.attributes)), span.resource.schema_url),
        attributes=redact(dict(span.attributes)),
        events=[
            Event(redact(e.name), redact(dict(e.attributes or {})), e.timestamp)
            for e in span.events
        ],
        kind=span.kind,
        status=Status(span.status.status_code, redact(span.status.description)),
        start_time=span.start_time,
        end_time=span.end_time,
        instrumentation_scope=span.instrumentation_scope,
    )  # links are dropped: we never create any


def start_tracing(project_name, target, jsonl_path):
    """Return (provider, tracer). Call provider.force_flush() before confirming.

    Spans always go to jsonl_path. They also go to `target`, unless it is None.
    """
    jsonl = JsonlExporter(jsonl_path, target.name if target else "none")
    settings = {"project_name": project_name, "project_type": ProjectType.OBSERVE, "verbose": False}
    if target is None:
        provider = register(span_exporter=jsonl, batch=False, **settings)
    else:
        add_secrets(target.api_key, target.secret_key)
        # The SDK takes its endpoints from the environment, and only for those
        # does it refuse redirects and proxies when it sends the keys.
        os.environ.update(FI_BASE_URL=target.api_url, FI_TRACES_URL=target.traces_url)
        provider = register(span_exporter=RedactingExporter(headers=target.headers), **settings)
        provider.add_span_processor(SimpleSpanProcessor(jsonl))
    return provider, FITracer(provider.get_tracer("rootproof"))


def traced_chat(tracer, client, messages, tools=None, name="llm-call", **kwargs):
    """Run client.chat inside an LLM span. The span copies what is sent and changes nothing.

    The platform prices output tokens only, so thinking counts as output here, as it
    does in the total. `reply.usage` keeps the two apart.
    """
    settings = {"reasoning_effort": getattr(client, "reasoning_effort", None), **kwargs}
    settings = {k: v for k, v in settings.items() if v}
    with tracer.start_as_current_span(name, fi_span_kind=FiSpanKindValues.LLM) as span:
        span.set_input(json.dumps(messages, ensure_ascii=False))
        span.set_attributes(
            {
                SpanAttributes.GEN_AI_PROVIDER_NAME: client.provider,
                SpanAttributes.GEN_AI_REQUEST_MODEL: client.model,
                SpanAttributes.GEN_AI_REQUEST_PARAMETERS: json.dumps(settings),
            }
        )
        if tools:
            span.set_attribute(SpanAttributes.GEN_AI_TOOL_DEFINITIONS,
                               json.dumps(tools, ensure_ascii=False))
        reply = client.chat(messages, tools, **kwargs)
        span.set_output(json.dumps(reply.message, ensure_ascii=False))
        usage = dict(reply.usage)
        if "output" in usage:
            usage["output"] += usage.get("thinking", 0)
        for attribute, key in (
            (SpanAttributes.GEN_AI_USAGE_INPUT_TOKENS, "input"),
            (SpanAttributes.GEN_AI_USAGE_OUTPUT_TOKENS, "output"),
            (SpanAttributes.GEN_AI_USAGE_OUTPUT_TOKENS_REASONING, "thinking"),
            (SpanAttributes.GEN_AI_USAGE_TOTAL_TOKENS, "total"),
        ):
            if usage.get(key) is not None:
                span.set_attribute(attribute, usage[key])
        return reply


def tool_outcome(result):
    """(outcome, reason) of a tool result, read from the result alone.

    "refused": turned back, nothing was measured and nothing charged, or a proposal
    with a mistake in its form. "failed": it ran or was charged, but gave no result, also
    if the gate could not measure.
    "rejected": the gate measured or checked the evidence and said no. Else "ok".
    """
    if not isinstance(result, dict):
        return "ok", ""
    if result.get("accepted") is False:
        codes = [str(code) for code in result.get("failed") or ()]
        outcome = {"FORM": "refused", "MEASUREMENT": "failed"}.get(",".join(codes), "rejected")
        return outcome, ", ".join(codes)
    body = result.get("body")
    inner = body.get("error") if result.get("status") == 0 and isinstance(body, dict) else None
    reason = result.get("error") or inner
    if not reason:
        return "ok", ""
    ran = inner or result.get("charged")
    return "failed" if ran else "refused", str(reason)


def traced_tool(tracer, call, function):
    """Run function(**call.arguments) inside a TOOL span."""
    with tracer.start_as_current_span(
        f"tool-{call.name}", fi_span_kind=FiSpanKindValues.TOOL
    ) as span:
        span.set_attributes(
            {
                SpanAttributes.GEN_AI_TOOL_NAME: call.name,
                SpanAttributes.GEN_AI_TOOL_CALL_ID: call.id,
                SpanAttributes.GEN_AI_TOOL_CALL_ARGUMENTS: call.raw_arguments,
            }
        )
        span.set_input(call.raw_arguments)
        if call.arguments is None:
            raise ValueError("tool arguments are not a JSON object")
        result = function(**call.arguments)
        span.set_output(json.dumps(result, ensure_ascii=False))
        outcome, reason = tool_outcome(result)
        span.set_attribute("tool.outcome", outcome)
        if reason:
            span.set_attribute("tool.outcome_reason", reason)
        if outcome in ("refused", "failed"):  # "rejected" is a proper answer of the gate
            span.set_status(Status(StatusCode.ERROR, reason))
        return result


def confirm_trace(trace_id, span_names, target, timeout_s=90, poll_s=3):
    """Read the trace back until every expected span is on the server.

    Sending is not proof: exporters swallow upload errors. Returns a dict whose
    `confirmed` is True only when the server returned all `span_names`. A server
    that gives no answer UNREACHABLE_AFTER times in a row is not waited for.
    """
    # The exporter sends 32 hex digits; the platform may show the same id as a UUID.
    ids = [str(uuid.UUID(hex=trace_id)), trace_id]
    deadline = time.monotonic() + timeout_s
    result = {
        "target": target.name,
        "api_url": target.api_url,
        "confirmed": False,
        "trace_id": trace_id,
        "attempts": 0,
    }
    unanswered = 0
    session = requests.Session()
    session.trust_env = False  # ignore ~/.netrc and proxy variables
    while True:
        for candidate in ids:
            result["attempts"] += 1
            try:
                response = session.get(
                    f"{target.api_url}/tracer/trace/{candidate}/",
                    headers=target.headers,
                    timeout=10,
                    allow_redirects=False,
                )
            except requests.RequestException as exc:
                result["last_error"] = type(exc).__name__
                unanswered += 1
                break  # the other form of the id would go unanswered too
            unanswered = 0
            result["last_status"] = response.status_code
            if response.status_code in (401, 403):
                result["last_error"] = f"{target.name} Future AGI rejected the keys"
                return result
            if response.status_code != 200:
                continue
            try:
                body = redact(response.json())
            except ValueError:
                result["last_error"] = "the server did not return JSON"
                continue
            found = _span_names(body)
            result["spans_on_server"] = sorted(found)
            if set(span_names) <= found:
                result.update(confirmed=True, server_response=body)
                result.pop("last_error", None)
                return result
        if unanswered >= UNREACHABLE_AFTER or time.monotonic() >= deadline:
            return result
        time.sleep(poll_s)


def _span_names(node):
    """Collect names of all `observation_span` objects, however deeply nested."""
    if isinstance(node, list):
        return set().union(*map(_span_names, node))
    if not isinstance(node, dict):
        return set()
    names = set().union(*map(_span_names, node.values()))
    span = node.get("observation_span")
    if isinstance(span, dict) and isinstance(span.get("name"), str):
        names.add(span["name"])
    return names
