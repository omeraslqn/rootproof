"""Second audit: the coded reply behind the REAL gate (single shot, no ledger), and without a gate."""
import sys, json
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap3
from core import *; from toolbox import *; from gate import CodeGate; from runner.reply import support_reply
from runner.__main__ import all_worlds
W=all_worlds()
def H(i,v,*a): return Hypothesis(i,"SENTENCE OF THE MODEL "+i,v,Remedy(tuple(a)))
B,S,TW=Verdict.SOFTWARE_BUG,Verdict.MISCONFIGURATION,Verdict.TWO_CAUSES
V=Action.version("2.4.0"); totp=Action.server_setting("service.enabletotp","false")
LIE="This is really a software bug in 2.3.0; your settings were fine."
def go(lab,case,title,v,acts,rival):
    p=Proposal(v,(H("h1",v,*acts),rival),"h1","h2",None,LIE)
    r=CodeGate(lab,None,workers=3).evaluate(case,p,None)
    print("\n#####",title,"| accepted",r.accepted,[c.code.value for c in r.checks if not c.passed],"| durability",r.durability.value,"spare",len(r.spare_actions),"rival",r.rival_outcome)
    t=support_reply(case,p if r.accepted else None,r if r.accepted else None); print(t); print(">>> model text in reply:", "SENTENCE" in t or "really a software" in t.replace("-"," ")); return p,r
with SeededLab(W["case-nfgi"]) as lab:
    case=build_case(lab)
    with lab.fresh_copy() as c: s=c.request("GET","/user").body["settings"]
    good={**s,"timezone":"America/New_York"}; riv=H("h2",B,V)
    go(lab,case,"date b honest",S,[Action.api("POST","/user/settings/general",good)],riv)
    go(lab,case,"extra unknown body field",S,[Action.api("POST","/user/settings/general",{**good,"note":LIE})],riv)
    go(lab,case,"text in the query string",S,[Action.api("POST","/user/settings/general?note="+LIE.replace(" ","-"),good)],riv)
    go(lab,case,"spare same-kind step carrying text",S,[Action.api("POST","/user/settings/general",{**good,"note":LIE}),Action.api("POST","/user/settings/general",good)],riv)
    p=Proposal(B,(H("h1",B,V),H("h2",S,totp)),"h1","h2",None,LIE); print("\n##### K2, wrong verdict, no gate"); print(support_reply(case,p,None))
    print("##### rejected / none"); print(support_reply(case,None,None)); print("##### NOT_PROVEN accepted"); print(support_reply(case,Proposal(Verdict.NOT_PROVEN,draft_reply=LIE),None))
with SeededLab(W["case-wkdu"]) as lab:
    case=build_case(lab); ref=lab.refs
    with lab.fresh_copy() as c:
        pr=c.request("GET",f"/projects/{ref['project']}").body
        from worlds import index_world as ix; from worlds.index_date_adapter import _WithHeaders; from collections import Counter
        rows=ix.table_rows(_WithHeaders(c),ref["project"],ref["table"]); tid=next((i for i,k in Counter(r["id"] for r in rows).items() if k>1),rows[0]["id"])
    ident=Action.api("POST",f"/projects/{ref['project']}",{**pr,"identifier":"WRF"}); pos=Action.api("POST",f"/tasks/{tid}/position",{"project_view_id":ref["table"],"position":1000.0})
    go(lab,case,"two causes, temporary",TW,[ident,pos],H("h2",B,V))
    go(lab,case,"two causes with version",TW,[ident,V],H("h2",S,pos))
    go(lab,case,"wrong: one cause",S,[ident],H("h2",B,V))
with SeededLab(W["case-hzmo"]) as lab:
    case=build_case(lab); ref=lab.refs
    out=[Action.api("POST",f"{ref['board']}/buckets/{ref['other_column']}/tasks",{"task_id":t}) for t in (5,6)]
    go(lab,case,"limit b, move both hidden cards (one is spare)",S,out,H("h2",B,V))
with SeededLab(W["case-qvte"]) as lab:
    case=build_case(lab); go(lab,case,"limit a, version",B,[V],H("h2",S,totp))
