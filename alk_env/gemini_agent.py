"""Our Gemini model as an outside agent of this environment. See MODEL_TRIAL.md.

    PY=build/evals_trial/env/bin/python
    $PY alk_env/run.py --agent-command "<repo>/.venv/bin/python <repo>/alk_env/gemini_agent.py"

It only carries messages. The model gets what the environment sends, and FORMAT. Whatever the
model answers goes to the environment as it is:
- a tool call becomes one line, one step;
- several calls in one reply are all sent, one after another, in the model's order;
- text without a tool call is sent as the line itself (line breaks become spaces). The environment
  runs it if it is an action, and otherwise answers that it is unreadable.

Client, model settings, pacing, retries and the daily request counter are the product's.
Records: runs/alk_env/gemini/<time>/, one folder per task: `requests.jsonl` (every request and
reply) and `end.json` (why it stopped; "measured": false means that the model did not cause it,
so the task is no wrong answer; the rule is in MODEL_TRIAL.md, `why` below applies it).
The last line of stderr repeats `end.json`; the environment keeps it in `agent_stderr.txt`.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from arms.common import TOOL_CHOICE, compact  # noqa: E402
from llm import LLMError, QuotaExceeded  # noqa: E402
from llm.secrets import redact  # noqa: E402
from runner.__main__ import LEDGER, _environment  # noqa: E402
from runner.llm import CallCapReached, CountingClient  # noqa: E402
from runner.quota import DailyLimit, QuotaLedger, RequestTooLarge  # noqa: E402

RECORDS = ROOT / "runs" / "alk_env" / "gemini"
FORMAT = """
# Format
Call the tools as functions, one tool at a time. Each call is passed on as the line described \
above, and the answer comes back as its result.
"""
MAX_REQUESTS = 35  # per task, repeated ones included
FAIR_REPLIES = 25  # what our product agent may use (runner.policy, k4)
# The environment waits 300 s for an answer and 1800 s for a task. One request may take 120 s, so
# none starts later than this.
ANSWER_START_S, TASK_START_S = 170, 1660


class NotMeasured(Exception):
    """The service or the clock stopped us, not the model."""


class OwnFault(Exception):
    """The environment's message did not come or could not be read. Never the model's doing."""


class Client(CountingClient):
    """The product's client with two more limits, checked before every HTTP request."""

    deadline = float("inf")

    def _attempt(self, body: dict[str, Any]) -> tuple[int | None, Any]:
        if self.calls >= MAX_REQUESTS:
            raise CallCapReached(f"no requests left ({MAX_REQUESTS}); last trouble: {self.trouble()}")
        self.wait(0)
        return super()._attempt(body)

    def wait(self, seconds: float) -> None:
        """Every pause of the client and of the shared counter comes through here."""
        if time.monotonic() + seconds > self.deadline:
            raise NotMeasured(f"too late to start another request; pause still due: {seconds:.0f} s; "
                              f"last trouble: {self.trouble()}")
        time.sleep(seconds)

    def trouble(self) -> str:
        """Why the present request had to be repeated."""
        return self.retries[-1]["trouble"] if self.retries else "none"


def make_client(folder: Path) -> Client:
    ledger = QuotaLedger(LEDGER)
    client = Client("gemini", api_key=_environment().get("GEMINI_API_KEY"),
                    log_path=folder / "requests.jsonl", ledger=ledger,
                    run=f"alk_env/{folder.name}", cap=MAX_REQUESTS)
    ledger.sleep = client.wait
    return client


class Over(Exception):
    """The environment ended the task."""


