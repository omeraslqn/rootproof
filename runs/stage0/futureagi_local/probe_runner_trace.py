"""Probe, not a result: the runner's real trace path with a scripted model.

No Gemini call and no use of the real quota ledger. Traces go to their own
project so they never mix with real runs. Usage: probe_runner_trace.py up|down|hang
"""
import json, logging, socket, sys, threading, time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import runner.batch as batch
from llm.secrets import add_secrets
from llm.tracing import TraceTarget, trace_target
from runner import Arm, QuotaLedger, run_batch
from runner.__main__ import _environment, all_worlds
from runner.llm import CountingClient
from test_runner import CASE, MODEL, PROPOSAL, FakeGate

batch.PROJECT = "eksik-sart-trace-probe"
PLANTED = "planted-fake-secret-0123456789"
mode = sys.argv[1]
env = _environment()
add_secrets(PLANTED)
real = trace_target(env)
target = real
if mode != "up":
    sock = socket.create_server(("127.0.0.1", 0))
    url = f"http://127.0.0.1:{sock.getsockname()[1]}"
    if mode == "down":
        sock.close()  # refused; "hang" keeps it open and never answers
    target = TraceTarget("local", url, url, real.api_key, real.secret_key)

page = all_worlds()[CASE].case.open_page[0] if hasattr(all_worlds()[CASE], "case") else None
CALL = {"id": "c1", "type": "function", "function": {
    "name": "read_state", "arguments": json.dumps({"path": "/api/v1/projects"})}}
replies = [{"role": "assistant", "content": f"echo {PLANTED}", "tool_calls": [CALL]},
           {"role": "assistant", "content": "done"}]


class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        data = json.dumps({"choices": [{"message": replies.pop(0), "finish_reason": "stop"}],
                           "usage": {"prompt_tokens": 10, "completion_tokens": 5,
                                     "total_tokens": 18}}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


model = ThreadingHTTPServer(("127.0.0.1", 0), Model)
threading.Thread(target=model.serve_forever, daemon=True).start()
model_url = f"http://127.0.0.1:{model.server_port}/v1"
logs = []
handler = logging.Handler()
handler.emit = lambda r: logs.append(f"{r.name}: {r.getMessage()[:200]}")
logging.getLogger().addHandler(handler)
marks = {}


def arm(case, tools, llm):
    marks["arm_start"] = time.monotonic()
    messages = [{"role": "user", "content": f"synthetic {PLANTED}"}]
    reply = llm.chat(messages, llm.tool_definitions)
    out = llm.run_tool(reply.tool_calls[0])
    llm.chat([*messages, reply.message, {"role": "tool", "tool_call_id": "c1", "content": out}],
             llm.tool_definitions)
    tools.propose_verdict(PROPOSAL)
    marks["arm_end"] = time.monotonic()


stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = Path(__file__).parent / f"probe_runner_{mode}_{stamp}"
ledger = QuotaLedger(out / "fake_quota.jsonl")
settings = batch.Settings(
    out, lambda lab, record: FakeGate(True),
    lambda run, cap, log: CountingClient("local", base_url=model_url, log_path=log, ledger=ledger,
                                         run=run, cap=cap), ledger, target, MODEL, print)
check = batch.check_trace


def timed(*args, **kwargs):
    marks["check_start"] = time.monotonic()
    try:
        return check(*args, **kwargs)
    finally:
        marks["check_end"] = time.monotonic()


batch.check_trace = timed
run_batch({"k4": Arm("k4", arm, {}, "probe")}, {CASE: all_worlds()[CASE]}, 1, settings)
(run,) = batch.attempts(out)[batch.Slot("k4", CASE, 1)]
folder, end = run["folder"], run["end"]
summary = {
    "probe": "scripted model, real runner code, mode " + mode, "run": folder.name,
    "status": end["status"], "reason": end["reason"], "trace": end["trace"],
    "span_file_lines": len((folder / "spans.jsonl").read_text().splitlines()),
    "trace_checks": [json.loads(x) for x in (folder / "trace_checks.jsonl").read_text().splitlines()],
    "seconds_arm": round(marks["arm_end"] - marks["arm_start"], 2),
    "seconds_flush_and_records_after_arm": round(marks["check_start"] - marks["arm_end"], 2),
    "seconds_read_back": round(marks["check_end"] - marks["check_start"], 2),
    "log_records": logs[:8], "log_record_count": len(logs)}
files = "".join(p.read_text() for p in folder.iterdir())
known = [PLANTED, *(env[k] for k in ("FI_API_KEY", "FI_SECRET_KEY", "GEMINI_API_KEY") if k in env)]
summary["any_key_in_run_files"] = any(k in files for k in known)
if mode == "up":
    raw = requests.get(f"{real.api_url}/tracer/trace/{end['trace']['trace_id']}/",
                       headers=real.headers, timeout=30).text
    summary["unredacted_server_answer"] = {
        "bytes": len(raw), "any_key_in_it": any(k in raw for k in known),
        "has_placeholder": "[REDACTED]" in raw, "run_folder_name_in_it": folder.name in raw,
        "span_names": sorted(n for n in ("run-k4", "llm-01", "llm-02", "tool-read_state")
                             if f'"{n}"' in raw)}
(out / "summary.json").write_text(json.dumps(summary, indent=1))
print(json.dumps(summary, indent=1))
