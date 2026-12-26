"""Auditor: honest predictions only (own remedy removes it; parts and rivals leave it when that is true)."""
import sys; sys.argv=["x"]; exec(open("runs/stageB/audit_kollar/re5/fuzz.py").read().split("new=Counter()")[0])
def run2(seed,on):
    ft.decided_part=real if on else (lambda *_:None)
    g=random.Random(seed); kind=("bug","setting","both")[seed%3]
    t=FakeToolbox(demo_case(),respond=app(kind),changes=chg,experiments=60); t.check_symptom(g.choice(checks),tuple(hs)); st=[]
    for _ in range(10):
        if g.random()<.3: t.check_symptom(g.choice(checks))
        else:
            h=g.choice(hs); a=h.remedy.actions; c=tuple(x for x in a if x is not NEW); guess=expect(**{h.id:False})
            t.try_version_or_restart(NEW,c,(),guess) if NEW in a else t.try_actions(a,(),guess)
        rv=lambda h:next(x for x in hs if x.implies is not h.implies)
        st.append((dict(t.ledger.status),{h.id for h in hs if not any("chosen" in p for p in t.ledger.problems(Proposal(h.implies,(h,rv(h)),h.id,rv(h).id)))},t.ledger._current))
    return kind,st
ref=Counter(); why=Counter(); prop=Counter()
for s in range(9000):
    k,a=run2(s,True); _,b=run2(s,False)
    for (x,px,cx),(y,py,_) in zip(a,b):
        ref["new"]+=x[k] is REFUTED; ref["old"]+=y[k] is REFUTED
        if x[k] is REFUTED and y[k] is not REFUTED: why[cx[-150:]]+=1
        for i in px-py: prop[(k,i)]+=1
        prop["right lost"]+=k in py-px
print("steps where the right explanation is REFUTED",dict(ref)); print(why.most_common(6)); print("newly proposable",dict(prop))
