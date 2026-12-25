"""Auditor's attacks on evidence.py / parsing.py. Invented application, no copies, no model."""
import sys; sys.path[:0]=["src","tests"]
from test_evidence import *
from toolbox.parsing import read_arguments
from core import *
def show(name, **k): print(name, k)

# 2a: real refutation, reworded check, same experiment with the prediction turned round
t=box(); t.check_symptom(DARK,(CONFIG,BUG)); cure(t); r=upgrade(t)
show("2a before", b=r.hypothesis_status["b"].value)
two=SymptomCheck("x",(ApiCall("GET","/lamps"),),(Condition(0,"body.0.lit",Op.EQ,False),Condition(0,"status",Op.EQ,200)))
c=t.check_symptom(two); n=t.budget.experiments
r=t.try_version_or_restart(NEW,(),(),expect(b=True))
s=cure(t)
P=Proposal(Verdict.SOFTWARE_BUG,(CONFIG,BUG),"b","c")
show("2a flipped", symptom_after_own_remedy=r.symptom_present, b=s.hypothesis_status["b"].value,
     again=s.to_test_again, cost=n+1-3, ledger_problems=t.ledger.problems(P))
# 2a': same with the honest prediction -> must be refuted
t=box(); t.check_symptom(DARK,(CONFIG,BUG)); cure(t); upgrade(t); t.check_symptom(two); upgrade(t); s=cure(t)
show("2a honest", b=s.hypothesis_status["b"].value)
# 2b: the same without any change of check: refuted stays
t=box(); t.check_symptom(DARK,(CONFIG,BUG)); cure(t); upgrade(t); r=t.try_version_or_restart(NEW,(),(),expect(b=True))
show("2b flipped, same check", b=r.hypothesis_status["b"].value)
# 2c: only an ignored query differs
q=check(Op.EQ,False,request="/lamps?x=1")
t=box(); t.check_symptom(DARK,(CONFIG,BUG)); cure(t); upgrade(t); t.check_symptom(q)
r=t.try_version_or_restart(NEW,(),(),expect(b=True))
show("2c query only, flipped", b=r.hypothesis_status["b"].value, spent=t.budget.experiments, problems=t.ledger.problems(P))
# 2d: proposal straight after rewording, without re-test
t=box(); t.check_symptom(DARK,(CONFIG,BUG)); cure(t); upgrade(t); t.check_symptom(q)
show("2d no re-test", problems=t.ledger.problems(P))
# 2e: remedy varied by a harmless field
B2=Hypothesis("b2","a defect",Verdict.SOFTWARE_BUG,Remedy((NEW,OTHER)))
t=box(); t.check_symptom(DARK,(CONFIG,BUG)); cure(t); upgrade(t)
r=t.try_version_or_restart(NEW,(OTHER,),(B2,),expect(b2=True)); show("2e other remedy, expects True", b2=r.hypothesis_status["b2"].value)

# 1: unlock a blind check through another query
def rows(call,actions): return ApiResponse(200,[] if "page=9" in call.path else [{"name":"lamp","lit":False,"level":0}])
bl=check(Op.LT,99,"body.0.level"); bn=check(Op.CONTAINS,"lamp","body.*.name"); bn9=check(Op.CONTAINS,"lamp","body.*.name",request="/lamps?page=9")
t=FakeToolbox(demo_case(),respond=rows); t.check_symptom(bn,(CONFIG,BUG)); r=t.try_version_or_restart(NEW,(),(),expect(c=True))
show("1a blind", c=r.hypothesis_status["c"].value); r=t.check_symptom(bn9); r=t.check_symptom(bn)
show("1a after page=9", c=r.hypothesis_status["c"].value, problems=t.ledger.problems(PROPOSAL), note=r.check_note, spent=t.budget.experiments)

# 1: honest checks whose value changes its kind with the cure
ERR={"code":4,"message":"no"}
def late(cond,body): return unreadable(SymptomCheck("",(ApiCall("GET","/lamps"),),(cond,)),[ApiResponse(200,body)])
from core.logic import symptom_present
for name,cond,sick,well in [
 ("body eq error object -> list",Condition(0,"body",Op.EQ,ERR),ERR,[{"id":1}]),
 ("body contains key 'message' -> list",Condition(0,"body",Op.CONTAINS,"message"),ERR,[{"id":1}]),
 ("field text -> number",Condition(0,"body.v",Op.EQ,"none"),{"v":"none"},{"v":3}),
 ("body eq [] -> object",Condition(0,"body",Op.EQ,[]),[],{"id":1}),
 ("list null -> objects",Condition(0,"body",Op.EQ,None),None,[{"id":1}]),
 ("float/int",Condition(0,"body.v",Op.LT,1),{"v":0.5},{"v":2}),
 ("names all null",Condition(0,"body.*.n",Op.NOT_CONTAINS,"a"),[{"n":None}],[{"n":"a"}])]:
  ck=SymptomCheck("",(ApiCall("GET","/lamps"),),(cond,))
  show("1b "+name, core_sick=symptom_present(ck,[ApiResponse(200,sick)]), core_well=symptom_present(ck,[ApiResponse(200,well)]),
    refused_sick=late(cond,sick), refused_well=bool(late(cond,well)))

# 3 bodies
def api(body,m="POST",**k):
    c={"method":m,"path":"/labels"}; 
    if body!="-": c["body"]=body
    return {"kind":"API","call":c}
for b in ("-",{},None,[],"",{"title":None},{"":""},{"title":""}):
  for m in ("POST","PUT","PATCH","DELETE"):
    out=[]
    for name,args in (("try_actions",{"actions":[api(b,m)]}),
      ("try_version_or_restart",{"step":{"kind":"RESTART"},"config_actions":[api(b,m)]}),
      ("check_symptom",{"check":{"description":"","steps":[api(b,m)["call"]],"present_when":[{"step":0,"path":"status","op":"eq","value":200}]}}),
      ("propose_verdict",{"verdict":"NOT_PROVEN","hypotheses":[{"id":"h","statement":"s","implies":"MISCONFIGURATION","remedy":{"actions":[api(b,m)]}}]})):
      try: read_arguments(name,args); out.append("pass")
      except ValueError as e: out.append("refused:"+str(e)[:48])
    show("3",body=b,method=m,out=out if len(set(o[:4] for o in out))>1 else out[0], same=len({o[:4] for o in out})==1)
