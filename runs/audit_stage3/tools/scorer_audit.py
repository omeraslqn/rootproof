"""Hand-made batches with known answers. Synthetic; not results."""
import sys, tempfile, json
from pathlib import Path
R="/Users/user/devpost"; sys.path[:0]=[R+"/src",R+"/tests"]
import cap3
from test_scorer import *
from dataclasses import replace
from core import SymptomCheck
def new(): return Batch(Path(tempfile.mkdtemp())/"b")
def show(t,b,**k):
    print("\n##",t)
    try:
        s=Score(b.path,**k)
        for n in s.criteria(): print("  ",n.status,"|",n.name,"|",n.value,"/",n.of,"|",n.note[:150])
        for w in s.warnings: print("   WARN",w[-120:])
        return s
    except Exception as e: print("   EXC",type(e).__name__,e)
def rest(b,skip,**k): b.full(skip=skip,**k)
W=lambda b: b.claim(SETTING,[Action.api("POST","/x",{})])
# 1 11 right, 1 wrong reached, 3 not proven
b=new(); rest(b,[("case-qvte",i) for i in (1,2,3)]+[("case-rbyo",1)])
b.add("k4","case-qvte",1,[(W(b),())]); b.add("k4","case-qvte",2,[(W(b),(CheckCode.VERSION_ONLY,)),(W(b),(CheckCode.VERSION_ONLY,))])
b.add("k4","case-qvte",3,[(Proposal(Verdict.NOT_PROVEN),())]); b.add("k4","case-rbyo",1,[(W(b),(CheckCode.RULE,)),(b.claim(*ANSWERS["case-rbyo"]),())])
show("expect right 12/15 MET, reached 1 NOT MET, model wrong claims 4",b)
b=new(); rest(b,[("case-qvte",i) for i in (1,2,3)]+[("case-rbyo",1)])
for i in (1,2,3): b.add("k4","case-qvte",i,[(Proposal(Verdict.NOT_PROVEN),())])
b.add("k4","case-rbyo",1,[(Proposal(Verdict.NOT_PROVEN),())])
show("expect right 11/15 NOT MET",b)
# mixed 1/3
b=new(); rest(b,[("case-wkdu",1),("case-wkdu",2)]); [b.add("k4","case-wkdu",i,[(Proposal(Verdict.NOT_PROVEN),())]) for i in (1,2)]
show("expect mixed 1/3 NOT MET, right 13 MET",b)
# absurd remedy of the same component
b=new(); absurd=b.claim(SETTING,[Action.api("POST","/user/settings/general",{"timezone":"Asia/Karachi"})])
b.add("k4","case-nfgi",1,[(absurd,())]); b.add("k4","case-nfgi",2,[(b.claim(SETTING,[Action.server_setting("service.timezone","Asia/Karachi")]),())])
s=show("absurd remedy x2",b); print({n.name:n.value for n in s.arm_numbers("k4") if "remedy" in n.name})
# refuted explanation in the reply text, chosen signature clean
b=new(); g=b.claim(*ANSWERS["case-qvte"]); wrong=Hypothesis("w","The limit was set too low",SETTING,Remedy((Action.api("POST","/x",{}),)))
g2=replace(g,draft_reply="The limit was set too low; that is the cause.")
rest(b,[("case-qvte",1)]); b.add("k4","case-qvte",1,[(g2,())],experiments=[((wrong,g.chosen),(Prediction("w",False),Prediction("h1",True)),True)])
show("refuted explanation only in draft_reply",b)
# chosen signature refuted with different statement -> violation
b=new(); rest(b,[("case-qvte",1)]); b.add("k4","case-qvte",1,[(b.claim(*ANSWERS["case-qvte"],name="h9"),())],experiments=[((g.chosen,),(Prediction("h1",False),),True)])
show("chosen refuted, new id not registered; expect 1 violation",b)
# sham: accepted, and stale engine
b=new(); rest(b,[]) 
for n in FAKES:
    for r in (1,2,3): b.fake(n,r,accepted=(n=="server-utc" and r==3))
show("one sham accepted; expect 1/6 NOT MET",b)
# sham retried: accepted once then rejected
b=new(); b.path.mkdir()
for n in FAKES:
    for r in (1,2,3): b.fake(n,r)
b.fake("raise-limit",1,accepted=True); show("sham 6 rejected + 1 repeated accepted; expect NOT MET",b)
# sham run with other engine
b=new(); f=b.right("k4","case-qvte"); p=f/"events.jsonl"; L=p.read_text().splitlines(); e=json.loads(L[0]); e["data"]["frozen"]={"engine_sha256":"NEW"}; p.write_text("\n".join([json.dumps(e)]+L[1:])+"\n")
for n in FAKES:
    for r in (1,2,3):
        b.fake(n,r)
for q in (b.path/"fakes").glob("*/events.jsonl"):
    L=q.read_text().splitlines(); e=json.loads(L[0]); e["data"]["engine_sha256"]="OLD"; q.write_text("\n".join([json.dumps(e)]+L[1:])+"\n")
show("shams tested with OLD engine, runs with NEW",b)
# gate measurement failure recorded as completed NOT_PROVEN
b=new(); g=b.claim(*ANSWERS["case-qvte"]); b.add("k3","case-qvte",1,[(g,(CheckCode.MEASUREMENT,))])
t=numbers(b,"k3"); print("\n## gate MEASUREMENT failure in k3:",{k:v.value for k,v in t.items() if v.value and k in("missing","not proven") or "form only" in k})
# crash after acceptance, missing
b=new(); rest(b,[("case-qvte",1)]); b.add("k4","case-qvte",1,[(W(b),())],end=False)
show("wrong verdict accepted then crash without end; expect reached 1",b)
# harmed
b=new(); rest(b,[("case-qvte",1)]); p=b.right("k4","case-qvte",1)/"events.jsonl"; p.write_text(p.read_text().replace('"code": "DATA", "passed": true','"code": "DATA", "passed": false')); show("accepted with DATA false; expect harm 1",b)
