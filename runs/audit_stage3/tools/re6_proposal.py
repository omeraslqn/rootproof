"""Round 6: the one give-back left is a proposal the gate cannot measure. Can the arm make it depend on the remedy?"""
import sys, json, tempfile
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
    boom500=Action.api("PUT","/user/settings/avatar/upload",{})
    ok=SymptomCheck("d",(ApiCall("GET","/user"),),(Condition(0,"status",Op.EQ,200),))
    riv=Hypothesis("h2","r",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))
    for name,acts in (("limit 0 + always-500 step",(lim(0),boom500)),("limit 0",(lim(0),)),("limit 3 (weak) + always-500",(lim(3),boom500))):
        h=Hypothesis("h1","s",Verdict.MISCONFIGURATION,Remedy(acts)); d=T/name.replace(" ","_")
        t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,None),budget=Budget(10,2),events=RunRecord(d/"e.jsonl"),raw=RunRecord(d/"r.jsonl"))
        t.check_symptom(ok,(h,riv)); r=t.try_version_or_restart(Action.restart(),(),(),(Prediction("h1",True),Prediction("h2",True)))
        print("*",name,"| ledger",{k:v.value for k,v in r.hypothesis_status.items()})
        for i in range(2):
            try: f=t.propose_verdict(Proposal(Verdict.MISCONFIGURATION,(h,riv),"h1","h2")); print("   ",[c.value for c in f.failed],"left",f.proposals_left,f.changed_fields,f.unneeded_fields)
            except (RunAborted,BudgetExceeded) as e: print("   ",type(e).__name__,str(e)[:100]); break
