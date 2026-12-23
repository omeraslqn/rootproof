"""Round 5: free turned-back requests start no copy, and every kind gives text without application data."""
import sys, json, tempfile, re
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from toolbox import *
from runner.__main__ import all_worlds
W=all_worlds(); T=Path(tempfile.mkdtemp())
G=lambda p,c,op="eq",v=1:{"check":{"description":"d","steps":[{"method":"GET","path":p}],"present_when":[{"step":0,"path":c,"op":op,"value":v}]}}
S={"kind":"SERVER_SETTING","name":"service.enabletotp","value":"true"}
with SeededLab(W["case-rbyo"]) as lab:
    case=build_case(lab); cnt=[0]; real=lab.fresh_copy
    def fc(*a,**k): cnt[0]+=1; return real(*a,**k)
    lab.fresh_copy=fc
    t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(10,2),events=RunRecord(T/"e.jsonl"),raw=RunRecord(T/"r.jsonl"))
    hyp={"id":"h1","statement":"s","implies":"SOFTWARE_BUG","remedy":{"actions":[{"kind":"VERSION","value":"2.4.0"}]}}
    Q=[("check_symptom",G("/user","body.zz")),("check_symptom",G("/user","body.username.x")),("check_symptom",G("/projects","body.99")),("check_symptom",G("/projects","body.*.zz")),("try_actions",{"actions":[S]}),("try_actions",{"actions":[]}),("try_version_or_restart",{"step":{"kind":"VERSION","value":"1.0"}}),("check_symptom",G("/a#b","body")),("check_symptom",{}),("check_symptom",{**G("/user","body.zz"),"hypotheses":[hyp]}),("check_symptom",G("/user","body.zz"))]
    for n,a in Q:
        r=t.call(n,a); print(n,"| charged",r["charged"],"| copies",cnt[0],"| ledger",len(t._ledger.hypotheses),"| keys",sorted(k for k in r if r[k]),"|",r["error"])
    print("paid failures: text only"); t._turned_back=0
    for q in (G("/info","body.zz"),G("/tasks/1","body.title.x"),G("/labels","body","lt",3)): r=t.call("check_symptom",q); print(r["charged"],cnt[0],r["error"])
