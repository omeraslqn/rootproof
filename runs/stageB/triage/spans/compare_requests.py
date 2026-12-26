"""Do the richer spans change any byte sent to the model, or anything the arms do?

    PYTHONPATH=src .venv/bin/python runs/stageB/triage/spans/compare_requests.py

Every recorded run of both pilots (k3b and k4) is played twice with the present arms: once
with src/llm/tracing.py of commit c3e813c, once with the present one. The real client sends
to a server on 127.0.0.1 that returns the recorded model answers; the tool answers are the
recorded ones too, so nothing but the tracing differs. No model, no trace server, no .env.
"""
import hashlib, importlib.util, json, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import llm.client
import runner.llm
from arms import k3b, k4
from core import RunRecord
from llm import tracing as new
from runner.__main__ import all_worlds
from runner.llm import ArmLLM, CountingClient
from toolbox import SafeRecord, prepare

HERE = Path(__file__).parent
STAGE = HERE.parents[1]
OLD = "c3e813c"
CAP = {"k3b": 6, "k4": 25}


class Server(HTTPServer):
    bodies, replies = [], []


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.bodies.append(self.rfile.read(int(self.headers["Content-Length"])))
        data = json.dumps(self.server.replies.pop(0)).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class RecordedTools:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def call(self, name, arguments):
        expected, answer = self.answers.pop(0)
        assert name == expected, (name, expected)
        self.calls.append((name, arguments))
        return json.loads(answer)

    def propose_verdict(self, proposal):
        self.calls.append(("closed", repr(proposal)))


def lines(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def old_module(folder):
    source = folder / "tracing_old.py"
    source.write_text(subprocess.run(["git", "show", f"{OLD}:src/llm/tracing.py"], check=True,
                                     capture_output=True, text=True, cwd=HERE).stdout)
    spec = importlib.util.spec_from_file_location("llm.tracing_old", source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def play(server, tracing, arm, case, run, out):
    server.bodies = []
    server.replies = [r["response"] for r in lines(run / "llm.jsonl") if r["status"] == 200]
    tools = RecordedTools([(s["attributes"]["gen_ai.tool.name"], s["attributes"]["output.value"])
                           for s in (x["span"] for x in lines(run / "spans.jsonl"))
                           if s["name"].startswith("tool-")])
    runner.llm.traced_chat, runner.llm.traced_tool = tracing.traced_chat, tracing.traced_tool
    provider, tracer = tracing.start_tracing("test", None, out / "spans.jsonl")
    client = CountingClient("gemini", api_key="not-a-key", ledger=None, run="r", cap=CAP[arm.__name__[5:]])
    with RunRecord(out / "events.jsonl") as record:
        model = ArmLLM(client, tracer, tools, SafeRecord(record))
        with tracer.start_as_current_span("root"):
            arm.run(case, tools, model)
    provider.shutdown()
    notes = [{k: v for k, v in e["data"].items() if k != "seconds"} for e in lines(out / "events.jsonl")]
    left = (len(server.replies), len(tools.answers))
    return server.bodies, tools.calls, notes, model.usage() | {"waited_s": 0}, left, model.span_names


def main():
    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    llm.client.GEMINI_BASE_URL = f"http://127.0.0.1:{server.server_port}"
    report, same = [], True
    with tempfile.TemporaryDirectory() as temporary:
        old = old_module(Path(temporary))
        for world in ("qvte", "hzmo", "wkdu", "rbyo", "nfgi"):
            lab, case = prepare(all_worlds()[f"case-{world}"], lambda _: None)
            lab.close()
            for pilot in ("pilot1", "pilot2"):
                for arm in (k3b, k4):
                    name = arm.__name__[5:]
                    (run,) = (STAGE / pilot / "batch").glob(f"{name}_case-{world}_*")
                    sides = []
                    for tag, module in (("old", old), ("new", new)):
                        folder = Path(temporary) / f"{pilot}_{name}_{world}_{tag}"
                        folder.mkdir()
                        sides.append(play(server, module, arm, case, run, folder))
                        if tag == "new" and pilot == "pilot2":
                            (HERE / f"{name}_{world}.spans.jsonl").write_text(
                                (folder / "spans.jsonl").read_text())
                    a, b = sides
                    equal = [x == y for x, y in zip(a, b)]
                    same &= all(equal) and len(a[0]) > 0
                    report.append(
                        f"{pilot} {name:3} {world}: requests {len(a[0])}/{len(b[0])}, bytes {sum(map(len, a[0]))}, "
                        f"sha256 {hashlib.sha256(b''.join(a[0])).hexdigest()[:12]} "
                        f"{hashlib.sha256(b''.join(b[0])).hexdigest()[:12]}; tool calls {len(a[1])}/{len(b[1])}; "
                        f"bodies, calls, notes, usage, rest, span names equal: {equal}; unused {b[4]}")
                    print(report[-1], flush=True)
    report.append(f"ALL EQUAL: {same}")
    print(report[-1])
    (HERE / "compare_requests.txt").write_text("\n".join(report) + "\n")
    sys.exit(not same)


if __name__ == "__main__":
    main()
