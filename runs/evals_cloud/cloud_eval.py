"""Future AGI cloud evaluation of the agent's explanations (see PLAN.md).

  python cloud_eval.py                    dry run: writes payload.jsonl, no connection, no .env
  python cloud_eval.py --send-first       sends item 1 of the reviewed payload.jsonl, then stops
  python cloud_eval.py --send-rest [--first-call-cost USD]
                                          sends the others, only if the cost of call 1 allows it
"""
import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs/stageB/main"
TRACES = ROOT / "runs/stageB/main_scores/traces"
PAYLOAD = HERE / "payload.jsonl"
PAYLOAD_HASH = HERE / "payload.sha256"
RESULTS = HERE / "results.jsonl"

URL = "https://api.futureagi.com/sdk/api/v1/new-eval/"
TEMPLATE = "groundedness"
MODEL = "turing_flash"
NAME = "rootproof_explanation_grounded"
MAX_CALLS = 60  # over all runs of this script, counted from results.jsonl
MAX_USD = 0.50  # for all calls together, projected from the cost of call 1
TIMEOUT_S = 300


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().split("\n") if line] if path.exists() else []


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def verdict_calls(llm):
    """(messages the model saw, tool call) for every propose_verdict call."""
    found = []
    for row in llm:
        response = row["response"]
        if not (isinstance(response, dict) and response.get("choices")):
            continue
        for call in response["choices"][0]["message"].get("tool_calls") or []:
            if call["function"]["name"] == "propose_verdict":
                found.append((row["request"]["messages"], json.loads(call["function"]["arguments"])))
    return found


def verdict_spans(run):
    def walk(nodes):
        for node in nodes:
            yield node["observation_span"]
            yield from walk(node.get("children") or [])

    trace = json.loads((TRACES / f"{run}.json").read_text())["result"]
    spans = [s for s in walk(trace["observation_spans"]) if s["name"] == "tool-propose_verdict"]
    return sorted(spans, key=lambda s: s["start_time"])


def state_reads(llm, before):
    """Every read_state answer as first shown to the model, before the request `before`."""
    paths, answers = {}, {}
    for row in llm:
        for message in row["request"]["messages"]:
            for call in message.get("tool_calls") or []:
                if call["function"]["name"] == "read_state":
                    paths[call["id"]] = json.loads(call["function"]["arguments"]).get("path")
            if message["role"] == "tool" and message["tool_call_id"] in paths:
                answers.setdefault(message["tool_call_id"], json.loads(message["content"]))
        if row["request"]["messages"] == before:
            break
    return [{"read": paths[i], "status": a.get("status"), "body": a.get("body")} for i, a in answers.items()]


def measurements(events, last_seq):
    """What the experiments did and what the server answered. The model's own words
    (hypotheses, predictions, the check's description) and the gate's are left out."""
    rows, check = [], {}
    for event in events:
        if event["seq"] >= last_seq:
            break
        if event["type"] == "prediction":
            check = event["data"].get("check") or {}
        if event["type"] == "experiment":
            result = event["data"]["result"]
            if not result["check_responses"]:
                continue  # nothing was measured
            rows.append({
                "experiment": result["experiment_id"],
                "changes_made_first": result["actions"],
                "check_steps": check.get("steps"),
                "symptom_counts_as_present_when": check.get("present_when"),
                "symptom_present": result["symptom_present"],
                "check_responses": result["check_responses"],
                "other_reads": result["reads"],
            })
    return rows