class Player:
    def __init__(self, client: Client, lines: Any, out: Any) -> None:
        self.client, self.lines, self.out = client, lines, out
        self.started, self.tools = time.monotonic(), None
        self.counts = {"replies": 0, "steps": 0, "replies_with_several_calls": 0,
                       "replies_without_call": 0}

    def receive(self) -> dict[str, Any]:
        try:
            message = json.loads(self.lines.readline())
            over = message["type"] == "end"
        except Exception as error:
            raise OwnFault(f"{type(error).__name__}: {error}") from error
        if over:
            raise Over
        self.client.deadline = min(time.monotonic() + ANSWER_START_S, self.started + TASK_START_S)
        return message

    def step(self, line: str) -> str:
        self.counts["steps"] += 1
        self.out.write(line.replace("\n", " ").encode("utf-8", "surrogatepass") + b"\n")
        self.out.flush()
        return compact(self.receive())

    def play(self) -> None:
        task = self.receive()
        self.tools = task.pop("tools")
        messages = [{"role": "system", "content": task.pop("instructions") + FORMAT},
                    {"role": "user", "content": compact(task)}]
        while True:
            reply = self.client.chat(messages, tools=self.tools, tool_choice=TOOL_CHOICE)
            self.counts["replies"] += 1
            messages.append(reply.message)  # unchanged: may carry signatures
            self.counts["replies_with_several_calls"] += len(reply.tool_calls) > 1
            for call in reply.tool_calls:
                # Arguments that are no JSON object go on as the text the model wrote.
                arguments = call.raw_arguments if call.arguments is None else call.arguments
                result = self.step(json.dumps({"tool": call.name, "arguments": arguments}))
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
            if not reply.tool_calls:
                self.counts["replies_without_call"] += 1
                messages.append({"role": "user", "content": self.step(reply.text)})


def why(error: Exception, client: Client | None, player: Player | None) -> tuple[str, bool]:
    """(reason, measured). Measured: only what the model caused. See MODEL_TRIAL.md."""
    if isinstance(error, Over):
        return "environment", True
    if isinstance(error, CallCapReached):  # repeated requests may have used up the model's share
        return "request_cap", player.counts["replies"] >= FAIR_REPLIES
    if isinstance(error, RequestTooLarge):
        return "conversation_too_long", True
    if isinstance(error, (DailyLimit, QuotaExceeded)):
        return "quota", False
    if isinstance(error, NotMeasured):
        return "service", False
    # The environment is gone or not to be understood, or the disk is full. This also holds after a
    # good reply of the model (HTTP 200), so it must be asked before the last lines.
    if isinstance(error, (OSError, OwnFault)):
        return "adapter_error", False
    if isinstance(error, LLMError) and client and client.last_status != 200:
        if client.gave_up:
            return "service", False
        try:  # the model is to blame only if the service takes a harmless request
            client.refuses_everything(player.tools, TOOL_CHOICE)
        except (NotMeasured, CallCapReached):
            return "unclear_refusal", False
        return ("refused_request", True) if client.last_status == 200 else ("service", False)
    if isinstance(error, UnicodeError) or client and client.last_status == 200:
        return "unusable_answer", True  # there was a reply, but it cannot be read or passed on
    return "adapter_error", False


def main() -> int:
    out, sys.stdout = sys.stdout.buffer, sys.stderr  # nothing else may reach stdout
    folder = RECORDS / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)

    def write(end: dict[str, Any]) -> str:
        text = json.dumps(redact(end))
        (folder / "end.json").write_text(text + "\n", encoding="utf-8")
        return text

    # Stays like this only if the process is killed.
    write({"stopped_by": "killed", "measured": False})
    client = player = None
    try:
        client = make_client(folder)
        player = Player(client, sys.stdin, out)
        client.ledger.reserve(client.run, MAX_REQUESTS)  # refuses if the day's rest is too small
        player.play()
    except Exception as error:
        reason, measured = why(error, client, player)
        end = {"stopped_by": reason, "measured": measured,
               "detail": f"{type(error).__name__}: {error}", "record": folder.name}
        if player:
            end |= {**player.counts, "model": client.model,
                    "http_requests": client.calls, "tokens": client.total_tokens}
        print(write(end), file=sys.stderr, flush=True)
        if player:
            client.ledger.release(client.run)
        return 0 if reason == "environment" else 1
    raise AssertionError("unreachable")


if __name__ == "__main__":
    sys.exit(main())
