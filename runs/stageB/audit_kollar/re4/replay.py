"""Auditor: recorded experiments put through the ledger with and without the echo rule. No model."""
import sys,json,glob; sys.path[:0]=["src","tests"]
from core import *
from core.record import from_json,to_json
from toolbox.evidence import CheckedLedger, echoed, ONLY_ECHO
def play(folder,rule):
    L=CheckedLedger(); out=[]; pend=None; props=[]
    for line in open(folder+"/events.jsonl"):
        e=json.loads(line); d=e["data"]
        if e["type"]=="prediction": pend=d
        elif e["type"]=="experiment":
            r=d["result"]; p=pend
            if r.get("charged") is False or (r["symptom_present"] is None): 
                if r.get("charged") is not False and not p.get("malformed"):
                    try:
                        for h in p["hypotheses"]: L.add(from_json(Hypothesis,h))
                    except Exception: pass
                out.append((r["experiment_id"],None,"","","")); continue
            for h in p["hypotheses"]:
                try: L.add(from_json(Hypothesis,h))
                except ValueError: pass
            ck=from_json(SymptomCheck,p["check"]); acts=tuple(from_json(Action,a) for a in p["actions"])
            L.predict(r["experiment_id"],tuple(from_json(Prediction,x) for x in p["predictions"]))
            resp=[ApiResponse(x["status"],x["body"]) for x in r["check_responses"]]
            ch=(r["reads"].get("data_changes") or {}).get("body") if isinstance(r["reads"].get("data_changes"),dict) else r["reads"].get("data_changes")
            note=""
            if isinstance(ch,dict): note="changes cut"; ch=ch.get("summary",[]) if not ch.get("truncated") else []
            present=r["symptom_present"]
            ec=rule and present is False and echoed(ck,resp,acts,ch or [])
            L.observe(r["experiment_id"],present,ck,acts if present is not None else (),bool(ec))
            out.append((r["experiment_id"],present,"ECHO" if ec else "",{k:v.value[:3] for k,v in L.status.items()},note))
        elif e["type"]=="proposal" and "proposal" in d and isinstance(d["proposal"],dict):
            try: P=from_json(Proposal,{**d["proposal"],"draft_reply":""}); props.append((P.verdict.value,L.problems(P)[:1] and L.problems(P)[0][:60]))
            except Exception as x: props.append(("unreadable",type(x).__name__))
    return out,props
for f in sorted(glob.glob("runs/stageB/pilot1/batch/k*_case*"))+sorted(glob.glob("runs/stage4/main/k4_*")):
    a,pa=play(f,False); b,pb=play(f,True)
    diff=[(x[0],x[3],"->",y[3]) for x,y in zip(a,b) if x[3]!=y[3]]
    print(f.split("/")[-1][:17],"exps",len(b),"echoes",[y[0] for y in b if y[2]],"status changes",len(diff),"proposal changes",[(x,y) for x,y in zip(pa,pb) if x!=y],"cut",sum(bool(y[4]) for y in b))
    for d in diff[:6]: print("    ",*d)
