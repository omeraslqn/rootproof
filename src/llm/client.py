"""Thin chat-with-tools client.

Gemini and local servers (Ollama, LM Studio, mlx_lm) both speak the OpenAI
chat-completions format, so there is one code path. There is no automatic
fallback: the provider is chosen once, by the caller.
"""

import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests

from .secrets import add_secrets, redact

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_MODEL = "gemini-3.5-flash-lite"
LOCAL_BASE_URL = "http://127.0.0.1:11434/v1"
LOCAL_MODEL = "qwen3.5:9b-q4_K_M"
DEFAULT_REASONING_EFFORT = "medium"  # the model default, "minimal", can stop tool use early

TRANSIENT = {500, 502, 503, 504}


class LLMError(RuntimeError):
    """The call failed for a reason other than quota."""


class QuotaExceeded(LLMError):
    """HTTP 429. Never retried here; the caller decides whether to wait or stop.

    `quota_ids` and `retry_after_s` are whatever the provider sent, possibly empty.
    """

    def __init__(self, message, quota_ids=(), retry_after_s=None):
        super().__init__(message)
        self.quota_ids = list(quota_ids)
        self.retry_after_s = retry_after_s


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict | None  # None when the model produced invalid JSON
    raw_arguments: str


@dataclass
class Reply:
    # Append `message` to the history unchanged: Gemini rejects the next turn
    # if the thought signature attached to a tool call is missing.
    message: dict
    text: str
    tool_calls: list[ToolCall]
    finish_reason: str | None
    usage: dict = field(default_factory=dict)  # input, output, thinking, total; see _usage


class LLMClient:
    def __init__(
        self,
        provider="gemini",
        *,
        model=None,
        api_key=None,
        base_url=None,
        log_path=None,
        reasoning_effort=DEFAULT_REASONING_EFFORT,  # None leaves it to the model
        min_interval_s=0.0,  # pacing: 60 / RPM keeps calls under a per-minute limit
        max_transient_retries=2,
        timeout_s=120,
    ):
        if provider == "gemini":
            if not api_key:
                raise LLMError("GEMINI_API_KEY is missing; add it to .env")
            if base_url:
                raise LLMError("base_url is only for the local provider")
            self.base_url = GEMINI_BASE_URL
            self.model = model or GEMINI_MODEL
        elif provider == "local":
            self.base_url = (base_url or LOCAL_BASE_URL).rstrip("/")
            if urlsplit(self.base_url).hostname not in {"127.0.0.1", "localhost", "::1"}:
                raise LLMError("the local provider must be on this machine")
            self.model = model or LOCAL_MODEL
            api_key = None
        else:
            raise LLMError(f"unknown provider: {provider}")

        self.provider = provider
        self.reasoning_effort = reasoning_effort
        self.min_interval_s = min_interval_s
        self.max_transient_retries = max_transient_retries
        self.timeout_s = timeout_s
        self.log_path = Path(log_path) if log_path else None
        # calls = HTTP attempts, because every attempt may use up quota.
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0  # visible output only
        self.thinking_tokens = 0
        self.total_tokens = 0
        self._api_key = api_key
        add_secrets(api_key)
        self._last_call = None
        self._session = requests.Session()
        self._session.trust_env = False  # ignore ~/.netrc and proxy variables

    def chat(self, messages, tools=None, tool_choice=None):
        """Send one chat turn. `tools` use the OpenAI function-tool format."""
        # No temperature: it is deprecated for Gemini 3.5 and later.
        body = {"model": self.model, "messages": messages}
        if tools:
            body["tools"] = tools
        if tool_choice:
            body["tool_choice"] = tool_choice
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort

        for attempt in range(self.max_transient_retries + 1):
            status, data = self._post(body)
            if status not in TRANSIENT:
                break
            if attempt < self.max_transient_retries:
                time.sleep(2**attempt)

        if status == 429:
            raise _quota_error(data)
        if status != 200:
            raise LLMError(f"HTTP {status}: {_error_message(data)}")
        return _parse(data)

    def _post(self, body):
        if self._last_call is not None:
            wait = self._last_call + self.min_interval_s - time.monotonic()
            if wait > 0:
                time.sleep(wait)
        self._last_call = time.monotonic()
        self.calls += 1

        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        started = datetime.now(timezone.utc).isoformat()
        status, data, error = None, None, None
        try:
            response = self._session.post(
                f"{self.base_url}/chat/completions",
                json=body,
                headers=headers,
                timeout=self.timeout_s,
                allow_redirects=False,
                stream=True,  # keeps the status even if the body cannot be read
            )
            status = response.status_code
            data = _read_body(response)
        except requests.RequestException as exc:
            error = redact(f"{type(exc).__name__}: {exc}")

        usage = _usage(data)
        self.input_tokens += usage.get("input", 0)
        self.output_tokens += usage.get("output", 0)
        self.thinking_tokens += usage.get("thinking", 0)
        self.total_tokens += usage.get("total", 0)
        self._log(
            {
                "started_at": started,
                "duration_s": round(time.monotonic() - self._last_call, 3),
                "call": self.calls,
                "provider": self.provider,
                "base_url": self.base_url,
                "reasoning_effort": self.reasoning_effort,
                "min_interval_s": self.min_interval_s,
                "request": body,
                "status": status,
                "response": data,
                "tokens": usage,
                "error": error,
            }
        )
        if error and status != 429:
            raise LLMError(error)
        return status, data

    def _log(self, record):
        if not self.log_path:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(redact(record), ensure_ascii=False) + "\n")


