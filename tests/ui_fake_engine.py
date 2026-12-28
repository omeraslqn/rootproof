"""`ui.engine` with a model and a trace server on this computer. Used by test_ui.py.

The model repeats the recorded answers of a finished run. --fake says what goes wrong:
hang (the fourth answer never comes), 429 (the fourth request is refused), 503 (so is every request from the
fourth on, as overloaded), not-proven (the fourth answer reports that there is no proof), refused-first (another
recorded run: the gate refuses the first claim and accepts the second), refused-not-proven (the same, but the
last answer reports that there is no proof), no-key and leak (the engine refuses before the first step),
trace-closed (nobody listens for traces), trace-taken (spans are accepted,
but cannot be read back). UI_FAKE_DELAY lets every answer take that many seconds.
"""

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import llm.client
import runner.__main__
import runner.batch
import ui.engine
from runner.batch import ROOT

at = sys.argv.index("--fake")
MODE = sys.argv[at + 1]
del sys.argv[at:at + 2]
OUT = Path(sys.argv[sys.argv.index("--out") + 1])
SOURCE = next((ROOT / "runs" / "stageB" / "main").glob(f"k4_case-wmgo_{'r1' if MODE.startswith('refused') else 'r3'}*/llm.jsonl"))
ANSWERS = [json.loads(line)["response"] for line in SOURCE.read_text().splitlines()]
if MODE.endswith("not-proven"):
    call = ANSWERS[-1]["choices"][0]["message"]["tool_calls"][0]["function"]
    call["arguments"] = json.dumps({**json.loads(call["arguments"]), "verdict": "NOT_PROVEN"})
DELAY = float(os.environ.get("UI_FAKE_DELAY", "0"))
asked = []


class Service(BaseHTTPRequestHandler):
    def answer(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.answer(404, {})

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        if not self.path.endswith("/chat/completions"):
            return self.answer(200, {})
        asked.append(1)
        time.sleep(DELAY)
        if len(asked) == 4 and MODE == "hang":
            (OUT / "model-asked").touch()
            time.sleep(600)
        if len(asked) >= 4 and MODE == "503":
            return self.answer(503, {"error": {"message": "overloaded"}})
        if len(asked) >= 4 and MODE == "429":
            return self.answer(429, {"error": {"message": "quota", "details": []}})
        self.answer(200, ANSWERS[min(len(asked), len(ANSWERS)) - 1])

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
server.daemon_threads = True
threading.Thread(target=server.serve_forever, daemon=True).start()
here = f"http://127.0.0.1:{server.server_port}"
traces = here if MODE == "trace-taken" else "http://127.0.0.1:9"
llm.client.GEMINI_BASE_URL = here
runner.__main__.LEDGER = OUT / "ledger.jsonl"
real_check = runner.batch.check_trace
runner.batch.check_trace = lambda folder, target: real_check(folder, target, timeout_s=2, poll_s=0.5)
ui.engine._environment = lambda: {
    "GEMINI_API_KEY": "no-real-key-1", "FI_API_KEY": "no-real-key-2", "FI_SECRET_KEY": "no-real-key-3",
    "FI_BASE_URL": traces, "FI_TRACES_URL": traces}
if MODE == "no-key":
    ui.engine._environment = lambda: {}
if MODE == "leak":
    runner.batch.scan = lambda *args, **kwargs: ["made up for a test"]
sys.exit(ui.engine.main())
