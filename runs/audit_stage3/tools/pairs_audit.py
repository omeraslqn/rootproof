"""Same requests on both worlds of a pair; compare everything an arm sees."""
import sys, json, tempfile, re, difflib
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap3
from core import *; from toolbox import *; from toolbox.leakscan import scan, notes
from runner.__main__ import all_worlds
from gate import CodeGate
W=all_worlds(); T=Path(tempfile.mkdtemp()); docs=notes(); seen={}
OK=SymptomCheck("x",(ApiCall("GET","/user"),),(Condition(0,"status",Op.EQ,200),))
h1=Hypothesis("h1","v",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))
h2=Hypothesis("h2","s",Verdict.MISCONFIGURATION,Remedy((Action.server_setting("service.enabletotp","false"),)))
for i,w in W.items():
    with SeededLab(w) as lab:
        case=build_case(lab); d=T/i
        t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,None),budget=Budget(10,2),events=RunRecord(d/"e.jsonl"),raw=RunRecord(d/"r.jsonl"))
        page=case.open_page[0].path; o={}
        for p in ("/info","/user","/labels","/notifications","/nope","/projects/999","/filters/99",page): o["read "+p.split("?")[0]]=t.read_state(p)
        o["check"]=t.check_symptom(SymptomCheck("p",(case.open_page[0],ApiCall("PUT","/projects",{})),(Condition(0,"status",Op.EQ,200),)),(h1,h2))
        o["bad"]=t.try_actions((Action.server_setting("service.timezone","Mars/X"),),(),(),("/info",))
        o["set"]=t.try_actions(h2.remedy.actions,(),(Prediction("h2",True),),("/info",page))
        o["ver"]=t.try_version_or_restart(Action.version("2.4.0"),(),(),(Prediction("h1",True),),("/info",page))
        o["restart"]=t.try_version_or_restart(Action.restart(),reads=(page,))
        o["neg"]=t.try_actions((Action.api("DELETE","/tasks/99999"),))
        o["gate weak remedy"]=t.propose_verdict(Proposal(Verdict.MISCONFIGURATION,(h1,h2),"h2","h1"))
        seen[i]=o; bad=set()
        for k,v in o.items(): bad|=set(scan(v,case=case,case_text=not k.startswith("gate"),docs=docs))
        text=json.dumps(to_json(o)); print(i,"scan",bad,"| priv", re.findall(r"/private|/var/|app-\w+|\bpid\b|127\.0|seconds|limit_|date_",text)[:5],"| gate:",o["gate weak remedy"].failed)
        for k in ("read /info","neg","bad"): 
            print("   ",k,json.dumps(to_json(o[k]))[:420 if k!="read /info" else 900])
for a,b in(("case-qvte","case-hzmo"),("case-rbyo","case-nfgi")):
    print("=== diff",a,b)
    for k in seen[a]:
        if k not in seen[b]: print(" only in",a,k); continue
        x,y=(json.dumps(to_json(s[k]),indent=0,sort_keys=True) for s in(seen[a],seen[b]))
        x,y=(re.sub(r"\d{4}-\d\d-\d\dT[^\"]*","T",z).splitlines() for z in(x,y))
        dl=[l for l in difflib.unified_diff(x,y,n=0,lineterm="") if l[0] in "+-" and l[:3] not in("+++","---")]
        print(" ",k,len(dl),dl[:14])
