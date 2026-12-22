"""Stage 0 smoke test: one LLM call, one tool call, one confirmed Future AGI trace.

The target, Future AGI Cloud or a local install, comes from .env (see .env.example).
Spans are also saved as OpenTelemetry JSONL, which is not a Future AGI trace.

    .venv/bin/python scripts/smoke_trace.py
    .venv/bin/python scripts/smoke_trace.py --roundtrip
    .venv/bin/python scripts/smoke_trace.py --provider local --model qwen3.5:9b-q4_K_M

--jsonl-only sends nothing to Future AGI and needs no Future AGI keys.
--roundtrip makes a second LLM call that sends the tool result back, which also
checks multi-turn tool use. Exit codes: 0 confirmed
(or, with --jsonl-only, saved), 1 failed, 2 missing or wrong settings,
3 quota exceeded.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fi_instrumentation.fi_types import FiSpanKindValues  # noqa: E402

from llm import LLMClient, QuotaExceeded  # noqa: E402
from llm.secrets import add_secrets, redact  # noqa: E402
from llm.tracing import (  # noqa: E402
    confirm_trace,
    start_tracing,
    trace_target,
    traced_chat,
    traced_tool,
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add_numbers",
            "description": "Add two integers and return the sum.",
            "parameters": {
                "type": "object",
                "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                "required": ["a", "b"],
            },
        },
    }
]


def add_numbers(a, b):
    return {"sum": a + b}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["gemini", "local"], default="gemini")
    parser.add_argument("--model")
    parser.add_argument("--roundtrip", action="store_true")
    parser.add_argument("--jsonl-only", action="store_true")
    args = parser.parse_args()

    # Only the project's .env is read; exported shell variables are ignored.
    env = dotenv_values(ROOT / ".env")
    needed = [] if args.jsonl_only else ["FI_API_KEY", "FI_SECRET_KEY"]
    if args.provider == "gemini":
        needed.insert(0, "GEMINI_API_KEY")
    missing = [name for name in needed if not env.get(name)]
    if missing:
        print(f"Missing in {ROOT / '.env'}: {', '.join(missing)}. See .env.example.")
        return 2
    add_secrets(env.get("GEMINI_API_KEY"), env.get("FI_API_KEY"), env.get("FI_SECRET_KEY"))
    try:
        target = None if args.jsonl_only else trace_target(env)
    except ValueError as exc:
        print(f"Check {ROOT / '.env'}: {exc}. See .env.example.")
        return 2
    target_name = target.name if target else "none"

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = ROOT / "runs" / "stage0"
    raw_path = out_dir / f"smoke_trace_{stamp}_llm.jsonl"
    spans_path = out_dir / f"smoke_trace_{stamp}_otel_spans.jsonl"
    client = LLMClient(
        args.provider,
        model=args.model,
        api_key=env.get("GEMINI_API_KEY"),
        log_path=raw_path,
    )
    result = {
        "started_at": stamp,
        "provider": client.provider,
        "model": client.model,
        "reasoning_effort": client.reasoning_effort,
        "ok": False,
        "future_agi_target": target_name,
        "otel_jsonl": str(spans_path.relative_to(ROOT)),
        "llm_raw": str(raw_path.relative_to(ROOT)),
    }
    exit_code = 1
    try:
        result.update(run(client, args.roundtrip, target, spans_path))
        result["ok"] = result["trace"]["confirmed"] if target else spans_path.exists()
        exit_code = 0 if result["ok"] else 1
    except QuotaExceeded as exc:
        result.update(error=str(exc), quota_ids=exc.quota_ids, retry_after_s=exc.retry_after_s)
        exit_code = 3
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"

    result["llm_calls"] = client.calls
    result["tokens"] = {
        "input": client.input_tokens,
        "output": client.output_tokens,
        "thinking": client.thinking_tokens,
        "total": client.total_tokens,
    }
    result = redact(result)
    text = json.dumps(result, ensure_ascii=False, indent=2, default=str)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"smoke_trace_{stamp}.json"
    out_path.write_text(text + "\n", encoding="utf-8")

    success = f"OK, trace confirmed on {target_name} Future AGI"
    if not target:
        success = "OK, saved as OpenTelemetry JSONL only, no Future AGI trace"
    print(f"{success if result['ok'] else 'FAILED'}: {out_path}")
    if not result["ok"]:
        trace = result.get("trace", {})
        print(result.get("error") or {k: v for k, v in trace.items() if k != "server_response"})
    return exit_code


def run(client, roundtrip, target, spans_path):
    provider, tracer = start_tracing("eksik-sart-smoke", target, spans_path)
    messages = [{"role": "user", "content": "Use the tool to add 19 and 23."}]
    try:
        with tracer.start_as_current_span(
            "smoke-run", fi_span_kind=FiSpanKindValues.AGENT
        ) as root:
            trace_id = format(root.get_span_context().trace_id, "032x")
            root.set_input(messages[0]["content"])
            reply = traced_chat(tracer, client, messages, TOOLS, name="llm-call-1")
            if len(reply.tool_calls) != 1 or reply.tool_calls[0].name != "add_numbers":
                raise RuntimeError("the model did not make exactly one add_numbers call")
            call = reply.tool_calls[0]
            tool_result = traced_tool(tracer, call, add_numbers)
            spans = ["smoke-run", "llm-call-1", "tool-add_numbers"]
            final_text = None
            if roundtrip:
                messages += [
                    reply.message,
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": json.dumps(tool_result),
                    },
                ]
                final_text = traced_chat(tracer, client, messages, TOOLS, name="llm-call-2").text
                spans.append("llm-call-2")
            root.set_output(final_text or json.dumps(tool_result))
    finally:
        provider.force_flush()
        provider.shutdown()
    trace = {"target": "none", "confirmed": False, "trace_id": trace_id}
    if target:
        trace = confirm_trace(trace_id, spans, target)
    return {
        "tool_call": {"name": call.name, "arguments": call.arguments, "result": tool_result},
        "final_text": final_text,
        "trace": trace,
    }


if __name__ == "__main__":
    sys.exit(main())
