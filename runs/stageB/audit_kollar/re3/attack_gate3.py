"""Auditor, round 3: a refuted wrong remedy, reordered or padded, then the limit query. Real copies and gate."""
import sys,tempfile; sys.path[:0]=["src","tests"]
from test_toolbox import *
O=Path(sys.argv[1]); A=Action.server_setting("service.timezone","Asia/Tokyo"); B=Action.server_setting("service.enabletotp","false")
c=lambda p:SymptomCheck("t",(ApiCall("GET",p),),(Condition(0,"body",Op.LEN_EQ,0),))
lab=SeededLab(WORLDS["case-rbyo"])
try:
    case=build_case(lab)
    for label,v,one,two in (("reordered",Verdict.TWO_CAUSES,(A,B),(B,A)),("no-op step added",Verdict.MISCONFIGURATION,(A,),(A,B))):
        f=Path(tempfile.mkdtemp(dir=O,prefix="gate3_"))
        with RunRecord(f/"events.jsonl") as ev, RunRecord(f/"raw.jsonl") as raw, RunRecord(f/"gate.jsonl") as g:
            t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,g,workers=3),budget=Budget(10,2),events=ev,raw=raw)
            o,n=(Hypothesis(i,i,v,Remedy(x)) for i,x in (("o",one),("n",two)))
            t.check_symptom(c("/projects?s=no-such-project"),(o,VERSION)); r=t.try_actions(one,(),(Prediction("o",False),))
            t.check_symptom(c("/projects")); s=t.try_actions(two,(n,),(Prediction("n",False),Prediction("h1",False)))
            p=t.propose_verdict(Proposal(v,(n,VERSION),"n","h1"))
            print(label,"| first miss:",r.symptom_present,"| status",s.hypothesis_status["n"].value,"| gate",p.accepted,[x.value for x in p.failed],f.name,flush=True)
finally: lab.close()
