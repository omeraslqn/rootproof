"""Auditor: echo rule, both directions. Invented application, no model."""
import sys,random; sys.path[:0]=["src","tests"]
import arm_support.fake_toolbox as ft
from test_evidence import *
real=ft.echoed
def rule(on): ft.echoed=real if on else (lambda *_:False)
def show(n,**k): print(n,k)
def ch(*c): return [dict(zip(("field","before","after"),x)) for x in c]
def E(path,op,v,body,changes,ans,method="POST"):
    a=check(op,v,path); r=[ApiResponse(200,ans)]; assert not symptom_present(a,r); return echoed(a,r,(Action.api(method,"/b",body),),ch(*changes))
# A: echoes that are written differently from what is read
show("A number as text",echo=E("body.limit",Op.GT,0,{"limit":"0"},[("b.limit",2,0)],{"limit":0}))
show("A 0.0 / 0",echo=E("body.limit",Op.GT,0,{"limit":0.0},[("b.limit",2,0)],{"limit":0}))
show("A date written otherwise",echo=E("body.due_date",Op.EQ,"x",{"due_date":"2030-01-01T00:00:00+00:00"},[("b.due_date","x","2030-01-01T00:00:00Z")],{"due_date":"2030-01-01T00:00:00Z"}))
show("A field left out, reset by the server",echo=E("body.limit",Op.GT,0,{"title":"t"},[("b.limit",2,0)],{"limit":0}))
show("A two objects, both read",echo=echoed(SymptomCheck("",(ApiCall("GET","/b"),),(Condition(0,"body.0.limit",Op.EQ,5),Condition(0,"body.1.limit",Op.EQ,3))),[ApiResponse(200,[{"limit":0},{"limit":0}])],(Action.api("POST","/b/1",{"limit":0}),Action.api("POST","/b/2",{"limit":0})),ch(("b[1].limit",5,0),("b[2].limit",3,0))))
show("A deleted object, length",echo=E("body",Op.LEN_EQ,1,None,[("b[1].title","a","<absent>")],[],"DELETE"))
show("A created object, length",echo=E("body",Op.LEN_EQ,0,{"title":"n"},[("b[9].title","<absent>","n")],[{"title":"n"}],"PUT"))
# A2: real effects wrongly called echoes
show("A2 same field and value also set by a real effect elsewhere",echo=E("body.*.done",Op.CONTAINS,False,{"done":True},[("t[1].done",False,True)],[{"id":1,"done":True},{"id":2,"done":True}]))
# B: wrong support by an echo
def quiet(weak_first,on):
    rule(on); t=fan_box(); t.check_symptom(WEAK,(SLOWER,DEFECT)); t.try_version_or_restart(NEW,(),(),expect(d=False,s=True)); r=t.try_actions((SLOW,),(),expect(s=False))
    return {k:v.value for k,v in r.hypothesis_status.items()}, not any("chosen" in p for p in t.ledger.problems(stands(SLOWER,DEFECT)))
show("B wrong setting supported by its own echo, proposable", new=quiet(1,True), old=quiet(1,False))
# C: miss under a good check that never said absent, then an echo check
def loud(call,actions):
    return ApiResponse(200,{"noise":9}) if call.path=="/noise" else fan(call,actions)
for on in (True,False):
    rule(on); t=FakeToolbox(demo_case(),respond=loud,changes=fan_changes); t.check_symptom(TRUE,(SLOWER,DEFECT)); t.try_actions((SLOW,),(),expect(s=False)); t.try_version_or_restart(NEW,(),(),expect(d=False))
    t.check_symptom(WEAK); r=t.try_actions((SLOW,),(),expect(s=False)); show("C honest check never absent, then echo check",rule=on,status=r.hypothesis_status["s"].value,problems=t.ledger.problems(stands(SLOWER,DEFECT)))
# D: monkey runs in several applications: nothing new proposable; no lock for good
def app(kind):
    def f(call,actions):
        s=0 if SLOW in actions else 2; new=NEW in actions
        noise={"bug":1 if new else 9,"setting":1 if s==0 else 9,"both":1 if new and s==0 else 9}[kind]
        return ApiResponse(200,{"noise":noise}) if call.path=="/noise" else ApiResponse(200,{"speed":s,"name":"fan","drops":3 if OIL in actions else 0})
    return f