def build():
    """One item per run: the last definite verdict the agent proposed."""
    items = []
    for folder in sorted(RUNS.glob("k4_*")):
        run = folder.name
        events = read_jsonl(folder / "events.jsonl")
        proposals = [e for e in events if e["type"] == "proposal"]
        definite = [i for i, e in enumerate(proposals)
                    if (e["data"].get("proposal") or {}).get("verdict") not in (None, "NOT_PROVEN")]
        if not definite:
            continue
        number = definite[-1]
        event = proposals[number]
        proposal = event["data"]["proposal"]
        llm = read_jsonl(folder / "llm.jsonl")
        calls, spans = verdict_calls(llm), verdict_spans(run)
        assert len(calls) == len(spans) == len(proposals), run
        messages, arguments = calls[number]
        span = spans[number]
        sent = json.loads(span["span_attributes"]["gen_ai.tool.call.arguments"])
        assert arguments["chosen_id"] == sent["chosen_id"] == proposal["chosen_id"], run
        statement = next(h["statement"] for h in proposal["hypotheses"] if h["id"] == proposal["chosen_id"])
        facts = messages[1]["content"]
        context = "\n".join(
            [facts, "\n# Reads of the untouched installation"]
            + [compact(r) for r in state_reads(llm, messages)]
            + ["\n# Experiments, each on a fresh copy"]
            + [compact(m) for m in measurements(events, event["seq"])])
        body = {
            "eval_name": TEMPLATE,
            "model": MODEL,
            "inputs": {"output": statement, "context": context},
            "span_id": span["id"],
            "trace_eval": True,
            "custom_eval_name": NAME,
        }
        key = hashlib.sha256(compact(body).encode()).hexdigest()
        items.append({"run": run, "proposal_seq": event["seq"], "idempotency_key": key, "body": body})
    return items


def dry_run():
    if RESULTS.exists():
        sys.exit("results.jsonl exists: the payload is frozen")
    items = build()
    assert len(items) <= MAX_CALLS
    text = "".join(compact(i) + "\n" for i in items)
    PAYLOAD.write_text(text)
    digest = hashlib.sha256(text.encode()).hexdigest()
    PAYLOAD_HASH.write_text(f"{digest}  payload.jsonl\n")
    for i in items:
        print(i["run"][:15], "seq", i["proposal_seq"], "span", i["body"]["span_id"],
              "context chars", len(i["body"]["inputs"]["context"]), "|", i["body"]["inputs"]["output"])
    print(f"DRY RUN, nothing sent. {len(items)} evaluations, {len(text.encode())} bytes, sha256 {digest}")


def interpret(status, text):
    """(problem, grade, cost). A problem of None means one explicit Passed or Failed."""
    if status != 200:
        return f"HTTP {status}", None, None
    try:
        answer = json.loads(text)
    except (ValueError, RecursionError):
        return "answer is not JSON", None, None
    try:
        entry = answer["result"][0]["evaluations"][0]
    except (KeyError, IndexError, TypeError):
        return "no evaluation in the answer", None, None
    if not isinstance(entry, dict):
        return "the evaluation is not an object", None, None
    cost = usd(entry.get("cost"))
    if answer.get("status", True) is not True:
        return "the answer's status is not true", None, cost
    for field in ("error", "error_code", "failure", "skipped_step", "status"):
        if entry.get(field):
            return f"the answer has {field}", None, cost  # never its text
    if entry.get("output") not in ("Passed", "Failed"):
        return "no Passed or Failed grade", None, cost
    return None, entry["output"], cost


