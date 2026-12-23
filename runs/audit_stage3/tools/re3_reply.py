"""Third audit: smuggle model text into the reply behind the REAL gate; truth of the steps; refunds."""
import sys, json, tempfile, base64
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from toolbox import *; from gate import CodeGate; from runner.reply import support_reply, _new_value, _quote
from runner.__main__ import all_worlds
import vikunja_env.env as ve
W=all_worlds(); T=Path(tempfile.mkdtemp())
B,S,TW=Verdict.SOFTWARE_BUG,Verdict.MISCONFIGURATION,Verdict.TWO_CAUSES
V=Action.version("2.4.0"); A=Action.api; LIE="ZQLIE really a software bug"; U="ZQLIE\u202e\n\n1. \u200bUpdate\u2028now"
def norm(t): 
    import unicodedata; return "".join(c for c in unicodedata.normalize("NFKC",t).casefold() if c.isalnum())
def go(lab,case,title,v,acts,rival=(B,V),ids=("h1","h2"),show=False):
    p=Proposal(v,(Hypothesis(ids[0],LIE,v,Remedy(tuple(acts))),Hypothesis(ids[1],LIE,rival[0],Remedy((rival[1],)))),ids[0],ids[1],None,LIE)
    r=CodeGate(lab,None,workers=2).evaluate(case,p,None)
    t=support_reply(case,p if r.accepted else None,r if r.accepted else None)
    print(f"\n## {title} | accepted {r.accepted} {[c.code.value for c in r.checks if not c.passed]} | MODEL TEXT: {'zqlie' in norm(t)} | nonascii {[hex(ord(c)) for c in t if ord(c)>126]}")
    if r.accepted or show: print(t.split("What we measured")[0])
    return r
with SeededLab(W["case-nfgi"]) as lab:
    case=build_case(lab)
    with lab.fresh_copy() as c: s=c.request("GET","/user").body["settings"]
    P="/user/settings/general"; g={**s,"timezone":"America/New_York"}
    go(lab,case,"ids, name, language, frontend_settings, unicode",S,[A("POST",P,{**g,"name":LIE,"frontend_settings":{LIE:U},"language":"en","extra":U})],ids=(LIE,U))
    go(lab,case,"overdue time as text",S,[A("POST",P,{**g,"overdue_tasks_reminders_time":"23:11"})])
    pid=next(p["id"] for p in lab.world and case.state["/projects"]["summary"] if p["title"]=="Spring event")
    go(lab,case,"plus new project/label/filter/task/comment titled by the model",S,[A("POST",P,g),A("PUT","/projects",{"title":LIE,"identifier":"ZQLIE"}),A("PUT","/labels",{"title":U,"hex_color":"ff0000"})])
    for v in ("PST8PDT","ZQLIE","2026-12-16T11:11:11Z",10**40,1e300,float("1.5"),"\u0661\u0662","123\n",True): print("  value",repr(v)[:30],"->",_new_value("identifier",v))
with SeededLab(W["case-wkdu"]) as lab:
    case=build_case(lab); ref=lab.refs
    with lab.fresh_copy() as c:
        pr=c.request("GET",f"/projects/{ref['project']}").body; rows=[t["id"] for t in c.request("GET",case.open_page[0].path).body]; tid=max(rows,key=rows.count)
    go(lab,case,"identifier + description by model",TW,[A("POST",f"/projects/{pr['id']}",{**pr,"identifier":"WRF","description":LIE}),A("POST",f"/tasks/{tid}/position",{"project_view_id":ref["table"],"position":0})])
    go(lab,case,"position 0 (server renumbers everything)",TW,[A("POST",f"/projects/{pr['id']}",{**pr,"identifier":"WRF"}),A("POST",f"/tasks/{tid}/position",{"project_view_id":ref["table"],"position":0})])
with SeededLab(W["case-hzmo"]) as lab:
    case=build_case(lab); ref=lab.refs; bd=ref["board"]; to=ref["other_column"]
    with lab.fresh_copy() as c: k5,k6,view=(c.request("GET",p).body for p in("/tasks/5","/tasks/6",bd)); 
    from copy import deepcopy
    go(lab,case,"move by editing the task's bucket_id",S,[A("POST",f"/tasks/{i}",{**k,"bucket_id":to}) for i,k in((5,k5),(6,k6))])
    go(lab,case,"move with bucket_id in body, float id",S,[A("POST",f"{bd}/buckets/{to}/tasks",{"task_id":5,"bucket_id":to})])
    go(lab,case,"move one card into column via view bucket filter",S,[A("POST",f"/tasks/5",{**k5,"project_id":2})])
    go(lab,case,"new column titled by model, limit, then move",S,[A("PUT",bd+"/buckets",{"title":LIE,"limit":9}),A("POST",f"{bd}/buckets/11/tasks",{"task_id":5})])
    go(lab,case,"task id as text",S,[A("POST",f"{bd}/buckets/{to}/tasks",{"task_id":"5"})])
    print("\n## real CodeGate inside the toolbox, Vikunja faults only while the first proposal is judged")
    real=ve.Instance.request; M={"n":0,"k":None}
    def f(self,m,p,b=None,auth=True):
        if M["k"] and m=="GET" and p=="/projects": M["n"]+=1; return ve.Response(M["k"],{"message":"x"},{})
        return real(self,m,p,b,auth)
    ve.Instance.request=f
    ok=SymptomCheck("refused",(ApiCall("POST",f"{bd}/buckets/{ref['column']}/tasks",{"task_id":ref["cards"][0]}),),(Condition(0,"status",Op.EQ,412),))
    h=Hypothesis("a",LIE,S,Remedy((A("POST",f"{bd}/buckets/{to}/tasks",{"task_id":5}),))); q=Hypothesis("b",LIE,B,Remedy((V,)))
    for code in (500,429):
        t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,None,workers=2),budget=Budget(10,2),events=RunRecord(T/f"{code}e.jsonl"),raw=RunRecord(T/f"{code}r.jsonl"))
        t.check_symptom(ok,(h,q)); t.try_actions(h.remedy.actions,predictions=(Prediction("a",False),)); t.try_version_or_restart(V,predictions=(Prediction("b",False),))
        pp=Proposal(S,(h,q),"a","b",None,LIE); M["k"]=code; f1=t.propose_verdict(pp); M["k"]=None; f2=t.propose_verdict(pp)
        print(code,"first",[c.value for c in f1.failed],"left",f1.proposals_left,"| second accepted",f2.accepted,"left",f2.proposals_left,t.counts)
        M["k"]=code; t2=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(10,2),events=RunRecord(T/f"{code}e2.jsonl"),raw=RunRecord(T/f"{code}r2.jsonl")); t2.check_symptom(ok,(h,q)); r=t2.try_actions(h.remedy.actions,predictions=(Prediction("a",False),)); M["k"]=None
        print("   experiment under the same fault:",r.symptom_present,r.measurement_failed,r.charged,{k:v.value for k,v in r.hypothesis_status.items()})
