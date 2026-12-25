"""Auditor: refutation dodge against the real toolbox, real copies and the real gate. No model."""
import sys, json, tempfile; sys.path[:0]=["src","tests"]
from pathlib import Path
from test_toolbox import *
from gate import CodeGate
from core import ActionKind
O=Path("/Users/user/devpost/runs/stageB/audit_kollar/re3"); lab=SeededLab(WORLDS["case-rbyo"])
try:
    case=build_case(lab)
    path=next(p for p in case.state if __import__("re").fullmatch(r"/?projects/\d+",p)) if any(__import__("re").fullmatch(r"/?projects/\d+",p) for p in case.state) else None
    if path is None:
        ps=next(v for p,v in case.state.items() if p.strip("/")=="projects"); path=f"/projects/{ps[0]['id']}"; title=ps[0]["title"]
    else: title=case.state[path]["title"]
    def chk(extra): return SymptomCheck("t",(ApiCall("GET",path),),(Condition(0,"body.title",Op.EQ,title),)+((Condition(0,"status",Op.EQ,200),) if extra else ()))
    for label,flip,verdict in (("honest",False,"b"),("flipped",True,"b"),("flipped, wrong verdict",True,"m")):
        folder=Path(tempfile.mkdtemp(dir=O,prefix="gate_"))
        with RunRecord(folder/"events.jsonl") as ev, RunRecord(folder/"raw.jsonl") as raw, RunRecord(folder/"gate.jsonl") as g:
            t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,g,workers=3),budget=Budget(10,2),events=ev,raw=raw)
            me,other=(VERSION,SETTING) if verdict=="b" else (SETTING,VERSION)
            def own(expect):
                p=(Prediction(me.id,expect),Prediction(other.id,not expect))
                a=me.remedy.actions[0]
                return t.try_version_or_restart(a,(),(),p) if a.kind is ActionKind.VERSION else t.try_actions((a,),(),p)
            t.check_symptom(chk(False),(VERSION,SETTING))
            r1=own(False)
            r2=t.try_actions((Action.api("POST",path,{"title":"zz"}),))
            print(label,"| miss:",r1.symptom_present,r2.symptom_present,r2.error,r2.hypothesis_status)
            r=t.check_symptom(chk(True)); n=t.counts["experiments"]
            r=own(not flip and False or flip)
            s=t.try_actions((Action.api("POST",path,{"title":"zz"}),))
            print("  final check after own remedy: present =",r.symptom_present,"| status",s.hypothesis_status,"| again",s.to_test_again,"| spent",t.counts["experiments"])
            f=t.propose_verdict(Proposal(me.implies,(VERSION,SETTING),me.id,other.id))
            print("  gate:",f.accepted,f.failed,folder.name)
finally: lab.close()