def usd(value):
    """A known, positive amount, or None. Zero counts as not known yet."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return value if math.isfinite(value) and value > 0 else None
    except OverflowError:
        return None


def projected(rows, typed, left):
    """Spend so far plus `left` more calls at the largest cost known, or 0 if none is known.
    A call whose answer named no cost counts at that largest cost."""
    costs = [r["cost"] for r in rows if r["event"] == "answer" and r["cost"]]
    largest = max(costs + ([typed] if usd(typed) else []), default=0)
    unnamed = sum(r["event"] == "sent" for r in rows) - len(costs)
    return sum(costs) + (unnamed + left) * largest


def allow_rest(rows, items, typed):
    """Stop unless call 1 is graded, its cost is known and all calls fit in MAX_USD."""
    first = [r for r in rows if r["event"] == "answer" and r["run"] == items[0]["run"] and r["problem"] is None]
    if not first:
        sys.exit("call 1 has no grade yet: use --send-first")
    known = [c for c in (first[0]["cost"], usd(typed)) if c is not None]
    if not known:
        sys.exit("the cost of call 1 is not known: read it on the platform, then add --first-call-cost USD")
    graded = {r["run"] for r in rows if r["event"] == "answer" and r["problem"] is None}
    calls = sum(r["event"] == "sent" for r in rows) + sum(i["run"] not in graded for i in items)
    if max(known) * calls > MAX_USD:
        sys.exit(f"{calls} calls at ${max(known)} would cost more than ${MAX_USD:.2f}: not sent")
    return max(known)


def send(rest, typed_cost=None):
    import requests
    from dotenv import dotenv_values

    if hashlib.sha256(PAYLOAD.read_bytes()).hexdigest() != PAYLOAD_HASH.read_text().split()[0]:
        sys.exit("payload.jsonl is not the reviewed one")
    items, rows = read_jsonl(PAYLOAD), read_jsonl(RESULTS)
    done = {r["run"] for r in rows if r["event"] == "answer" and r["problem"] is None}
    if rest:
        cost_used = allow_rest(rows, items, typed_cost)
        todo = [i for i in items if i["run"] not in done]
    elif items[0]["run"] in done:
        sys.exit("call 1 is done: use --send-rest")
    else:
        todo = items[:1]

    env = dotenv_values(ROOT / ".env")
    keys = [env.get("FI_API_KEY"), env.get("FI_SECRET_KEY")]
    if not all(keys):
        sys.exit("FI_API_KEY and FI_SECRET_KEY are missing in .env")
    if (env.get("FI_BASE_URL") or "https://api.futureagi.com").strip().rstrip("/") != "https://api.futureagi.com":
        sys.exit(".env points to another server: its keys are not sent to the cloud")

    def record(row):
        with RESULTS.open("a") as out:
            out.write(compact({"at": datetime.now(timezone.utc).isoformat(), **row}) + "\n")

    def redact(text):
        for key in sorted(keys, key=len, reverse=True):
            text = text.replace(key, "[key]")
        return text

    if rest:
        record({"event": "rest_allowed", "first_call_cost": cost_used, "typed": typed_cost})
    session = requests.Session()
    session.trust_env = False  # no proxy, no .netrc
    for position, item in enumerate(todo):
        rows = read_jsonl(RESULTS)
        if sum(r["event"] == "sent" for r in rows) >= MAX_CALLS:
            sys.exit("hard limit of calls reached")
        if projected(rows, typed_cost, len(todo) - position) > MAX_USD:
            sys.exit(f"at the largest cost so far the remaining calls would pass ${MAX_USD:.2f}: stopped")
        record({"event": "sent", "run": item["run"]})
        try:
            response = session.post(
                URL, json=item["body"], timeout=TIMEOUT_S, allow_redirects=False,
                headers={"X-Api-Key": keys[0], "X-Secret-Key": keys[1],
                         "Idempotency-Key": item["idempotency_key"]})
            body = redact(response.text)  # whole keys, before anything else is done with the text
        except Exception as error:  # its message may hold a header or server text: only the type is kept
            why, grade, cost = type(error).__name__, None, None
        else:
            # Saved as it came, before anything is read out of it.
            record({"event": "raw", "run": item["run"], "status": response.status_code, "body": body})
            why, grade, cost = interpret(response.status_code, body)
        record({"event": "answer", "run": item["run"], "problem": why, "grade": grade, "cost": cost})
        if why:
            sys.exit(f"stopped at {item['run'][:15]}: {why} (see results.jsonl)")
        print(item["run"][:15], grade, "cost", cost if cost is not None else "not in the answer")
    if not rest:
        print("Stopped after call 1. Look at the trace and at the usage page before --send-rest.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--send-first", action="store_true")
    mode.add_argument("--send-rest", action="store_true")
    parser.add_argument("--first-call-cost", type=float, metavar="USD")
    options = parser.parse_args()
    if options.send_first or options.send_rest:
        send(options.send_rest, options.first_call_cost)
    else:
        dry_run()
