"""Round 6: names in gate feedback under every verdict label (same remedy), and proposal give-back. Real gate, real copies."""
import sys, json, tempfile, collections
from dataclasses import replace
from pathlib import Path
R="/Users/user/devpost"; sys.path[:0]=[R+"/src",R+"/scripts"]
import cap2
from core import *; from toolbox import *; from toolbox.tools import _feedback
from gate import CodeGate
from verify_gate import WORLDS, MAKERS, build
T=Path(tempfile.mkdtemp()); V=(Verdict.SOFTWARE_BUG,Verdict.MISCONFIGURATION,Verdict.TWO_CAUSES)
WANT={"W2":["harm: also changes an unrelated board","harm: also drags"],"W3":["partial project body + position","partial project body + 2.4.0"],"W5":["harm: also changes unrelated","settings reset by omission"],"W4":[],"W1":["limit removed"]}
def touch(a):
    b=a.call.body
    for k in ("title","name"):
        if isinstance(b,dict) and isinstance(b.get(k),str): return Action.api(a.call.method,a.call.path,{**b,k:b[k]+" Z"})
for w in sys.argv[1:]:
    with SeededLab(WORLDS[w]) as lab:
        case=build_case(lab); G=CodeGate(lab,None); Q=[]
        trials=MAKERS[w](lab)
        for t in trials:
            if any(t.name.startswith(x) for x in WANT[w]): Q.append((t.name,t))
            if t.accept and t.name.startswith("correct"):
                r=[(touch(a) if a.call else None) or a for a in t.remedy]
                if tuple(r)!=tuple(t.remedy): Q.append((t.name+" + renamed on the way",replace(t,remedy=tuple(r))))
        for n,t in Q:
            for v in V:
                try:
                    p,_=build(replace(t,verdict=v,rival_implies=None,ledger="none"),lab); res=G.evaluate(case,p,None)
                except Exception as e: print(w,n,v.value,"EXC",type(e).__name__,str(e)[:80]); continue
                f=_feedback(res,1); print(w,"|",n,"|",v.value,"|",[c.value for c in f.failed],"| changed",f.changed_fields,"| unneeded",f.unneeded_fields,"| all failed",[c.code.value for c in res.checks if not c.passed],flush=True)
