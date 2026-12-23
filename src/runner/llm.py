"""The `llm` object an arm gets: counted, paced, capped, traced, recorded."""

from __future__ import annotations

import json
import time
from typing import Any

from core.logic import BudgetExceeded
from llm import LLMClient, LLMError, QuotaExceeded, Reply, ToolCall
from llm.tracing import traced_chat, traced_tool
from toolbox import ArmToolbox, RunAborted, SafeRecord, tool_definitions

from .quota import DailyLimit, QuotaLedger

# Pauses before the second, third and fourth attempt of one call after HTTP 5xx.
# Every attempt uses the daily quota; the arm's cap counts calls, not attempts.
BACKOFF_S = (5.0, 15.0, 45.0)
MAX_ATTEMPTS = len(BACKOFF_S) + 1
OUTPUT_ALLOWANCE = 4_000  # tokens assumed for thinking and answer until known


class CallCapReached(BudgetExceeded):
    """The run used all its calls. Its outcome is NOT_PROVEN."""


class CountingClient(LLMClient):
    """`LLMClient` that asks the shared ledger before every HTTP attempt.

    It wraps `_post`, the one place where the client touches the network, and
    repeats there after a server error, so retries are counted and paced as well.
    `turns` are the calls the arm made, `calls` (of the base class) the HTTP attempts.
    """

    def __init__(self, *args: Any, ledger: QuotaLedger | None, run: str, cap: int, **kwargs: Any):
        super().__init__(*args, max_transient_retries=0, **kwargs)
        self.ledger, self.run, self.cap = ledger, run, cap
        self.turns = 0
        self.waited_s = 0.0

    def chat(self, *args: Any, **kwargs: Any) -> Reply:
        if self.turns >= self.cap:
            raise CallCapReached(f"no model calls left ({self.cap})")
        self.turns += 1
        return super().chat(*args, **kwargs)

    def _post(self, body: dict[str, Any]) -> tuple[int | None, Any]:
        for pause in (*BACKOFF_S, None):
            status, data = self._attempt(body)
            if status is None or status < 500 or pause is None:
                return status, data
            started = time.monotonic()
            time.sleep(pause)
            self.waited_s += time.monotonic() - started
        raise AssertionError("unreachable")

    def _attempt(self, body: dict[str, Any]) -> tuple[int | None, Any]:
        if self.ledger is None:
            return super()._post(body)
        # About 3 bytes per token: on the high side for English and JSON.
        estimate = len(json.dumps(body).encode()) // 3 + OUTPUT_ALLOWANCE
        started = time.monotonic()
        attempt = self.ledger.acquire(self.run, estimate)
        self.waited_s += time.monotonic() - started
        before, status = self.total_tokens, None
        try:
            status, data = super()._post(body)
            return status, data
        finally:
            self.ledger.settle(attempt, status, (self.total_tokens - before) or None)


class ArmLLM:
    """chat: one model turn. run_tool: execute a tool call of the model and
    return the JSON text for the `tool` message."""

    def __init__(self, client: Any, tracer: Any, tools: ArmToolbox, events: SafeRecord) -> None:
        self._client, self._tracer, self._tools, self._events = client, tracer, tools, events
        self._turns = 0
        self.span_names: list[str] = []
        self.cap_refused = False
        self.stopped: RunAborted | None = None
        # (status, detail) if the last turn got no answer; an arm may hide it.
        self.failed: tuple[str, str] | None = None
        self.tool_definitions = tool_definitions()

    @property
    def calls_left(self) -> int:
        return max(0, self._client.cap - self._client.turns)

    def chat(self, messages: list[dict], tools: list[dict] | None = None,
             tool_choice: Any = None) -> Reply:
        if self.stopped:
            raise self.stopped
        if self.calls_left == 0:
            self.cap_refused = True
            self._events.append("refused", {"tool": "llm", "reason": "no model calls left"})
            raise CallCapReached(f"no model calls left ({self._client.cap})")
        self._turns += 1
        name, started, before = f"llm-{self._turns:02d}", time.monotonic(), self._client.calls
        note: dict[str, Any] = {"turn": self._turns, "span": name}
        try:
            self.span_names.append(name)
            reply = traced_chat(self._tracer, self._client, messages, tools, name=name,
                                tool_choice=tool_choice)
            note |= {"tokens": reply.usage, "finish_reason": reply.finish_reason,
                     "tool_calls": [c.name for c in reply.tool_calls]}
            self.failed = None
            return reply
        except (QuotaExceeded, DailyLimit) as error:
            note["error"] = str(error)
            self.stopped = RunAborted("quota", str(error))
            raise self.stopped from error
        except Exception as error:
            note["error"] = f"{type(error).__name__}: {error}"
            self.failed = ("llm_error" if isinstance(error, LLMError) else "arm_error",
                           note["error"])
            raise
        finally:
            note |= {"http_attempts": self._client.calls - before,
                     "seconds": round(time.monotonic() - started, 3)}
            self._events.append("llm", note)

    def run_tool(self, call: ToolCall) -> str:
        safe = ToolCall(call.id, call.name, call.arguments or {}, call.raw_arguments)
        # A call with broken JSON goes through as its text and is charged like any other.
        arguments = call.raw_arguments if call.arguments is None else call.arguments
        output = traced_tool(
            self._tracer, safe, lambda **_: self._tools.call(call.name, arguments))
        return json.dumps(output, ensure_ascii=False)

    def usage(self) -> dict[str, Any]:
        c = self._client
        return {"cap": c.cap, "calls": c.turns, "http_attempts": c.calls, "input": c.input_tokens,
                "output": c.output_tokens, "thinking": c.thinking_tokens,
                "total": c.total_tokens, "waited_s": round(getattr(c, "waited_s", 0.0), 2)}
