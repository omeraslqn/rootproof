"""Round 4: same tool rules for the typed calls (K1) and JSON calls (K4); atomicity; hint lists equal in pairs."""
import sys, json, tempfile
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from toolbox import *
from core.record import to_json
from runner.__main__ import all_worlds
W=all_worlds(); T=Path(tempfile.mkdtemp())
with SeededLab(W["case-hzmo"]) as lab:
    case=build_case(lab); n=[0]
    def tb():
        n[0]+=1; f=T/str(n[0]); return ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(10,2),events=RunRecord(f/"e.jsonl"),raw=RunRecord(f/"r.jsonl"))
    ok=SymptomCheck("d",(ApiCall("GET","/user"),),(Condition(0,"body.username","ne" and Op.NE,""),))
    h=Hypothesis("h1","s",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))
    bad=[("version",(Action.version("9.9"),),"v"),("setting name",(Action.server_setting("no.such","1"),),"a"),("path",(Action.api("POST","/a b",{}),),"a")]
    for nm,acts,k in bad:
        a,b=tb(),tb(); a.check_symptom(ok); b.check_symptom(ok)
        if k=="v": x=a.try_version_or_restart(acts[0],(),(h,)); y=b.call("try_version_or_restart",{"step":{"kind":"VERSION","value":"9.9"},"hypotheses":[to_json(h)|{}]} if 0 else {"step":{"kind":"VERSION","value":"9.9"}})
        else: x=a.try_actions(acts,(h,)); y=b.call("try_actions",{"actions":[{"kind":"API","call":{"method":"POST","path":"/a b","body":{}}} if nm=="path" else {"kind":"SERVER_SETTING","name":"no.such","value":"1"}]})
        print("*",nm,"typed",x.charged,a.counts["experiments"],dict(x.hypothesis_status),"|",x.error,"\n   json",y["charged"],b.counts["experiments"],"|",y["error"])
    for typed in (True,False):
        t=tb(); t.check_symptom(ok); c=[]
        for _ in range(12):
            r=t.try_version_or_restart(Action.version("9.9")).charged if typed else t.call("try_version_or_restart",{"step":{"kind":"VERSION","value":"9.9"}})["charged"]; c.append(r)
        print("typed" if typed else "json","charged sequence",c,t.counts)
    t=tb(); r=t.try_version_or_restart(Action.version("2.4.0"),(),(h,),(Prediction("h1",False),)); print("no check yet:",r.charged,r.error,dict(r.hypothesis_status))
    print("raw copies for that:",sum(1 for _ in open(T/str(n[0])/"r.jsonl")) if (T/str(n[0])/"r.jsonl").exists() else 0)
