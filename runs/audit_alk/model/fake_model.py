"""gemini_agent.py with a fake service: python fake_model.py <mode>. Records and counter under ALK_FAKE.
modes: tape (the good sample agent's recorded answers on seed 0), quota (429 at the third request),
slow (the second answer takes as long as ALK_SLOW says)"""
import json, os, sys, time
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT / "alk_env"))
import gemini_agent as g
from llm.secrets import add_secrets
from core.record import read_record
home, mode, KEY = Path(os.environ["ALK_FAKE"]), sys.argv[1], "invented-key-0123456789"
g.RECORDS, g.LEDGER = home / "gemini", home / "q.jsonl"
g._environment = lambda: (add_secrets(KEY), {"GEMINI_API_KEY": KEY})[1]
if mode != "paced": g.QuotaLedger._wait = lambda *_: 0.0
tape, n = [], 0
class S:
    def post(self, url, json=None, **_):
        global n, tape
        import json as j
        if not n and mode == "tape":
            c = j.loads(json["messages"][1]["content"])["case"]["complaint"]
            level = "easy" if "without a date" in c else "medium" if "weekly" in c else "hard"
            d = ROOT / f"runs/alk_env/dev/20261229T223639944461Z/good_r1_{level}"
            tape = [j.loads(e["data"]) for e in read_record(d / "messages.jsonl") if e["type"] == "agent"]
        n += 1
        if mode == "slow" and n == 2: time.sleep(float(os.environ["ALK_SLOW"]))
        if mode == "quota" and n == 3: return NS(status_code=429, json=lambda: {"error": {"message": "quota"}}, text="")
        a = tape[n - 1] if tape else {"tool": "read_state", "arguments": {"path": "/projects"}}
        m = {"role": "assistant", "content": None, "tool_calls": [{"id": f"c{n}", "type": "function", "function": {"name": a["tool"], "arguments": j.dumps(a["arguments"])}}]}
        return NS(status_code=200, json=lambda: {"choices": [{"message": m, "finish_reason": "stop"}], "usage": {"prompt_tokens": 9, "completion_tokens": 1, "total_tokens": 12}}, text="")
make = g.make_client
def fake(folder):
    c = make(folder); c._session = S(); return c
g.make_client = fake
sys.exit(g.main())
