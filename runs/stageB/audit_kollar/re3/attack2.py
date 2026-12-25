"""Auditor, round 2: ledger attacks on the fixed code. Invented application, no model."""
import sys,random,itertools; sys.path[:0]=["src","tests"]
from test_evidence import *
from toolbox.parsing import read_arguments
from core.logic import symptom_present
S=HypothesisStatus
def show(n,**k): print(n,k)
P=lambda h,r:Proposal(h.implies,(h,r),h.id,r.id)
Q=check(Op.EQ,False,request="/lamps?show=all")   # absent already on the untouched copy
W=list(SAME_CHECKS.values())
# several rewordings one after another, every prediction
for flips in itertools.product([True,False,None],repeat=3):
    t=refuted_bug()
    for c,f in zip(W,flips):
        t.check_symptom(c); r=t.try_version_or_restart(NEW,(),(),expect(b=f) if f is not None else ())
    if not any("chosen" in p for p in t.ledger.problems(CLAIM)): show("HOLE rewordings",flips=flips)
show("A several rewordings: done")
# other ids, verdicts, supersets and subsets
def after(h,ck,actions,**k):
    t=refuted_bug(); t.check_symptom(ck,(h,)); 
    v=[a for a in actions if a.kind is ActionKind.VERSION]; c=tuple(a for a in actions if a.kind is not ActionKind.VERSION)
    r=t.try_version_or_restart(v[0],c,(),expect(**k)) if v else t.try_actions(c,(),expect(**k))
    return t,r
sup=Hypothesis("s","x",Verdict.SOFTWARE_BUG,Remedy((OTHER,NEW))); again=Hypothesis("n","new words",Verdict.SOFTWARE_BUG,Remedy((NEW,)))
for n,h,acts in (("same remedy, new id",again,(NEW,)),("superset",sup,(OTHER,NEW))):
  for ckn,ck in (("same check",DARK),("reworded",W[0]),("limit query",Q)):
    for f in (True,False):
      t,r=after(h,ck,acts,**{h.id:f}); show("B "+n,check=ckn,expects=f,status=r.hypothesis_status[h.id].value,proposable=not any("chosen" in p for p in t.ledger.problems(P(h,CONFIG))))
two=Hypothesis("t","x",Verdict.TWO_CAUSES,Remedy((SET,NEW)))  # SET alone works
t=box(); t.check_symptom(DARK,(two,CONFIG,BUG)); t.try_version_or_restart(NEW,(SET,),(),expect(t=False,c=False)); 
show("B combined run proves neither part", c=t.ledger.problems(P(CONFIG,BUG)))
# the stated limit: first test ever with the query that finds nothing
t=box(); t.check_symptom(DARK,(CONFIG,BUG)); t.check_symptom(Q); r=t.try_version_or_restart(NEW,(),(),expect(b=False,c=True))
show("C limit, never refuted", b=r.hypothesis_status["b"].value, problems=t.ledger.problems(CLAIM), note=r.check_note, spent=t.budget.experiments)
t=refuted_bug(); t.check_symptom(Q); r=t.try_version_or_restart(NEW,(),(),expect(b=False)); show("C limit, refuted before",problems=t.ledger.problems(CLAIM))
# wrong check does not lock for good; wrong order of the remedy
t=box(); t.check_symptom(STRICT,(CONFIG,BUG)); cure(t); t.try_actions((OTHER,)); t.check_symptom(DARK); cure(t); show("D wrong check, then right",problems=t.ledger.problems(PROPOSAL))
A,B=Action.api("POST","/a",{"x":1}),Action.api("POST","/b",{"x":1})
def order(call,actions): 
    p=[a.call.path for a in actions if a.call]; return ApiResponse(200,[{"name":"lamp","lit":p==["/a","/b"],"level":0}])
