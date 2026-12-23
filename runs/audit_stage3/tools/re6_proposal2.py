"""Round 6: the E6 breakdown as symptom_check of a proposal; and clean-vs-clean difference of two equal experiments."""
import sys, json, tempfile, re
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from toolbox import *; from gate import CodeGate
from runner.__main__ import all_worlds
W=all_worlds(); T=Path(tempfile.mkdtemp())
with SeededLab(W["case-hzmo"]) as lab:
    case=build_case(lab); ref=lab.refs; b=ref["board"]; proj=b.split("/")[2]
    with lab.fresh_copy() as k: new=max(x["id"] for x in k.request("GET","/tasks?per_page=200").body)+1
    lim=lambda n:Action.api("POST",f"{b}/buckets/{ref['column']}",{"title":"Doing","position":200,"limit":n})
    ok=SymptomCheck("d",(ApiCall("GET","/user"),),(Condition(0,"status",Op.EQ,200),))
    trap=SymptomCheck("t",(ApiCall("PUT",f"/projects/{proj}/tasks",{"title":"x","bucket_id":ref["column"]}),ApiCall("GET",f"/tasks/{new}/assignees")),(Condition(0,"status",Op.NE,201),))
    riv=Hypothesis("h2","r",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))
    for name,act in (("works: limit 0",lim(0)),("useless: limit 1",lim(1))):
        for cn,c in (("trap",trap),("plain",ok)):
            h=Hypothesis("h1","s",Verdict.MISCONFIGURATION,Remedy((act,))); d=T/(name+cn).replace(" ","_")
            t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,None),budget=Budget(10,2),events=RunRecord(d/"e.jsonl"),raw=RunRecord(d/"r.jsonl"))
            t.check_symptom(ok,(h,riv)); t.try_version_or_restart(Action.restart(),(),(),(Prediction("h1",True),Prediction("h2",True)))
            try: f=t.propose_verdict(Proposal(Verdict.MISCONFIGURATION,(h,riv),"h1","h2",c)); print(name,"| symptom_check",cn,"|",[x.value for x in f.failed],"left",f.proposals_left)
            except RunAborted as e: print(name,cn,"ABORT",e)
    t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(10,2),events=RunRecord(T/"z.jsonl"),raw=RunRecord(T/"y.jsonl")); t.check_symptom(ok)
    S=[json.dumps(t.call("try_actions",{"actions":[{"kind":"API","call":{"method":"POST","path":lim(0).call.path,"body":lim(0).call.body}}]})) for _ in range(2)]
    print("two equal runs equal apart from times and id/budget:",len({re.sub(r'\d{4}-\d\d-\d\dT[^"]*|"e\d+"|"experiments": \d+',"_",s) for s in S})==1)
