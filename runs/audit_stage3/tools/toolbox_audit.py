"""Try to break the arm's tools on real copies (one copy at a time)."""
import sys, json, tempfile, os, signal, threading, http.server
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap3
from core import *
from toolbox import *
from runner.__main__ import all_worlds
from vikunja_env.env import Instance, Response
W=all_worlds(); T=Path(tempfile.mkdtemp()); n=[0]
def tb(lab,case,gate=None,e=10,p=2,**k):
    n[0]+=1; f=T/str(n[0])
    return ArmToolbox(lab=lab,case=case,gate=gate,budget=Budget(e,p),events=RunRecord(f/"e.jsonl"),raw=RunRecord(f/"r.jsonl"),**k)
real=Instance.request; mode={"on":None}
def fake(self,m,p,b=None,auth=True):
    x=mode["on"]
    if x and p.split("?")[0]==x[1] and m==x[0]:
        mode["hits"]=mode.get("hits",0)+1
        k=x[2]
        if k=="500": return Response(500,{"message":"Internal Server Error"},{})
        if k=="502html": return Response(502,"<html>bad gateway</html>",{})
        if k=="kill": self._process.send_signal(signal.SIGKILL); self._process.wait()
        if k=="timeout": raise TimeoutError("timed out")
        if k=="html200": return Response(200,"<html>oops</html>",{})
        if k=="exit-soft": self._process.send_signal(signal.SIGKILL); self._process.wait(); return Response(500,{"message":"x"},{})
    return real(self,m,p,b,auth)
Instance.request=fake
def out(r): return dict(present=r.symptom_present,error=r.error,status={k:v.value for k,v in r.hypothesis_status.items()})
with SeededLab(W["case-qvte"]) as lab:
    case=build_case(lab); ref=lab.refs
    fp=lab.fingerprint
    mv=f"{ref['board']}/buckets/{ref['column']}/tasks"
    chk=SymptomCheck("move refused",(ApiCall("POST",mv,{"task_id":ref["cards"][0]}),),(Condition(0,"status",Op.EQ,412),))
    h1=Hypothesis("h1","newer version cures",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))
    h2=Hypothesis("h2","a setting cures",Verdict.MISCONFIGURATION,Remedy((Action.server_setting("service.enabletotp","false"),)))
    print("# failed measurement; untouched copy has the symptom")
    for kind in ("500","502html","kill","timeout","html200","exit-soft"):
        t=tb(lab,case); a=t.check_symptom(chk,(h1,h2)); assert a.symptom_present is True
        mode["on"]=("POST",mv,kind)
        r=t.try_actions(h2.remedy.actions,predictions=(Prediction("h2",False),Prediction("h1",True)))
        mode["on"]=None; print(kind,out(r),t.counts)
    print("# same with an absence check over a list, GET 500")
    page=case.open_page[0]; c2=SymptomCheck("page fails to open",(page,),(Condition(0,"status",Op.EQ,200),))
    t=tb(lab,case); t.check_symptom(c2,(h1,h2)); mode["on"]=("GET",page.path.split("?")[0],"500")
    print(out(t.try_actions(h2.remedy.actions,predictions=(Prediction("h2",False),)))); mode["on"]=None
    print("# gate says MEASUREMENT failed: is the proposal given back?")
    class G:
        def evaluate(s,c,p,l): return GateResult(p.verdict,(GateCheck(CheckCode.MEASUREMENT,False,"x"),))
    pr=Proposal(Verdict.SOFTWARE_BUG,(h1,h2),"h1","h2")
    t=tb(lab,case,G(),p=1); f=t.propose_verdict(pr); print(f.messages,"left",f.proposals_left,"finished",t.finished,t.counts)
    print("# budget races: 30 threads, budget 3")
    t=tb(lab,case,G(),e=3); res=[]
    def go():
        try: t.try_actions(3); res.append("ran")
        except BudgetExceeded: res.append("no")
        except Exception as e: res.append(type(e).__name__)
    th=[threading.Thread(target=go) for _ in range(30)]; [x.start() for x in th]; [x.join() for x in th]
    print({k:res.count(k) for k in set(res)},t.counts)
    print("# isolation: destructive trials, then the seed and a new copy")
    t=tb(lab,case); base=t.read_state("/projects").body
    ids=[p["id"] for p in base if p["id"]>0]
    r=t.try_actions(tuple(Action.api("DELETE",f"/projects/{i}") for i in ids[1:]),reads=("/projects",)); print("deleted",[a.status for a in r.action_responses],r.error)
    r=t.try_version_or_restart(Action.version("2.4.0"),(Action.api("DELETE",mv.split("/buckets")[0]),)); print(r.error)
    print("unchanged for next trial",t.read_state("/projects").body==base,"installed",t.read_state("/info").body["version"],"seed same",lab.current_fingerprint()==fp)
    print("# paths: tricky reads"); import re
    for p in ("/../info","/%2e%2e/info","/x/..%2f..%2f/info","/login","/user/export/download","/tasks/1/attachments/1","/projects/%00","/user/settings/token/caldav","/tokens","/avatar/mira","/routes","/projects/1/background","/tasks?filter=%27%27%27","/tasks?filter=bogus%20%3D%201","/tasks?sort_by=nope","/notifications","/webhooks/events","/backgrounds/unsplash/search","/migration/todoist/status","/admin","/metrics","/test/users"):
        x=t.read_state(p); print(p,x.status,json.dumps(x.body)[:170])
    print("# outbound: webhook to a listener outside the copy")
    hits=[]
    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(s): hits.append(s.path); s.rfile.read(int(s.headers.get("content-length",0))); s.send_response(200); s.end_headers()
        def log_message(s,*a): pass
    srv=http.server.HTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
    pid=ids[1]
    r=t.try_actions((Action.api("PUT",f"/projects/{pid}/webhooks",{"target_url":f"http://127.0.0.1:{srv.server_port}/hook","events":["task.created"]}),Action.api("PUT",f"/projects/{pid}/tasks",{"title":"x"})),reads=("/info","/info","/projects"))
    import time; time.sleep(1); print([ (a.status,json.dumps(a.body)[:150]) for a in r.action_responses],"hits",hits)