def _read_body(response):
    """Return the body with secrets removed: parsed JSON, or text if it is not JSON."""
    try:
        return redact(response.json())
    except (ValueError, RecursionError):
        return redact(response.text)


def _usage(data):
    """Return token counts as input, output (visible), thinking and total.

    Gemini's compatible endpoint leaves thinking out of completion_tokens and
    reports it only through the total, so it is total - input - output. Servers
    that count thinking inside completion_tokens without saying so (possibly
    local ones) give 0 here. Counts the server did not send are left out.
    """
    usage = data.get("usage") if isinstance(data, dict) else None
    if not isinstance(usage, dict):
        return {}
    names = {"input": "prompt_tokens", "output": "completion_tokens", "total": "total_tokens"}
    tokens = {k: usage[v] for k, v in names.items() if isinstance(usage.get(v), int)}
    details = usage.get("completion_tokens_details")
    given = details.get("reasoning_tokens") if isinstance(details, dict) else None
    if len(tokens) == 3:
        gap = max(0, tokens["total"] - tokens["input"] - tokens["output"])
        if isinstance(given, int) and gap == 0:  # OpenAI style: already inside output
            tokens["output"] -= given
        tokens["thinking"] = given if isinstance(given, int) else gap
    elif isinstance(given, int):
        tokens["thinking"] = given
    return tokens


def _parse(data):
    try:
        choice = data["choices"][0]
        message = choice["message"]
    except (KeyError, IndexError, TypeError):
        raise LLMError("response has no message") from None
    calls = []
    for call in message.get("tool_calls") or []:
        raw = call["function"].get("arguments") or "{}"
        try:
            arguments = json.loads(raw)
        except ValueError:
            arguments = None
        if not isinstance(arguments, dict):
            arguments = None
        calls.append(ToolCall(call.get("id", ""), call["function"]["name"], arguments, raw))
    return Reply(
        message=message,
        text=message.get("content") or "",
        tool_calls=calls,
        finish_reason=choice.get("finish_reason"),
        usage=_usage(data),
    )


def _error(data):
    # Gemini's OpenAI-compatible endpoint wraps errors in a one-item list.
    if isinstance(data, list) and data:
        data = data[0]
    error = data.get("error") if isinstance(data, dict) else None
    return error if isinstance(error, dict) else {"message": str(error or data)}


def _error_message(data):
    return str(_error(data).get("message", ""))[:500]


def _quota_error(data):
    """Build QuotaExceeded from any 429 body. Odd shapes only lose the extra detail."""
    quota_ids, retry_after = [], None
    for detail in _dicts(_error(data).get("details")):
        for violation in _dicts(detail.get("violations")):
            quota_ids.append(
                {k: violation[k] for k in ("quotaId", "quotaValue") if k in violation}
            )
        match = re.fullmatch(r"(\d+(?:\.\d+)?)s", str(detail.get("retryDelay", "")))
        if match:
            retry_after = float(match.group(1))
    return QuotaExceeded(
        f"HTTP 429, quota exceeded: {_error_message(data)}", quota_ids, retry_after
    )


def _dicts(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []
