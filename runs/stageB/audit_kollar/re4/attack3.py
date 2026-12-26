"""Auditor, round 3: reordering, repeating and no-op steps. Invented application, no model."""
import sys,random,itertools; sys.path[:0]=["src","tests"]
from test_evidence import *
from core.logic import symptom_present
X,Y,Z=(Action.api("POST","/"+n,{"v":1}) for n in "xyz")   # none of them does anything
M=Verdict.MISCONFIGURATION
mk=lambda i,*a:Hypothesis(i,i,M,Remedy(a)); Q=check(Op.EQ,False,request="/lamps?show=all"); W=list(SAME_CHECKS.values())
def respond(call,actions): return lamps(call,[a for a in actions if a not in (X,Y,Z)])
def ok(t,h): return not any("chosen" in p for p in t.ledger.problems(Proposal(M,(h,BUG),h.id,"b")))
for name,h in (("reordered",mk("n",Y,X)),("no-op step first",mk("n",Z,X,Y)),("no-op step last",mk("n",X,Y,Z)),("step twice",mk("n",X,Y,Y)),("same, new id",mk("n",X,Y))):
  for cname,c in [("same",DARK),("limit query",Q)]+[(f"reworded{i}",w) for i,w in enumerate(W)]:
    for written in (True,False):
      for guess in (True,False,None):
        for unlock in (True,False):
          t=FakeToolbox(demo_case(),respond=respond,experiments=12); base=mk("o",X,Y); t.check_symptom(DARK,(base,BUG)); cure2=t.try_actions((SET,))
          r=t.try_actions((X,Y),(),expect(o=False) if written else ())
          assert r.hypothesis_status["o"] is REFUTED
          t.check_symptom(c,(h,))
          if unlock: t.try_actions((SET,),(),expect(n=True) if guess is None else ())   # no real prediction, just something
          r=t.try_actions(h.remedy.actions,(),expect(n=guess) if guess is not None else ())
          if ok(t,h) or ok(t,base): print("STANDS",name,cname,"first miss predicted" if written else "first miss unpredicted","guess",guess,"unlock",unlock,"check finds symptom untouched:",c is not Q)
print("1 grid done")
# fuzz: permutations, repeats, order-dependent and independent worlds
bad=stood=lim=0; acts=[SET,X,PLUG]
for seed in range(8000):
    g=random.Random(seed); world=ordered_lamp if seed%2 else respond
    hs=[Hypothesis(f"h{i}","s",g.choice([M,Verdict.TWO_CAUSES]),Remedy(tuple(g.choice(acts) for _ in range(g.choice((1,2,2,3)))))) for i in range(6)]
    t=FakeToolbox(demo_case(),respond=world,experiments=18); cks=[DARK,Q,*W]; last=g.choice(cks); t.check_symptom(last,tuple(hs)); saw=[]
    for _ in range(17):
        if g.random()<.3: last=g.choice(cks); t.check_symptom(last); continue
        a=g.choice(hs).remedy.actions; seen=set(); pr={}
        for h in hs:
            if g.random()<.5 and h.signature not in seen: seen.add(h.signature); pr[h.id]=g.random()<.5
        r=t.try_actions(a,(),expect(**pr)); saw.append((last,a,r.symptom_present))
    for h in hs:
        if any("chosen" in p for p in t.ledger.problems(Proposal(h.implies,(h,BUG),h.id,"b"))): continue
        stood+=1; mine=[(c,p) for c,a,p in saw if a==h.remedy.actions]
        if any(p for c,p in mine): bad+=1
        if last is Q: lim+=1
        elif world(last.steps[0],h.remedy.actions).body[0]["lit"] is not True: bad+=1
print("2 fuzz 8000: stood",stood,"| refuted or not working but standing",bad,"| on the limit query",lim)
