"""live_replay.py SRC SHARD: put recorded proposals of the main and trap runs to the current gate on real copies.
Per world: the first accepted and the first rejected firm proposal. One server at a time."""
import collections, glob, json, re, sys
T, SHARD = sys.argv[1], int(sys.argv[2]); sys.path[:0] = [T + "/src"]
from core.record import from_json
from core.types import Proposal
from gate import CodeGate
from runner.__main__ import all_worlds
from toolbox.case import build_case
from toolbox.lab import SeededLab
from worlds.heldout import ALL
W = {**all_worlds(), **ALL}
pick = collections.defaultdict(dict)
for f in sorted(glob.glob("runs/stageB/main/k*/gate.jsonl")):
    cid = re.search(r"case-[a-z]{4}", f)[0]
    for l in open(f):
        e = json.loads(l)
        if e["type"] == "gate_start": start = e["data"]["proposal"]
        if e["type"] == "gate_result" and [c["code"] for c in e["data"]["result"]["checks"] if not c["passed"]] != ["HYPOTHESIS"]:
            pick[cid].setdefault(e["data"]["accepted"], (f, start, sorted(c["code"] for c in e["data"]["result"]["checks"] if not c["passed"])))
print(len(pick), "worlds", flush=True)
for cid in sorted(pick)[SHARD::2]:
    with SeededLab(W[cid]) as lab:
        case = build_case(lab)
        for rec, (f, p, codes) in sorted(pick[cid].items(), reverse=True):
            g = CodeGate(lab, None, workers=1); r = g.evaluate(case, from_json(Proposal, p), None)
            now = sorted(c.code.value for c in r.checks if not c.passed)
            print("same " if r.accepted == rec else "DIFFERENT", cid, "recorded", rec, codes, "now", r.accepted, now, g.copies, "copies", f.split("/")[3], flush=True)
