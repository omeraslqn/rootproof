"""Auditor: are the new sentences true in odd cases?"""
import sys; sys.path[:0]=["src","tests"]
from test_evidence import *
from toolbox.parsing import _follow
from toolbox.case import clean_error
from core.compare import field_name
# 1 same verdict and steps, other order
A=Action.api("POST","/a",{"x":1}); B=Action.api("POST","/b",{"y":1})
def f(call,acts): return ApiResponse(200,{"bad":not(list(acts)[:2]==[B,A] or NEW in acts)})
c=SymptomCheck("x",(ApiCall("GET","/s"),),(Condition(0,"body.bad",Op.EQ,True),))
h1=Hypothesis("ab","ab",Verdict.MISCONFIGURATION,Remedy((A,B))); h2=Hypothesis("ba","ba",Verdict.MISCONFIGURATION,Remedy((B,A)))
t=FakeToolbox(demo_case(),respond=f); t.check_symptom(c,(h1,h2,BUG)); t.try_version_or_restart(NEW,(),(),expect(b=False)); r=t.try_actions((A,B),(),()); print("own miss never predicted:",r.refuted_by,{k:v.value for k,v in r.hypothesis_status.items()})
r=t.try_actions((B,A),(),expect(ba=False)); print("order:",r.refuted_by,{k:v.value for k,v in r.hypothesis_status.items()})
print(t.ledger.problems(Proposal(Verdict.MISCONFIGURATION,(h1,BUG),"ab","b")))
for p,b in (("body.*.tasks",[{"tasks":[]},{"id":1}]),("body.x\n127.0.0.1:3456",{"a":1}),("body.a.b",{"a":None}),("body.5",[1]),("body.*",{"a":1}),("body.a.b",{"a":"text"}),("body."+"k"*3000,{})):
    m=clean_error(_follow(p,b)); print(repr(p[:30]),"->",m[:230],len(m))
for k in ("project[1].before[2]","project[3].view[1].before[-2]","project[3].view[1].bucket[4].before[9]","user.before[1]","task[2].labels.before[1]"): print(k,"->",field_name(k))
