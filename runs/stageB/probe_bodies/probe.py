"""Does the model fill `body`? Two live requests with the same messages. A diagnosis of
the request format, not a result: nothing is scored and no verdict is printed.

    PYTHONPATH=src .venv/bin/python runs/stageB/probe_bodies/probe.py

old:      the recorded K3 request as it was: "required", open body schema
present:  the same messages with the present tool choice and the present schema
At most 4 HTTP requests: 2 calls with at most 2 attempts. Stops at the first failure.
"""

import json
import sys
from pathlib import Path

import runner.llm
from arms.common import TOOL_CHOICE, only
from llm import LLMError
from llm.client import GEMINI_MODEL
from runner.__main__ import LEDGER, _environment
from runner.llm import CountingClient
from runner.quota import DailyLimit, QuotaLedger
from toolbox import tool_definitions

runner.llm.MAX_ATTEMPTS = 2
HERE = Path(__file__).parent
(SOURCE,) = (HERE.parents[1] / "stage4" / "main").glob("k3_case-wkdu_r1_*/llm.jsonl")


def bodies(value):
    """(method, path, names of the filled fields) of every API action."""
    if isinstance(value, dict):
        if value.get("kind") == "API" and isinstance(value.get("call"), dict):
            call = value["call"]
            yield call.get("method"), call.get("path"), sorted(call.get("body") or {})
        for item in value.values():
            yield from bodies(item)
    elif isinstance(value, list):
        for item in value:
            yield from bodies(item)


def main():
    old = json.loads(SOURCE.read_text(encoding="utf-8").splitlines()[0])["request"]
    assert old["model"] == GEMINI_MODEL and old["tool_choice"] == "required"
    log, ledger = HERE / "llm.jsonl", QuotaLedger(LEDGER)
    if log.exists():
        sys.exit("refused: the probe was made already")
    key = _environment()["GEMINI_API_KEY"]
    print("source:", SOURCE.parent.name, "| used today before:", ledger.used_today())
    ledger.reserve("probe_bodies", 4)
    try:
        for name, tools, choice in (
                ("old", old["tools"], old["tool_choice"]),
                ("present", only(tool_definitions(), "propose_verdict"), TOOL_CHOICE)):
            client = CountingClient("gemini", api_key=key, log_path=log, ledger=ledger,
                                    run="probe_bodies", cap=1)
            try:
                reply = client.chat(old["messages"], tools, tool_choice=choice)
            except (LLMError, DailyLimit) as error:
                print(f"{name}: stopped after {client.calls} HTTP requests: {error}")
                return 1
            print(f"{name}: tool_choice={choice}, {client.calls} HTTP requests, "
                  f"{len(reply.tool_calls)} tool calls")
            for call in reply.tool_calls:
                found = list(bodies(call.arguments))
                print("   API actions:", found or "none, so this says nothing about bodies")
    finally:
        ledger.release("probe_bodies")
        print("used today after:", ledger.used_today())
    return 0


if __name__ == "__main__":
    sys.exit(main())
