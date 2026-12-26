"""Auditor: the pilot's check on real copies; the limit is reset by leaving it out instead of writing it. No model, no gate."""
import sys,tempfile; sys.path[:0]=["src","tests"]
from test_toolbox import *
from toolbox.evidence import ONLY_ECHO
O=Path("runs/stageB/audit_kollar/re4"); lab=SeededLab(WORLDS["case-qvte"])
try:
    case=build_case(lab)
    for name,body in (("written",{"limit":0,"position":200,"title":"Doing"}),("left out",{"position":200,"title":"Doing"})):
        f=Path(tempfile.mkdtemp(dir=O,prefix="omit_"))
        with RunRecord(f/"events.jsonl") as ev, RunRecord(f/"raw.jsonl") as raw:
            t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(10,2),events=ev,raw=raw)
            fix=Action.api("POST","/projects/-2/views/20/buckets/15",body); H=Hypothesis("c","x",Verdict.MISCONFIGURATION,Remedy((fix,)))
            ck=SymptomCheck("x",(ApiCall("GET","/projects/-2/views/20/tasks"),),(Condition(0,"body.1.count",Op.EQ,0),Condition(0,"body.1.limit",Op.GT,0)))
            t.check_symptom(ck,(H,VERSION)); t.try_version_or_restart(Action.version("2.4.0"),(),(),(Prediction("h1",False),))
            r=t.try_actions((fix,),(),(Prediction("c",False),))
            print(name,r.symptom_present,r.error,{k:v.value for k,v in r.hypothesis_status.items()},"only-echo note:",r.check_note==ONLY_ECHO,f.name)
finally: lab.close()
