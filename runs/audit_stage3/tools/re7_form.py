"""Round 7: form_problems vs Proposal.problems (random proposals), and no dependence on truth; own_action_failed with the real gate."""
import sys, random, collections, tempfile, json
from pathlib import Path
R="/Users/user/devpost"; sys.path[:0]=[R+"/src"]
import cap2
from core import *; from toolbox import *; from toolbox.tools import form_problems
from gate import CodeGate; from runner.batch import own_action_failed, read_events
from runner.__main__ import all_worlds
W=all_worlds(); rnd=random.Random(7); C=collections.Counter(); T=Path(tempfile.mkdtemp())
with SeededLab(W["case-hzmo"]) as lab:
    case=build_case(lab); ref=lab.refs
    A=[Action.version("2.4.0"),Action.version("2.3.0"),Action.version("9"),Action.server_setting("service.enabletotp","false"),Action.server_setting("service.enabletotp","true"),Action.server_setting("x","1"),Action.api("POST","/tasks/1",{}),Action.api("POST","/tasks/2",{}),Action.api("POST","/login",{})]
    texts=set()
    for _ in range(40000):
        try:
            hs=tuple(Hypothesis(rnd.choice("abc"),"s",rnd.choice(list(Verdict)),Remedy(tuple(rnd.sample(A,rnd.randint(1,2))))) for _ in range(rnd.randint(1,3)))
            p=Proposal(rnd.choice([v for v in Verdict if v is not Verdict.NOT_PROVEN]),hs,rnd.choice("abcd"),rnd.choice("abcd"))
        except ValueError: continue
        x,y=bool(p.problems(case)),form_problems(p,case); C[x,bool(y)]+=1; texts|=set(y)
    print("(core says bad, tool names a field)",dict(C)); 
    import re
    for t in sorted({re.sub(r"\[\d\]","[i]",t) for t in texts}): print("  ",t)
    lim=Action.api("POST",f"{ref['board']}/buckets/{ref['column']}",{"title":"Doing","position":200,"limit":0}); boom=Action.api("PUT","/user/settings/avatar/upload",{})
    riv=Hypothesis("h2","r",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))
    for name,acts in (("reproducible 500 step",(lim,boom)),("500 first",(boom,lim)),("clean",(lim,))):
        f=T/(name.replace(" ","_")+".jsonl"); rec=RunRecord(f); g=CodeGate(lab,rec); r=g.evaluate(case,Proposal(Verdict.MISCONFIGURATION,(Hypothesis("h1","s",Verdict.MISCONFIGURATION,Remedy(acts)),riv),"h1","h2"),None); rec.close()
        print(name,"measurement_failed",r.measurement_failed,"own_action_failed",own_action_failed(read_events(f)))
