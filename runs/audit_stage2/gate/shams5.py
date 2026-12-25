"""The two shams, three times each, fresh gate and fresh seed every time; all three verdict-relevant forms."""
import sys; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
from attack import *
from verify_gate import MAKERS, build
for key,name in (('W1','sham: limit 4'),('W4','sham: server UTC')):
    for i in range(3):
        with SeededLab(WORLDS[key]) as lab, RunRecord(OUT/stamp/('sham_%s_%d.jsonl'%(key,i))) as rec:
            t=next(t for t in MAKERS[key](lab) if t.name==name); prop,led=build(t,lab); res=CodeGate(lab,rec,3).evaluate(build_case(lab),prop,led)
            print(key,name,i+1,'ACCEPT' if res.accepted else 'reject',[c.code.value for c in res.checks if not c.passed],[c.value for c in res.feedback(1).failed],flush=True)