AB=Hypothesis("ab","x",Verdict.MISCONFIGURATION,Remedy((A,B)))
t=FakeToolbox(demo_case(),respond=order); t.check_symptom(DARK,(AB,BUG)); t.try_actions((B,A),(),expect(ab=False)); r=t.try_actions((A,B),(),expect(ab=False,b=True))
show("E wrong order first",status=r.hypothesis_status["ab"].value,absent=r.symptom_present is False)
t.check_symptom(W[0]); r=t.try_actions((A,B),(),expect(ab=False)); show("E new check",status=r.hypothesis_status["ab"].value,again=r.to_test_again)
t=FakeToolbox(demo_case(),respond=order); t.check_symptom(DARK,(AB,BUG)); t.try_actions((B,A),(AB,)); r=t.try_actions((A,B),(),expect(ab=False)); show("E wrong order without any prediction",status=r.hypothesis_status["ab"].value)
# type change: list empty at first, then objects; text looked for in the list
def fills(call,actions): return ApiResponse(200,[{"title":"Call"}] if NEW in actions else [])
bl=check(Op.NOT_CONTAINS,"Call","body")
t=FakeToolbox(demo_case(),respond=fills); t.check_symptom(bl,(CONFIG,BUG)); r=t.try_version_or_restart(NEW,(),(),expect(b=False))
show("F blind text-in-objects after an empty list",present=r.symptom_present,error=r.error,status=r.hypothesis_status["b"].value,note=bool(r.check_note))
ok=check(Op.NOT_CONTAINS,"Call","body.*.title"); t.check_symptom(ok); r=t.try_version_or_restart(NEW,(),(),expect(b=False)); show("F corrected",b=r.hypothesis_status["b"].value)
# partial bodies
def body(m,p,b):
    try: read_arguments("try_actions",{"actions":[{"kind":"API","call":{"method":m,"path":p,"body":b}}]}); return "pass"
    except ValueError as e: return str(e)[:90]
for m,p,b in (("POST","/projects/2/views/4/buckets/3",{"limit":0}),("POST","projects/2/views/4/buckets/3/",{"title":"","limit":0}),("PUT","/projects/2/tasks",{"title":None}),("PUT","/filters",{"title":"a","filters":{}}),("POST","/tasks/8",{"done":True}),("POST","/projects/2/views/4/buckets/3/tasks",{"task_id":8}),("POST","/projects/2/views/4/buckets/3?x=1",{"limit":1}),("POST","/user/settings/general",{"timezone":"x"})): show("G",call=f"{m} {p} {b}",out=body(m,p,b))
# fuzz with an own oracle: nothing that the last check, or an equal check that finds the symptom, saw fail may stand
hs=[CONFIG,BUG,again,sup,two,Hypothesis("o","x",Verdict.MISCONFIGURATION,Remedy((OTHER,))),Hypothesis("so","x",Verdict.TWO_CAUSES,Remedy((SET,OTHER)))]
cks=[DARK,STRICT,BLIND,Q,*W]; dark=[DARK,*W]; bad=stood=limit=0
for seed in range(6000):
    g=random.Random(seed); t=FakeToolbox(demo_case(),respond=lamps,experiments=16); last=g.choice(cks); t.check_symptom(last,tuple(hs)); saw=[]
    for _ in range(15):
        if g.random()<.35: last=g.choice(cks); t.check_symptom(last); continue
        a=g.choice([h.remedy.actions for h in hs]+[(Action.restart(),)]); pr=expect(**{h.id:g.random()<.5 for h in hs if g.random()<.5 and h.id!="n"})
        v=[x for x in a if x.kind in (ActionKind.VERSION,ActionKind.RESTART)]; c=tuple(x for x in a if x not in v)
        r=t.try_version_or_restart(v[0],c,(),pr) if v else t.try_actions(a,(),pr); saw.append((last,frozenset(x.signature for x in a),r.symptom_present))
    for h in hs:
        rv=next(x for x in hs if x.implies is not h.implies)
        if any("chosen" in p for p in t.ledger.problems(P(h,rv))): continue
        stood+=1; mine=[(c,p) for c,a,p in saw if a==h.remedy.signature]
        if any(p for c,p in mine if c is last): bad+=1
        if any(p for c,p in mine if c in dark) and (last in dark or last is Q): bad+=1
        if not symptom_present(last,[lamps(s,()) for s in last.steps]) : limit+=1
show("H fuzz",sequences=6000,stood=stood,refuted_but_standing=bad,standing_on_limit_query=limit)
