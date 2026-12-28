"""The `llm` object an arm gets: counted, paced, capped, traced, recorded."""

from __future__ import annotations

import json
import random
import time
from typing import Any

from core.logic import BudgetExceeded
from llm import LLMClient, LLMError, QuotaExceeded, Reply, ToolCall
from llm.tracing import traced_chat, traced_tool
from toolbox import ArmToolbox, RunAborted, SafeRecord, tool_definitions

from .quota import DailyLimit, QuotaLedger

# Pauses between the attempts of one call after HTTP 5xx, a timeout or a lost
# connection. Every attempt uses the daily quota; the arm's cap counts calls.
BACKOFF_S = (5.0, 15.0, 30.0, 60.0, 120.0, 180.0, 180.0, 180.0, 180.0)
JITTER = (0.8, 1.2)
SHARED_AFTER = 3  # from this failure in a row on, the pause holds for the whole batch
MAX_ATTEMPTS = len(BACKOFF_S) + 1
CONTROL = "This is a test. Give any short answer."
OUTPUT_ALLOWANCE = 4_000  # tokens assumed for thinking and answer until known


class CallCapReached(BudgetExceeded):
    """The run used all its calls. Its outcome is NOT_PROVEN."""


class CountingClient(LLMClient):
    """`LLMClient` that asks the shared ledger before every HTTP attempt.

    It wraps `_post`, the one place where the client touches the network, and
    repeats there after a failure of the service, so retries are counted and paced as well.
    `turns` are the calls the arm made, `calls` (of the base class) the HTTP attempts.
    """

    def __init__(self, *args: Any, ledger: QuotaLedger | None, run: str, cap: int,
                 retry: bool = True, **kwargs: Any):
        super().__init__(*args, max_transient_retries=0, **kwargs)
        self.ledger, self.run, self.cap = ledger, run, cap
        self.retry = retry
        self.turns = 0
        self.waited_s = 0.0
        self.retries: list[dict[str, Any]] = []  # failed attempts of the latest call
        self.gave_up = False  # the latest call got no answer in all its attempts
        self.last_status: int | None = None

    def chat(self, *args: Any, **kwargs: Any) -> Reply:
        if self.turns >= self.cap:
            raise CallCapReached(f"no model calls left ({self.cap})")
        self.turns += 1
        return super().chat(*args, **kwargs)

    def _post(self, body: dict[str, Any]) -> tuple[int | None, Any]:
        """Send the same request until it is answered. 429 is an answer."""
        self.retries, self.gave_up, self.last_status = [], False, None
        attempts = MAX_ATTEMPTS if self.retry else 1
        for attempt in range(1, attempts + 1):
            status, data, lost = None, None, None
            try:
                status, data = self._attempt(body)
            except LLMError as error:  # timeout or broken connection
                lost = error
            self.last_status = status
            if not lost and status != 408 and status < 500:
                return status, data
            last = self.gave_up = attempt == attempts
            pause = BACKOFF_S[min(attempt, len(BACKOFF_S)) - 1] * random.uniform(*JITTER)
            shared = self.ledger is not None and attempt >= SHARED_AFTER
            self.retries.append({
                "attempt": attempt, "trouble": str(lost or f"HTTP {status}"),
                "pause_s": 0.0 if last and not shared else round(pause, 1),
                "whole_batch": shared})
            if shared:
                self.ledger.pause(self.run, pause)  # `acquire` waits, in every process
            elif not last:
                self._sleep(pause)
            if last:
                if lost:
                    raise lost
                return status, data
        raise AssertionError("unreachable")

    def refuses_everything(self, tools: list[dict] | None, tool_choice: Any) -> bool:
        """After a refused request: does the service also refuse a harmless one with
        the same tools and settings? Then the key or a schema is wrong, not the arm."""
        body = {"model": self.model, "messages": [{"role": "user", "content": CONTROL}],
                "tools": tools, "tool_choice": tool_choice,
                "reasoning_effort": self.reasoning_effort}
        try:
            status, _ = self._post({k: v for k, v in body.items() if v})
        except (LLMError, DailyLimit):
            return False
        return status not in (200, 408, 429) and status < 500

    def _sleep(self, seconds: float) -> None:
        self.waited_s += seconds
        (self.ledger.sleep if self.ledger else time.sleep)(seconds)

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
        self.span_names: list[str] = []  # one entry for every model and tool span
        self.cap_refused = False
        self.stopped: RunAborted | None = None
        # (status, detail) if the last turn gave no usable answer; an arm may hide it.
        # Status "completed": the arm's or the model's failure, so it is final.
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
        self._client.retries = []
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
            self.stopped = RunAborted("quota", f"interrupted by the quota: {error}")
            raise self.stopped from error
        except Exception as error:
            note["error"] = f"{type(error).__name__}: {error}"
            attempts = list(self._client.retries)
            self.failed = (self._status_of(error, tools, tool_choice), note["error"])
            self._client.retries = attempts  # not those of the control
            raise
        finally:
            note |= {"http_attempts": self._client.calls - before,
                     "failed_attempts": self._client.retries,
                     "seconds": round(time.monotonic() - started, 3)}
            self._events.append("llm", note)

    def _status_of(self, error: Exception, tools: Any, tool_choice: Any) -> str:
        """Only a failure that no arm can cause may lead to another run."""
        if isinstance(error, LLMError):
            if self._client.gave_up:
                return "llm_error"
            if self._client.last_status not in (None, 200) \
                    and self._client.refuses_everything(tools, tool_choice):
                return "llm_refused"
        return "completed"  # an unusable answer, or a request the service will not take

    def run_tool(self, call: ToolCall) -> str:
        safe = ToolCall(call.id, call.name, call.arguments or {}, call.raw_arguments)
        # A call with broken JSON goes through as its text and is charged like any other.
        arguments = call.raw_arguments if call.arguments is None else call.arguments
        self.span_names.append(f"tool-{call.name}")
        output = traced_tool(
            self._tracer, safe, lambda **_: self._tools.call(call.name, arguments))
        return json.dumps(output, ensure_ascii=False)

    def usage(self) -> dict[str, Any]:
        """model_calls: turns of the arm, which its cap counts. http_requests: every
        attempt sent, also repeated ones after a server error, which the daily quota
        counts. "calls" and "http_attempts" are the same numbers under older names."""
        c = self._client
        return {"cap": c.cap, "model_calls": c.turns, "http_requests": c.calls,
                "calls": c.turns, "http_attempts": c.calls, "input": c.input_tokens,
                "output": c.output_tokens, "thinking": c.thinking_tokens,
                "total": c.total_tokens, "waited_s": round(getattr(c, "waited_s", 0.0), 2)}
