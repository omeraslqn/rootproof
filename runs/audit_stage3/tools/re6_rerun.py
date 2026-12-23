"""Round 6: what the automatic rerun shows. One-time fault vs none; faults of every kind; counting."""
import sys, json, tempfile, signal, re
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
from core import *; from toolbox import *
from runner.__main__ import all_worlds
from vikunja_env.env import Instance, Response
W=all_worlds(); T=Path(tempfile.mkdtemp()); n=[0]; real=Instance.request; M={"m":None}
def fake(self,m,p,b=None,auth=True):
    x=M["m"]
    if x and (m,p.split("?")[0])==x[0] and x[2]>0:
        x[2]-=1; k=x[1]
        if k=="kill": self._process.send_signal(signal.SIGKILL); self._process.wait(); return real(self,m,p,b,auth)
        if k=="timeout": raise TimeoutError("t")
        return Response(500,{"message":"SECRET-DETAIL /private/x"},{})
    return real(self,m,p,b,auth)
Instance.request=fake
with SeededLab(W["case-hzmo"]) as lab:
    case=build_case(lab); ref=lab.refs; mv=f"{ref['board']}/buckets/{ref['column']}/tasks"
    chk={"check":{"description":"d","steps":[{"method":"POST","path":mv,"body":{"task_id":ref["cards"][0]}}],"present_when":[{"step":0,"path":"status","op":"eq","value":412}]}}
    ren={"actions":[{"kind":"API","call":{"method":"POST","path":f"{ref['board']}/buckets/{ref['column']}","body":{"title":"Doing","position":200,"limit":0}}}],"reads":["/info"]}
    def one(rule,times):
        n[0]+=1; f=T/str(n[0]); t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(3,2),events=RunRecord(f/"e.jsonl"),raw=RunRecord(f/"r.jsonl")); t.call("check_symptom",chk)
        M["m"]=[*rule,times] if rule else None
        try: r=t.call("try_actions",ren)
        except RunAborted as e: r={"ABORT":str(e)}
        M["m"]=None; return r,t
    norm=lambda r:{k:v for k,v in r.items()}
    clean=norm(one(None,0)[0])
    for where in (("POST",mv),("GET","/info"),("GET","/projects")):
        for k in ("500","kill","timeout"):
            for times in (1,99):
                r,t=one([where,k],times); s=json.dumps(r)
                d={x:(clean.get(x),r.get(x)) for x in set(clean)|set(r) if clean.get(x)!=r.get(x)}
                print(where[1][:12],k,times,"| charged",r.get("charged"),"failed",r.get("measurement_failed"),"repeated",r.get("repeated"),"exps",t.counts["experiments"],"| differs from clean run:",{a:str(b)[:110] for a,b in d.items()},"| leak",bool(re.search("SECRET-DETAIL|/private",s)))
