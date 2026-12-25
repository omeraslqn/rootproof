"""Send the recorded model answers of stage 4 through the present code. No model.

    PYTHONPATH=src .venv/bin/python runs/stageB/replay/replay.py

A replay shows only whether a defect of the tools is gone. It is no new result: the
model would have answered differently to other tool results, so nothing is scored.
bodies.txt: every recorded single-call proposal through the validator.
k4_<run>.txt: the recorded answers of a lost K4 run, on fresh copies and the real gate.
"""

import glob
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from arms import k4
from core import Budget, BudgetExceeded, RunRecord
from gate import CodeGate
from llm.client import _parse
from runner.__main__ import all_worlds
from toolbox import ArmToolbox, prepare, tool_definitions
from toolbox.parsing import read_arguments

HERE = Path(__file__).parent
MAIN = HERE.parents[1] / "stage4" / "main"
LOST = ["qvte_r1", "qvte_r2", "qvte_r3", "hzmo_r1", "hzmo_r2", "nfgi_r2", "nfgi_r3", "rbyo_r3", "wkdu_r2"]


def answers(folder):
    lines = [json.loads(line) for line in open(Path(folder) / "llm.jsonl", encoding="utf-8")]
    return [_parse(x["response"]) for x in lines if x["status"] == 200]


class Recorded:
    """The recorded replies in place of a model."""

    def __init__(self, replies, tools):
        self.replies, self.tools, self.calls_left = list(replies), tools, 25
        self.tool_definitions = tool_definitions()

    def chat(self, messages, tools=None, tool_choice=None):
        if not self.replies:
            raise BudgetExceeded("the recorded answers are used up")
        self.calls_left -= 1
        return self.replies.pop(0)

    def run_tool(self, call):
        return json.dumps(self.tools.call(
            call.name, call.raw_arguments if call.arguments is None else call.arguments))


def play(name):
    (folder,) = MAIN.glob(f"k4_case-{name}_*")
    old = [json.loads(line)["data"] for line in open(folder / "events.jsonl", encoding="utf-8")
           if '"type": "experiment"' in line]
    lab, case = prepare(all_worlds()["case-" + name.split("_")[0]], lambda _: None)
    out = [f"replay of {folder.name}; not a result"]
    with lab, tempfile.TemporaryDirectory() as temporary:
        events = HERE / f"k4_{name}.events.jsonl"
        events.unlink(missing_ok=True)
        with RunRecord(events) as record, RunRecord(Path(temporary) / "raw") as raw, \
                RunRecord(Path(temporary) / "gate") as gate:
            tools = ArmToolbox(lab=lab, case=case, gate=CodeGate(lab, gate, workers=2),
                               budget=Budget(10, 2), events=record, raw=raw)
            try:
                k4.run(case, tools, Recorded(answers(folder), tools))
            except BudgetExceeded as end:
                out.append(f"end: {end}")
        new = [json.loads(line) for line in open(events, encoding="utf-8")]
    out.append("before:")
    out += [line(x["result"]) for x in old]
    out.append("now:")
    for event in new:
        if event["type"] == "experiment":
            out.append(line(event["data"]["result"]))
        elif event["type"] == "gate_feedback":
            told = event["data"]["feedback"]
            out.append(f"  proposal: accepted={told['accepted']} {told['failed']} {told['messages']}")
    (HERE / f"k4_{name}.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    return name


def line(r):
    kinds = "+".join(a["kind"] for a in r["actions"]) or "check"
    extra = f" again={r['to_test_again']}" if r.get("to_test_again") else ""
    note = " (check does not count yet)" if r.get("check_note") else ""
    return (f"  {r['experiment_id']} {kinds} present={r['symptom_present']} charged={r['charged']} "
            f"{r['hypothesis_status']}{extra}{note} {(r['error'] or '')[:230]}")


def bodies():
    out, empty, named = [], 0, 0
    for path in sorted(glob.glob(str(MAIN / "k[23]_*"))):
        for reply in answers(path):
            for call in reply.tool_calls:
                hollow = sum(a["kind"] == "API" and not a["call"].get("body")
                             and a["call"]["method"] != "DELETE"
                             for h in call.arguments.get("hypotheses") or []
                             for a in h["remedy"]["actions"])
                try:
                    read_arguments(call.name, call.arguments)
                    said = "accepted by the validator"
                except ValueError as error:
                    said = str(error)
                empty += hollow
                named += said.count("body: missing or empty")
                out.append(f"{Path(path).name[:15]} empty bodies {hollow}: {said}")
    out.append(f"empty or missing bodies {empty}, named by the validator {named}")
    (HERE / "bodies.txt").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    bodies()
    with ProcessPoolExecutor(3) as pool:
        for done in pool.map(play, sys.argv[1:] or LOST):
            print(done, flush=True)
