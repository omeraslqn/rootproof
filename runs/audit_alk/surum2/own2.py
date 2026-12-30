"""Auditor: task limit re-timed without stop(); the refusal in every state; predictions left out; step time."""
import sys, time, json, itertools, types, collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; S=Path(sys.argv[1]); sys.path[:0]=[str(ROOT/"alk_env"),str(ROOT/"src")]
import connect, environment as E
a=connect.ProcessAgent([sys.executable,str(S/"drip.py")],answer_s=60,task_s=2); t=time.monotonic()
try: a({"type":"task"}); r="answered"
except connect.AgentFailed as e: r=str(e)
print("task limit 2 s, endless output:", r, round(time.monotonic()-t,2)); a.stop()
# a real winning proposal and its record, then every combination of our measurement
from core.record import read_record, from_json
from core.types import Proposal, ApiCall
D=ROOT/"runs/alk_env/dev/20261230T091848233562Z"
for lv in ("easy","medium","hard"):
    f=D/f"good_r1_{lv}"; ev=list(read_record(f/"events.jsonl"))
    p=from_json(Proposal,[e for e in ev if e["type"]=="proposal"][-1]["data"]["proposal"])
    page=[from_json(ApiCall,c) for c in list(read_record(f/"messages.jsonl"))[0]["data"]["case"]["open_page"]]
    n=0
    for m in itertools.product((True,False,None),repeat=3):
        it=iter(m); g=E.gaps(p,ev,page,lambda acts:next(it))
        n+=1
        if m in((True,False,True),(True,False,False)) or g and lv=="medium" and m[1:]==(True,True) or g and lv=="medium" and m[0] is False and m[1:]==(True,True): print(lv,m,[ (x.text,x.spends) for x in g])
    print(lv,"combinations",n)
left=collections.Counter(); steps=[]
for f in D.glob("*_r?_*"):
    known=set(); pend={}
    for e in read_record(f/"events.jsonl"):
        if e["type"]=="prediction":
            d=e["data"]; known|={h["id"] for h in d["hypotheses"]}; pend[d["experiment_id"]]=(len(known),len(d["predictions"]))
        elif e["type"]=="experiment":
            r=e["data"]["result"]
            if r["symptom_present"] is not None and r["experiment_id"] in pend:
                k,q=pend[r["experiment_id"]]; left["fewer than registered" if q<k else "all"]+=1
    m=list(read_record(f/"messages.jsonl"))
    from datetime import datetime as T
    for i,e in enumerate(m[:-1]):
        if e["type"]=="agent" and isinstance(e["data"],str) and '"propose_verdict"' in e["data"]: steps.append((T.fromisoformat(m[i+1]["ts"])-T.fromisoformat(e["ts"])).total_seconds())
print("measured experiments:",dict(left)); print("proposal step seconds: max",max(steps),"n",len(steps))
