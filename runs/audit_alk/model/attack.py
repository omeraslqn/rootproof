"""Fake model service against alk_env/gemini_agent.py, in this process, with a jumping clock.
No request, no key, own counter. Each line: what happened -> what the adapter wrote."""
import importlib.util, io, itertools, json, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "alk_env"), str(ROOT / "src"), str(ROOT / "alk_env/tests")]
import requests
from runner.quota import QuotaLedger, DAILY_STOP
from toolbox import tool_definitions
KEY = "invented-key-0123456789"
TASK = {"type": "task", "instructions": "I", "case": {}, "tools": tool_definitions(), "limits": {}}
RES = {"type": "result", "result": {}, "actions_left": 9}
def says(*calls, text=None):
    m = {"role": "assistant", "content": text}
    if calls: m["tool_calls"] = [{"id": f"c{i}", "type": "function", "function": f} for i, f in enumerate(calls)]
    return 200, {"choices": [{"message": m, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 15}}
CALL = {"name": "read_state", "arguments": '{"path": "/projects"}'}
OK, R400, Q, S503 = says(CALL), (400, {"error": {"message": "bad"}}), (429, {"error": {"message": "quota"}}), (503, {})
def run(answers, results=None, used=0, took=0.0, ledger=None):
    spec = importlib.util.spec_from_file_location("ga", Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "alk_env/gemini_agent.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    tmp = Path(tempfile.mkdtemp()); now = [1000.0]
    m.time = NS(monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + max(s, 0)))
    m.RECORDS, m.LEDGER = tmp / "rec", tmp / "q.jsonl"
    m._environment = lambda: (__import__("llm.secrets", fromlist=["x"]).add_secrets(KEY), {"GEMINI_API_KEY": KEY})[1]
    m.QuotaLedger = lambda p: QuotaLedger(p, clock=lambda: now[0])
    if used: m.QuotaLedger(m.LEDGER).set_console_count(used, "t")
    sent = []; it = iter(answers)
    class S:
        def post(self, url, json, timeout=None, **_):
            sent.append(url); a = next(it); now[0] += took
            if isinstance(a, Exception): raise a
            st, b = a
            def body():
                if isinstance(b, str): raise ValueError
                return b
            return NS(status_code=st, json=body, text=str(b))
    orig = m.make_client
    def make(f):
        c = orig(f); c._session = S(); return c
    m.make_client = make
    out = io.BytesIO(); keep = sys.stdin, sys.stdout, sys.stderr
    sys.stdin = io.StringIO("".join(json.dumps(x) + "\n" for x in [TASK, *(results or [RES] * 80)])); sys.stdout = NS(buffer=out); sys.stderr = io.StringIO()
    try: code = m.main()
    finally:
        err = sys.stderr.getvalue(); sys.stdin, sys.stdout, sys.stderr = keep
    folder = next((tmp / "rec").iterdir()); end = json.loads((folder / "end.json").read_text())
    l = m.QuotaLedger(m.LEDGER)
    leak = any(KEY in p.read_text() for p in tmp.rglob("*") if p.is_file()) or KEY in err or KEY.encode() in out.getvalue()
    return NS(end=end, n=len(sent), lines=out.getvalue().count(b"\n"), used=l.used_today(), held=l.reserved(), leak=leak, t=now[0] - 1000, urls=set(sent))
rep = itertools.repeat
def show(name, want, r):
    e = r.end; good = e["measured"] is want
    print(f"{'ok  ' if good else 'BAD '} {name}: {e['stopped_by']}, measured {e['measured']}; {e.get('detail','')[:95]!r}; http {r.n}, replies {e.get('replies')}, counter {r.used}, held {r.held}, {r.t:.0f} s{', KEY LEAK' if r.leak else ''}")
E400s = lambda *x: itertools.chain([OK, R400], x)
print("-- service, quota or clock: must not be measured")
show("429 at once", False, run(rep(Q)))
show("503 for ever", False, run(rep(S503)))
show("timeouts of 120 s", False, run(rep(requests.Timeout("t")), took=120))
show("401 for everything", False, run(rep((401, {"error": {"message": "key"}}))))
show("400, then the harmless request gets 429", False, run(E400s(*[Q] * 3)))
show("400, then the harmless request gets 503 for ever", False, run(itertools.chain([OK, R400], rep(S503))))
show("400, then the harmless request times out", False, run(itertools.chain([OK, R400], rep(requests.ConnectionError("x")))))
show("400 as request 35, no harmless request possible", False, run(itertools.chain([OK] * 34, rep(R400))))
show("200 with a web page instead of JSON", False, run(itertools.chain([OK], rep((200, "<html>busy</html>")))))
show("cap reached, 20 of 35 were 503", False, run(itertools.chain(*[[S503, S503, S503, S503, OK]] * 9)))
show("cap reached after 33 replies and 2 x 503", True, run(itertools.chain([S503, S503], rep(OK))))
show("cap while repeating request 35, 34 replies", True, run(itertools.chain([OK] * 34, rep(S503))))
show("cap while repeating, 24 replies, 11 x 503", False, run(itertools.chain([S503, S503, OK] * 5, [OK] * 19, rep(S503))))
show("cap while repeating, 25 replies", True, run(itertools.chain([S503, S503, OK] * 4, [OK] * 21, rep(S503))))
show("only slow answers (60 s each), no failure", False, run(rep(OK), took=60))
print("-- the model: must be measured")
show("400, harmless request accepted", True, run(E400s(says(text="hi"))))
show("35 good replies, no end", True, run(rep(OK)))
show("message is null", True, run([OK, (200, {"choices": [{"message": None}]})]))
show("call without a name", True, run([OK, says({"arguments": "{}"})]))
show("call with function null", True, run([OK, (200, {"choices": [{"message": {"role": "assistant", "tool_calls": [{"id": "a", "function": None}]}}]})]))
show("arguments sent as an object, not text", True, run([OK, says({"name": "read_state", "arguments": {"path": "/x"}})]))
show("arguments nested 100,000 deep", True, run([OK, says({"name": "x", "arguments": '{"a":' * 100000 + "1" + "}" * 100000})]))
show("half a character in the text", True, run([OK, says(text="bad \ud800 text"), *[OK] * 40]))
show("half a character in the arguments", True, run([OK, says({"name": "read_state", "arguments": '{"path": "\\ud800"}'}), *[OK] * 40]))
show("content is a list", True, run([OK, says(text=[{"type": "text", "text": "x"}])]))
show("empty answer for ever", True, run(rep(says())))
show("conversation too long", True, run(rep(OK), results=[{**RES, "result": "x" * 700_000}] * 40))
print("-- counter")
r = run(rep(OK), used=DAILY_STOP - 36); print("  start with 444 used:", r.end["stopped_by"], "counter", r.used)
r = run(rep(OK), used=DAILY_STOP - 35); print("  start with 445 used:", r.end["stopped_by"], "requests", r.n, r.end["detail"][:90])
print("  addresses:", run([OK, Q]).urls)
r = run(itertools.chain([OK] * 33, rep(R400))); print("  400 as request 34, control as 35: http", r.n, r.end["stopped_by"], r.end["measured"])
r = run([OK] , results=[{"type": "end"}]); print("  normal end:", r.end["stopped_by"], r.end["measured"], "held", r.held)
r = run([(400, {"error": {"message": "key invented-key-0123456789 is bad"}})] * 9); print("  service repeats the key:", r.end["detail"], "leak", r.leak)