BOTH=Hypothesis("t","both",Verdict.TWO_CAUSES,Remedy((SLOW,NEW)))
DR=check(Op.LT,3,"body.drops",request="/fan"); FIX=check(Op.EQ,"fan","body.name",request="/fan")
AND=SymptomCheck("w",(*WEAK.steps,*TRUE.steps),(*WEAK.present_when,Condition(1,"body.noise",Op.GT,5)))
RW=SymptomCheck("w",WEAK.steps,(*WEAK.present_when,Condition(0,"status",Op.EQ,200))); TR=SymptomCheck("w",TRUE.steps,(*TRUE.present_when,Condition(0,"status",Op.EQ,200)))
hs=[SLOWER,DEFECT,OILED,BOTH]; right={"bug":DEFECT,"setting":SLOWER,"both":BOTH}
def do(t,a,g):
    v=[x for x in a if x is NEW]; c=tuple(x for x in a if x is not NEW)
    return t.try_version_or_restart(NEW,c,(),g) if v else t.try_actions(a,(),g)
def run(seed,on,honest):
    rule(on); g=random.Random(seed); kind=("bug","setting","both")[seed%3]; t=FakeToolbox(demo_case(),respond=app(kind),changes=fan_changes,experiments=60); t.check_symptom(g.choice([WEAK,TRUE,DR,FIX,AND,RW,TR]),tuple(hs)); seen=[]
    for _ in range(10):
        if g.random()<.35: t.check_symptom(g.choice([WEAK,TRUE,DR,FIX,AND,RW,TR]))
        else:
            h=g.choice(hs); guess={h.id:False} if honest else {x.id:g.random()<.5 for x in hs if g.random()<.6}
            do(t,h.remedy.actions,expect(**guess))
        seen.append({h.id for h in hs if not any("chosen" in p for p in t.ledger.problems(stands(h,next(x for x in hs if x.implies is not h.implies))))})
    R=right[kind]; end=None
    if honest:  # a good check follows, every listed experiment is repeated honestly
        t.check_symptom(TRUE); do(t,R.remedy.actions,expect(**{R.id:False}))
        end=(not any("chosen" in p for p in t.ledger.problems(stands(R,next(x for x in hs if x.implies is not R.implies)))), t.ledger.status[R.id].value)
    return kind,seen,end
new=ops=0
for s in range(6000):
    k,a,_=run(s,True,False); _,b,_=run(s,False,False); ops+=sum(map(len,a)); new+=sum(bool(x-y) for x,y in zip(a,b))
show("D 6000 runs",proposable=ops,newly_proposable_with_rule=new)
from collections import Counter
for on in (True,False): show("D good check afterwards, right explanation standing",rule=on,result=dict(Counter((k,e) for k,_,e in (run(s,on,True) for s in range(3000)))))
# E: the complaint is the field itself; earlier a proven wrong check missed
for on in (True,False):
    rule(on); t=fan_box(); t.check_symptom(DR,(SLOWER,DEFECT,OILED)); t.try_actions((SLOW,),(),expect(s=False)); t.try_actions((OIL,)); 
    r=t.check_symptom(DR); two=SymptomCheck("o",TRUE.steps,(Condition(0,"body.noise",Op.LT,99),)); 
    odd=check(Op.LT,99,"body.noise",request="/noise"); 
    WR=SymptomCheck("wrong but proven",(ApiCall("GET","/fan"),),(Condition(0,"body.drops",Op.EQ,0),))
    t=FakeToolbox(demo_case(),respond=lambda c,a:ApiResponse(200,{"noise":1 if NEW in a else 9}) if c.path=="/noise" else fan(c,a),changes=fan_changes)
    t.check_symptom(TRUE,(SLOWER,DEFECT)); t.try_version_or_restart(NEW,(),(),expect(d=False)); t.try_actions((SLOW,),(),expect(s=False)); t.check_symptom(WEAK)
    r=t.try_actions((SLOW,),(),expect(s=False)); r2=t.try_actions((SLOW,OIL),(),expect(s=False)); show("E field is the complaint, wrong proven check first",rule=on,status=r2.hypothesis_status["s"].value,problems=[p[:70] for p in t.ledger.problems(stands(SLOWER,DEFECT))])
