"""Auditor: independent recount (raw replies and recorded proposals agree) and the scorer's own reader. No totals."""
import json,glob
from pathlib import Path
from scorer.truth import load_rulings, Invalid, check_rulings
rec=raw=full=props=0
def api(hs):
    for h in hs:
        for a in h["remedy"]["actions"]:
            if a["kind"]=="API" and a["call"]["method"] in("POST","PUT"): yield a["call"]
for d in glob.glob("runs/stageB/pilot3/batch/k3b_*"):
    for l in open(d+"/events.jsonl"):
        e=json.loads(l)
        if e["type"]=="proposal":
            props+=1
            for c in api(e["data"]["proposal"]["hypotheses"]): rec+=1; full+=isinstance(c.get("body"),dict) and len(c["body"])>0
    for l in open(d+"/llm.jsonl"):
        for t in json.loads(l)["response"]["choices"][0]["message"].get("tool_calls") or []: raw+=sum(1 for c in api(json.loads(t["function"]["arguments"])["hypotheses"]) if c.get("body"))
print("proposals",props,"POST/PUT recorded",rec,"filled",full,"filled in raw replies",raw)
r=load_rulings(Path("runs/stageB/rulings.json"),{}); print("scorer reads it; met =",r["pilot_bodies_complete"]["met"],"| disputed",len(r["disputed"]),"broken",len(r["broken_worlds"]))
