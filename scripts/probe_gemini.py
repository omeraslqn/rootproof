"""Stage 0 probe: the first real Gemini calls, with neutral synthetic prompts.

    .venv/bin/python scripts/probe_gemini.py
    .venv/bin/python scripts/probe_gemini.py --native

Makes one model-list request and 5 generation calls. With --native it instead
makes one generation call to Gemini's own API, whose usage block reports
thinking tokens separately (the OpenAI-compatible one does not). A hard budget of 8
generation calls covers all runs together, counted from the raw log. Nothing is
retried and the first 429 ends the run. No traces are sent anywhere.
Exit codes: 0 done, 1 failed, 2 no key, 3 quota exceeded.
"""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from llm import LLMClient, LLMError, QuotaExceeded  # noqa: E402
from llm.client import GEMINI_MODEL  # noqa: E402
from llm.secrets import add_secrets, redact  # noqa: E402

OUT = ROOT / "runs" / "stage0" / "gemini_probe"
RAW = OUT / "llm_raw.jsonl"
BUDGET = 8
MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"
PLAIN = "A train leaves at 14:35 and the trip takes 2 hours 50 minutes. When does it arrive? One sentence."
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_temperature",
            "description": "Return the current temperature of a city in Celsius.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    }
]


def main():
    env = dotenv_values(ROOT / ".env")
    key = env.get("GEMINI_API_KEY")
    if not key:
        print("GEMINI_API_KEY is missing in .env")
        return 2
    add_secrets(key, env.get("FI_API_KEY"), env.get("FI_SECRET_KEY"))
    OUT.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    result = {"started_at": stamp, "model": GEMINI_MODEL, "calls": []}
    try:
        if "--native" in sys.argv[1:]:
            native(key, result)
        else:
            result["models"] = list_models(key)
            if not result["models"]["wanted_available"]:
                raise LLMError(f"{GEMINI_MODEL} is not available to this key")
            probe(key, result)
        code = 0
    except QuotaExceeded as exc:
        result.update(error=str(exc), quota_ids=exc.quota_ids, retry_after_s=exc.retry_after_s)
        code = 3
    except (LLMError, requests.RequestException) as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        code = 1

    path = OUT / f"probe_{stamp}.json"
    path.write_text(json.dumps(redact(result), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"exit {code}: {path}")
    if "error" in result:
        print(redact(result["error"]))
    return code


def list_models(key):
    session = requests.Session()
    session.trust_env = False
    response = session.get(
        MODELS_URL,
        params={"pageSize": 1000},
        headers={"x-goog-api-key": key},
        timeout=60,
        allow_redirects=False,
    )
    if response.status_code != 200:
        raise LLMError(f"model list: HTTP {response.status_code}: {response.text[:1000]}")
    body = response.json()
    wanted = [m for m in body["models"] if m["name"] == f"models/{GEMINI_MODEL}"]
    return {
        "status": 200,
        "count": len(body["models"]),
        "more_pages": "nextPageToken" in body,
        "wanted_available": bool(wanted),
        "wanted": wanted,
        "names": [m["name"] for m in body["models"]],
        "headers": safe_headers(response),
    }


def calls_used():
    used = len(RAW.read_text(encoding="utf-8").splitlines()) if RAW.exists() else 0
    if used >= BUDGET:
        raise LLMError(f"budget of {BUDGET} generation calls is used up")
    return used


def native(key, result):
    used = calls_used()
    body = {
        "contents": [{"role": "user", "parts": [{"text": PLAIN}]}],
        "generationConfig": {"thinkingConfig": {"thinkingLevel": "medium"}},
    }
    session = requests.Session()
    session.trust_env = False
    started = time.monotonic()
    response = session.post(
        f"{MODELS_URL}/{GEMINI_MODEL}:generateContent",
        json=body,
        headers={"x-goog-api-key": key},
        timeout=120,
        allow_redirects=False,
    )
    record = redact(
        {
            "label": "native_medium",
            "raw_line": used + 1,
            "status": response.status_code,
            "duration_s": round(time.monotonic() - started, 3),
            "headers": safe_headers(response),
            "request": body,
            "response": response.text,
        }
    )
    with RAW.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    result["calls"].append(record)
    if response.status_code == 429:
        raise QuotaExceeded(f"HTTP 429: {record['response']}")
    if response.status_code != 200:
        raise LLMError(f"HTTP {response.status_code}: {record['response'][:1000]}")


def probe(key, result):
    def chat(label, messages, effort="medium", tools=None, expect_error=False):
        used = calls_used()
        client = LLMClient(
            api_key=key, log_path=RAW, reasoning_effort=effort, max_transient_retries=0
        )
        entry = {"label": label, "raw_line": used + 1, "reasoning_effort": effort}
        result["calls"].append(entry)

        def keep_headers(response, *args, **kwargs):
            entry.update(status=response.status_code, headers=safe_headers(response))

        client._session.hooks["response"].append(keep_headers)
        reply = None
        try:
            reply = client.chat(messages, tools)
            entry.update(
                finish_reason=reply.finish_reason,
                text=reply.text,
                tool_calls=[vars(call) for call in reply.tool_calls],
            )
        except LLMError as exc:
            entry["error"] = str(exc)
            if isinstance(exc, QuotaExceeded) or not expect_error:
                raise
        finally:
            line = json.loads(RAW.read_text(encoding="utf-8").splitlines()[-1])
            entry["duration_s"] = line["duration_s"]
            if isinstance(line["response"], dict):
                entry["usage"] = line["response"].get("usage")
        return reply

    plain = [{"role": "user", "content": PLAIN}]
    chat("plain_medium", plain)
    chat("plain_model_default", plain, effort=None)

    history = [{"role": "user", "content": "How warm is it in Lisbon right now? Use the tool."}]
    reply = chat("tool_call", history, tools=TOOLS)
    if [c.name for c in reply.tool_calls] != ["get_temperature"] or not reply.tool_calls[0].arguments:
        raise LLMError("the model did not make exactly one valid get_temperature call")
    call = reply.tool_calls[0]
    signature = "extra_content" in reply.message["tool_calls"][0]
    result["signature_on_tool_call"] = signature
    answer = {"role": "tool", "tool_call_id": call.id, "content": json.dumps({"celsius": 17})}
    chat("tool_result", history + [reply.message, answer], tools=TOOLS)

    if signature:
        stripped = json.loads(json.dumps(reply.message))
        for item in stripped["tool_calls"]:
            item.pop("extra_content", None)
        stripped.pop("extra_content", None)
        chat(
            "tool_result_without_signature",
            history + [stripped, answer],
            tools=TOOLS,
            expect_error=True,
        )


def safe_headers(response):
    return {k: v for k, v in response.headers.items() if k.lower() != "set-cookie"}


if __name__ == "__main__":
    sys.exit(main())
