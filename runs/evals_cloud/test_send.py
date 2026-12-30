"""Try both send commands with a fake server and fake keys. No connection, no .env."""
import contextlib
import io
import json
import tempfile
from pathlib import Path

import dotenv
import requests

import cloud_eval as ce

K1, K2 = "FAKEKEY1" + "a" * 32, "FAKEKEY2" + "b" * 32
KEYS = {"FI_API_KEY": K1, "FI_SECRET_KEY": K2}
SERVER_TEXT = "SERVERTEXT"  # in many bad answers; must never be printed or land in a derived field
dotenv.dotenv_values = lambda path: KEYS
folder = Path(tempfile.mkdtemp())
sent, count = [], 0


def body(entry, **top):
    return json.dumps({"status": True, "result": [{"evaluations": [entry]}], **top})


def entry(output="Passed", **more):
    return {"name": "groundedness", "output": output, "reason": f"{SERVER_TEXT} {K1}", **more}


class Reply:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status


def run(replies, rest=False, cost=None, results=None):
    """(how it ended, calls made, results file)"""
    global count
    count += 1
    ce.RESULTS = results or folder / f"{count}.jsonl"
    queue, before = iter(replies), len(sent)

    def post(self, url, **kw):
        sent.append((url, kw))
        reply = next(queue)
        if isinstance(reply, Exception):
            raise reply
        return reply

    requests.Session.post = post
    screen = io.StringIO()
    try:
        with contextlib.redirect_stdout(screen), contextlib.redirect_stderr(screen):
            ce.send(rest, cost)
        end = "finished"
    except SystemExit as stop:
        end = str(stop.code)
    for word in ("FAKEKEY", "aaaa", "bbbb", SERVER_TEXT):
        assert word not in end + screen.getvalue(), "no key and no server text on the screen"
    if ce.RESULTS.exists():
        saved = ce.RESULTS.read_text()
        assert not any(part in saved for part in ("FAKEKEY", "aaaa", "bbbb")), "no part of a key is recorded"
        derived = [r for r in ce.read_jsonl(ce.RESULTS) if r["event"] != "raw"]
        assert SERVER_TEXT not in json.dumps(derived), "server text only in the raw answer"
    return end, len(sent) - before, ce.RESULTS


def show(name, end, calls):
    print(f"{name}: {calls} call(s), {end}")


GOOD, FAILED = Reply(body(entry())), Reply(body(entry("Failed")))
MANY = [GOOD] * 40

# Every bad answer, as call 1 and again in the middle of the rest: one call, raw answer saved.
missing = entry()
del missing["output"]
bad = {
    "output null": body(entry(None)), "output missing": body(missing), "output 'error'": body(entry("error")),
    "output true": body(entry(True)), "output list": body(entry(["Passed"])), "output 'passed'": body(entry("passed")),
    "failure true": body(entry(failure=True)), "status false": body(entry(), status=False),
    "status null": body(entry(), status=None),
    "entry error": body(entry(error="x")), "not_graded": body(entry(None, status="not_graded", error_code="c")),
    "skipped step": body(entry(skipped_step="not_attached_to_span")),
    "evaluation null": body(None), "evaluation text": body("Passed"), "evaluation list": body(["Passed"]),
    "evaluations empty": json.dumps({"result": [{"evaluations": []}]}),
    "evaluations null": json.dumps({"result": [{"evaluations": None}]}),
    "evaluations missing": json.dumps({"result": [{}]}), "result null": json.dumps({"result": None}),
    "result object": json.dumps({"result": {}}),
    "body null": "null", "body list": "[]", "body text": '"Passed"', "body number": "7",
    "not JSON": "<html>busy</html>", "empty body": "", "deep nesting": "[" * 200000,
}
for field in ("error", "error_code", "failure", "skipped_step", "status", "output", "cost"):
    bad[f"keys in {field}"] = body(entry(**{"output": None, field: f"{SERVER_TEXT} {K1} {K2}"}))
    for shift in (60, 80, 99):  # the old cut at 100 characters fell inside the key
        bad[f"key across character 100 in {field}, from {shift}"] = body(
            entry(**{"output": None, field: (SERVER_TEXT + "." * 100)[:shift] + K1 + K2}))
