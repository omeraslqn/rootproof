"""Round 4: can a free (turned back) check replace a paid experiment? Real copies, one at a time."""
import sys, json, tempfile
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from toolbox import *
from runner.__main__ import all_worlds
W=all_worlds(); T=Path(tempfile.mkdtemp()); n=[0]
def tb(lab,case,e=10):
    n[0]+=1; f=T/str(n[0]); return ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(e,2),events=RunRecord(f/"e.jsonl"),raw=RunRecord(f/"r.jsonl"))
def chk(steps,*conds): return {"check":{"description":"d","steps":steps,"present_when":[dict(step=s,path=p,op=o,value=v) for s,p,o,v in conds]}}
def go(t,label,args):
    r=t.call("check_symptom",args); print("*",label,"| charged",r.get("charged"),"| exps",t.counts["experiments"],"free",t.counts["turned_back"],"| present",r.get("symptom_present"),"| responses",len(r.get("check_responses") or []),"|",r.get("error"))
    return r
for cid in ("case-qvte","case-hzmo"):
    print("=====",cid)
    with SeededLab(W[cid]) as lab:
        case=build_case(lab); ref=lab.refs; print(ref)
        mv=f"{ref['board']}/buckets/{ref['column']}/tasks"
        move={"method":"POST","path":mv,"body":{"task_id":ref["cards"][0]}}
        t=tb(lab,case)
        go(t,"symptom status via missing key",chk([move],(0,"body.nokey","eq",1)))
        go(t,"value via scalar",chk([move],(0,"body.message.x","eq",1)))
        view=ref["board"]
        go(t,"list length / keys",chk([{"method":"GET","path":f"{view}/buckets"}],(0,"body.nokey","eq",1)))
        go(t,"column keys",chk([{"method":"GET","path":f"{view}/buckets"}],(0,"body.0.nokey","eq",1)))
        go(t,"oracle: first condition fine, op type error",chk([move],(0,"status","lt","x")))
        # a configuration change inside the check, then the symptom step: a free try_actions
        buckets=t.read_state(f"{view}/buckets").body
        col=next(b for b in buckets if b["id"]==ref["column"]); print("column",{k:col[k] for k in col if k in("id","title","limit","position")})
        for limit in (0,100):
            up={"method":"POST","path":f"{view}/buckets/{ref['column']}","body":{**{k:col[k] for k in("title","position") if k in col},"limit":limit}}
            go(t,f"FREE EXPERIMENT: limit={limit} then move",chk([up,move],(1,"body.nokey","eq",1)))
            go(t,f"  changed value read back",chk([up],(0,"body.limit.x","eq",1)))
        print("hypotheses kept",t.call("read_state",{"path":"/user"}).get("status"),"ledger",t._ledger.hypotheses)
        for i in range(3): go(t,f"after limit {i}",chk([move],(0,"body.nokey","eq",1)))
        print("seed same",lab.current_fingerprint()==lab.fingerprint)
