"""Second audit: own fault injection against the arm's tools. One copy at a time."""
import sys, json, tempfile, signal
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap3
from core import *; from toolbox import *
from runner.__main__ import all_worlds
from vikunja_env.env import Instance, Response
W=all_worlds(); T=Path(tempfile.mkdtemp()); n=[0]
def tb(e=10,p=2,gate=None,**k):
    n[0]+=1; f=T/str(n[0]); t=ArmToolbox(lab=lab,case=case,gate=gate,budget=Budget(e,p),events=RunRecord(f/"e.jsonl"),raw=RunRecord(f/"r.jsonl"),**k); t.f=f; return t
real=Instance.request; M={"m":None}
def fake(self,m,p,b=None,auth=True):
    x=M["m"]
    if x and m==x[0] and p.split("?")[0]==x[1] and x[3]>0:
        x[3]-=1; k=x[2]
        if k=="kill": self._process.send_signal(signal.SIGKILL); self._process.wait(); return real(self,m,p,b,auth)
        if k=="kill+500": self._process.send_signal(signal.SIGKILL); self._process.wait(); return Response(500,{},{})
        if k=="timeout": raise TimeoutError("t")
        return {"500":Response(500,{"message":"secret /private/x"},{}),"502":Response(502,"<html>",{}),"html200":Response(200,"<html>",{}),"empty200":Response(200,"",{}),"null200":Response(200,None,{}),"429":Response(429,{"message":"slow"},{}),"list500":Response(500,[],{})}[k]
    return real(self,m,p,b,auth)
Instance.request=fake
def o(r): return r.symptom_present,r.measurement_failed,r.charged,{k:v.value for k,v in r.hypothesis_status.items()},len(r.check_responses),dict(r.reads).keys()and list(r.reads),(r.error or "")[:110]
with SeededLab(W["case-qvte"]) as lab:
    case=build_case(lab); ref=lab.refs; mv=f"{ref['board']}/buckets/{ref['column']}/tasks"
    chk=SymptomCheck("refused",(ApiCall("POST",mv,{"task_id":ref["cards"][0]}),),(Condition(0,"status",Op.EQ,412),))
    h1=Hypothesis("h1","v",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))
    h2=Hypothesis("h2","s",Verdict.MISCONFIGURATION,Remedy((Action.server_setting("service.enabletotp","false"),)))
    pred=(Prediction("h2",False),Prediction("h1",True))
    for times in (1,99):
        print("## fault on the check step,", "first copy only" if times==1 else "every time")
        for k in ("500","502","html200","empty200","null200","list500","429","timeout","kill","kill+500"):
            t=tb(); t.check_symptom(chk,(h1,h2)); M["m"]=["POST",mv,k,times]; 
            try: r=t.try_actions(h2.remedy.actions,predictions=pred); print(k,o(r),t.counts["experiments"])
            except RunAborted as e: print(k,"ABORT",e)
            M["m"]=None
    print("## dump failure / 5xx on an action / on a read")
    ren=Action.api("POST","/projects/2",{"title":"x"})
    for nm,rule in (("dump GET /projects",["GET","/projects","500"]),("dump GET /user html",["GET","/user","html200"]),("dump GET /projects null",["GET","/projects","null200"]),("dump timeout",["GET","/projects","timeout"]),("action 500",["POST","/projects/2","500"]),("action html200",["POST","/projects/2","html200"]),("read 500",["GET","/info","500"])):
        for times in (1,99):
            t=tb(); t.check_symptom(chk,(h1,h2)); M["m"]=[*rule,times]; r=t.try_actions((ren,),predictions=pred,reads=("/info",)); M["m"]=None
            print(nm,times,o(r),t.counts["experiments"], "info shown:",r.reads.get("/info") and r.reads["/info"].status)
    M["m"]=["GET","/info","500",99]; M["m"][1]="/projects"; print("read_state 500 always",tb().read_state("/projects")); M["m"]=None
    print("## give-back limit and exploitation: arm deliberately uses a step without JSON")
    trick=SymptomCheck("x",(chk.steps[0],ApiCall("GET","/avatar/mira")),(Condition(0,"status",Op.EQ,412),))
    t=tb(); leaked=[]; k=0
    try:
        while True:
            r=t.check_symptom(trick,(h1,h2)); k+=1; print(k,r.charged,t.counts["experiments"],r.check_responses,r.error[:70])
    except BudgetExceeded as e: print("total tries",k,"| useful results 0 |",e)
    print("raw copies",sum(1 for _ in open(t.f/"r.jsonl")))
    print("oracle: action A then an always-broken step; does the refunded answer tell whether A worked?")
    t=tb(); bad=SymptomCheck("x",(ApiCall("GET","/avatar/mira"),),(Condition(0,"status",Op.EQ,200),))
    print(" full use: 3 broken + 10 good =",end=" "); 
    for _ in range(3): t.check_symptom(bad)
    g=0
    try:
        while True: assert t.check_symptom(chk).symptom_present; g+=1
    except BudgetExceeded: print("good results",g)
    print("## gate cannot measure")
    F=lambda ok:GateResult(Verdict.SOFTWARE_BUG,(GateCheck(CheckCode.MEASUREMENT if ok is None else CheckCode.GOAL,bool(ok),"x"),))
    class G:
        def __init__(s,*a): s.a=list(a)
        def evaluate(s,*_): return F(s.a.pop(0))
    pr=Proposal(Verdict.SOFTWARE_BUG,(h1,h2),"h1","h2")
    for seq,inv,p in (((None,None),True,2),((None,True),True,2),((None,False,None),True,2),((None,False,False),True,2),((None,),False,1),((None,"NP"),True,2),((None,"bad"),True,2)):
        t=tb(gate=G(*seq),p=p,investigates=inv); out=[]
        for s in seq:
            try: f=t.propose_verdict(Proposal(Verdict.NOT_PROVEN) if s=="NP" else "junk" if s=="bad" else pr); out.append((f.accepted,[c.value for c in f.failed],f.proposals_left))
            except RunAborted as e: out.append("ABORT "+e.reason)
        print(seq,"investigates",inv,out,"unjudged",t.unjudged,"finished",t.finished,"accepted",t.accepted and t.accepted.verdict.value)
    print("seed same",lab.current_fingerprint()==lab.fingerprint)
