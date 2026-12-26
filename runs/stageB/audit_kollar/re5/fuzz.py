"""Auditor: old rule (null) against new rule (decided part) with fields that vanish. Invented application."""
import sys,random; sys.path[:0]=["src","tests"]
from collections import Counter
import arm_support.fake_toolbox as ft
from test_evidence import *
real=ft.decided_part
HIDE=Action.api("DELETE","/seat/1"); LIM=Action.api("POST","/plan",{"limit":0}); TZ=Action.server_setting("service.timezone","UTC")
def app(kind):
    def f(call,actions):
        new,lim,hide=NEW in actions,LIM in actions,HIDE in actions
        cured={"bug":new,"setting":lim,"both":new and lim}[kind]
        if call.path=="/list": return ApiResponse(200,[{"id":2}] if hide else [{"id":1,"warn":"full"},{"id":2}] if not cured else [{"id":1},{"id":2}])
        b={"limit":0 if lim else 2,"ok":cured,"n":1 if hide else 2}
        if not cured and not hide: b["message"]="full"
        return ApiResponse(200,b)
    return f
def chg(actions): return [{"field":"plan.limit","before":2,"after":0}] if LIM in actions else []
S=lambda *c,p="/seat":SymptomCheck("x",(ApiCall("GET",p),),c)
C=lambda p,o,v:Condition(0,p,o,v)
M=C("body.message",Op.EQ,"full")
checks=[S(M,C("body.ok",Op.EQ,False)),S(M,C("body.limit",Op.GT,0)),S(M,C("body.n",Op.EQ,2)),S(M,C("status",Op.EQ,200)),
 S(C("body.ok",Op.EQ,False)),S(C("body.limit",Op.EQ,2)),S(C("body",Op.LEN_EQ,2),C("body.0.warn",Op.EQ,"full"),p="/list"),S(C("body.0.id",Op.EQ,1),C("body.0.warn",Op.EQ,"full"),p="/list"),S(C("body.n",Op.EQ,2))]
H=lambda i,v,*a:Hypothesis(i,i,v,Remedy(a))
hs=[H("bug",Verdict.SOFTWARE_BUG,NEW),H("setting",Verdict.MISCONFIGURATION,LIM),H("both",Verdict.TWO_CAUSES,LIM,NEW),H("hide",Verdict.MISCONFIGURATION,HIDE)]
def run(seed,on):
    ft.decided_part=real if on else (lambda *_:None)
    g=random.Random(seed); kind=("bug","setting","both")[seed%3]
    t=FakeToolbox(demo_case(),respond=app(kind),changes=chg,experiments=60); t.check_symptom(g.choice(checks),tuple(hs)); out=[]
    for _ in range(10):
        if g.random()<.3: r=t.check_symptom(g.choice(checks))
        else:
            h=g.choice(hs); guess=expect(**{x.id:g.random()<.4 for x in hs if g.random()<.6}); a=h.remedy.actions
            c=tuple(x for x in a if x is not NEW)
            r=t.try_version_or_restart(NEW,c,(),guess) if NEW in a else t.try_actions(a,(),guess)
        ok={h.id for h in hs if not any("chosen" in p for p in t.ledger.problems(Proposal(h.implies,(h,next(x for x in hs if x.implies is not h.implies)),h.id,next(x for x in hs if x.implies is not h.implies).id)))}
        # claims about texts: every refuted id is named; the sentence about shared ids
        rb=t.ledger.refuted_by; assert set(rb)=={i for i,s in t.ledger.status.items() if s is REFUTED}
        out.append((ok,dict(t.ledger.status),r.symptom_present,h.id if 'h' in dir() else None))
    return kind,out
new=Counter(); frees=Counter(); bad=0; lost=Counter(); refright=[0,0]
for s in range(9000):
    k,a=run(s,True); _,b=run(s,False)
    for (x,sx,px,_),(y,sy,py,_) in zip(a,b):
        for i in x-y: new[(k,i)]+=1
        for i in y-x: lost[(k,i)]+=1
        for i in sx:
            if sy[i] is REFUTED and sx[i] is not REFUTED: frees[(k,i,sx[i].value)]+=1
        refright[0]+=sx[k] is REFUTED; refright[1]+=sy[k] is REFUTED
        bad+=(py is not None and px is not py)
print("changed non-null measurement",bad); print("newly proposable (truth,id)",dict(new)); print("no longer proposable",dict(lost))
print("old REFUTED, new not",dict(frees)); print("right explanation refuted new/old steps",refright)
