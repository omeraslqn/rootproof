"""Round 4: new presentation. Pair diff, leak scan, every shown path evaluates in a real check."""
import sys, json, tempfile, re, difflib
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from core.record import to_json
from toolbox import *; from toolbox.leakscan import scan, notes
from runner.__main__ import all_worlds
W=all_worlds(); T=Path(tempfile.mkdtemp()); docs=notes(); D={}; RD={}
def leaves(v,p="body"):
    if isinstance(v,dict) and v:
        for k,x in v.items(): yield from leaves(x,f"{p}.{k}")
    elif isinstance(v,list) and v:
        for i,x in enumerate(v): yield from leaves(x,f"{p}.{i}")
    else: yield p,v
for cid,w in W.items():
    with SeededLab(w) as lab:
        case=build_case(lab); d=to_json(case); D[cid]=d
        t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(500,2),events=RunRecord(T/cid/"e.jsonl"),raw=RunRecord(T/cid/"r.jsonl"))
        good=bad=dotted=0; fails=[]
        for path,body in case.state.items():
            ls=list(leaves(body)); keys_ok=[(p,v) for p,v in ls if "<redacted>" not in json.dumps(v)]
            r=t.call("check_symptom",{"check":{"description":"d","steps":[{"method":"GET","path":path}],"present_when":[{"step":0,"path":p,"op":"eq","value":v} for p,v in keys_ok] or [{"step":0,"path":"status","op":"eq","value":200}]}})
            if r["symptom_present"] is True: good+=len(keys_ok)
            else: bad+=1; fails.append((path,r["symptom_present"],r["error"]))
        rs={p:t.read_state(p) for p in ("/info","/user",*case.state)}; RD[cid]={p:to_json(r) for p,r in rs.items()}
        print(cid,"state paths",len(case.state),"leaf paths true in a check",good,"failed bodies",bad,fails[:3],"| scan case",scan(d,case=case,docs=docs)[:5],"| scan reads",sum((scan(r,case=case,docs=docs) for r in rs.values()),[])[:5],"| envelopes",sum(isinstance(b,dict) and ("summary" in b or "truncated" in b) for b in case.state.values()),"| chars",len(json.dumps(d)),"| notes",sorted({n[:60] for r in rs.values() for n in r.notes})[:4])
for a,b in(("case-qvte","case-hzmo"),("case-rbyo","case-nfgi")):
    x,y=D[a],D[b]; print("=== pair",a,b,"same top keys",x.keys()==y.keys(),"same complaint",x["complaint"]==y["complaint"],"same facts",x["customer_facts"]==y["customer_facts"],"now",x["now"]==y["now"],"settings",x["server_settings"]==y["server_settings"],"n paths",len(x["state"]),len(y["state"]))
    norm=lambda p:re.sub(r"-?\d+","N",p)
    print(" path shapes only in one:",sorted({norm(p) for p in x["state"]}^{norm(p) for p in y["state"]}))
    kx,ky=({norm(p):sorted({re.sub(r"\.\d+","",q) for q,_ in leaves(v)}) for p,v in z["state"].items()} for z in(x,y))
    print(" keys only in one:",{p:sorted(set(kx[p])^set(ky[p])) for p in kx.keys()&ky.keys() if kx[p]!=ky[p]})