bad["keys in the top status"] = body(entry(), status=f"{SERVER_TEXT} {K1} {K2}")
bad["keys in non-JSON"] = f"{SERVER_TEXT} {K1} {K2} " * 5
bad["half a Unicode pair in error"] = body(entry(error="\ud800"))
cases = {name: Reply(text) for name, text in bad.items()}
cases["keys in an HTTP 401"] = Reply(f"{SERVER_TEXT} {K1} {K2}", 401)
cases["keys in a time-out"] = requests.Timeout(f"{SERVER_TEXT} {K1} {K2}")
cases["keys in another exception"] = ValueError(f"{SERVER_TEXT} {K1} {K2}")
cases |= {f"HTTP {code}": Reply(body(entry()), code) for code in (302, 400, 401, 402, 403, 409, 429, 500)}
cases |= {"time-out": requests.Timeout(), "connection error": requests.ConnectionError()}
for name, reply in cases.items():
    end, calls, file = run([reply] + MANY)
    show(name, end, calls)
    assert calls == 1 and end.startswith("stopped at"), name
    rows = ce.read_jsonl(file)
    if isinstance(reply, Reply):
        raw = [r for r in rows if r["event"] == "raw"]
        assert [r["body"] for r in raw] == [reply.text.replace(K1, "[key]").replace(K2, "[key]")], name
    end, calls, _ = run(MANY, rest=True, cost=0.001, results=file)
    assert calls == 0, "the rest must wait for a graded call 1"
    _, _, file = run([GOOD])
    end, calls, _ = run([FAILED, reply] + MANY, rest=True, cost=0.001, results=file)
    assert calls == 2 and end.startswith("stopped at"), name
print("each case above also stopped the rest at once when it came as call 3\n")

# Amounts
end, calls, file = run(MANY)
show("call 1 graded, no cost in the answer", end, calls)
assert calls == 1
assert sent[-1][0] == ce.URL and sent[-1][1]["allow_redirects"] is False
assert sent[-1][1]["json"] == ce.read_jsonl(ce.PAYLOAD)[0]["body"]
start = file.read_text()
for cost, expected in ((None, 0), (0, 0), (-1, 0), (float("nan"), 0), (float("inf"), 0), (0.04, 0), (0.0313, 0),
                       (0.03125, 15), (0.001, 15)):
    copy = folder / f"typed_{cost}.jsonl"
    copy.write_text(start)
    end, calls, _ = run(MANY, rest=True, cost=cost, results=copy)
    show(f"rest, person types {cost}", end, calls)
    assert calls == expected
for cost, typed, expected in ((0.001, None, 15), (0.05, None, 0), (0.05, 0.001, 0), (0, None, 0), ("0.001", None, 0)):
    _, _, file = run([Reply(body(entry(cost=cost)))])
    end, calls, _ = run(MANY, rest=True, cost=typed, results=file)
    show(f"rest, answer says cost {cost!r}, person types {typed}", end, calls)
    assert calls == expected
_, _, file = run([Reply(body(entry(cost=0.001)))])
end, calls, _ = run([Reply(body(entry(cost=0.3)))] * 40, rest=True, results=file)
show("rest, later answers cost 0.3 each", end, calls)
assert calls == 1

_, _, file = run([Reply(body(entry(cost=0.001)))])
end, calls, _ = run([Reply(body(entry(cost=0.002 * 2 ** i))) for i in range(15)], rest=True, results=file)
spent = sum(r["cost"] for r in ce.read_jsonl(file) if r["event"] == "answer")
show(f"rest, the cost doubles each time (0.512 before the fix), ${spent:.3f} spent", end, calls)
assert spent <= ce.MAX_USD and calls < 9
_, _, file = run([GOOD])
end, calls, _ = run([GOOD, Reply(body(entry(cost=0.04)))] + MANY, rest=True, cost=0.03, results=file)
show("rest, typed 0.03, a later answer says 0.04", end, calls)
assert calls == 2
_, _, file = run([Reply(body(entry(cost=10 ** 400)))])
end, calls, _ = run(MANY, rest=True, results=file)
show("rest, answer says a cost of 401 digits", end, calls)
assert calls == 0

# Line separators that are not a new line
odd = Reply(json.dumps({"status": True, "result": [{"evaluations": [entry(reason="a\u2028b\u2029c\u0085d")]}]},
                       ensure_ascii=False))
_, _, file = run([odd])
end, calls, _ = run([odd] * 15, rest=True, cost=0.001, results=file)
show("U+2028, U+2029 and U+0085 raw in every answer", end, calls)
assert calls == 15 and end == "finished"

# Order, repeats, hard limit
end, calls, _ = run(MANY, rest=True, cost=0.001)
show("rest before call 1", end, calls)
assert calls == 0
_, _, file = run([GOOD])
end, calls, _ = run(MANY, results=file)
show("call 1 a second time", end, calls)
assert calls == 0
full = folder / "full.jsonl"
full.write_text('{"event":"sent","run":"x"}\n' * ce.MAX_CALLS)
end, calls, _ = run(MANY, results=full)
show("60 calls already made", end, calls)
assert calls == 0
print("\nall assertions hold; nothing was sent")
