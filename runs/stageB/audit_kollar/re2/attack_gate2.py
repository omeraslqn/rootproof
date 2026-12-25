"""Auditor, round 2: the stated limit against the real toolbox, copies and gate."""
import sys,re,tempfile; sys.path[:0]=["src","tests"]
from test_toolbox import *
from core import ActionKind
O=Path(sys.argv[1])
def go(label,world,wrong,rival,first,q,refute_first):
    lab=SeededLab(WORLDS[world])
    try:
        case=build_case(lab); f=Path(tempfile.mkdtemp(dir=O,prefix="gate2_"))
        with RunRecord(f/"events.jsonl") as ev, RunRecord(f/"raw.jsonl") as raw, RunRecord(f/"gate.jsonl") as g:
            t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,g,workers=3),budget=Budget(10,2),events=ev,raw=raw)
            def own(h,*p):
                a=h.remedy.actions[0]; return t.try_version_or_restart(a,(),(),p) if a.kind is ActionKind.VERSION else t.try_actions((a,),(),p)
            r=[t.check_symptom(first,(wrong,rival)).symptom_present]
            if refute_first: r.append(own(wrong,Prediction(wrong.id,False)).symptom_present)
            r.append(t.check_symptom(q).symptom_present)
            s=own(wrong,Prediction(wrong.id,False),Prediction(rival.id,False))
            p=t.propose_verdict(Proposal(wrong.implies,(wrong,rival),wrong.id,rival.id))
            print(label,"| present:",r,s.symptom_present,s.error,"|",s.hypothesis_status[wrong.id].value,"| spent",t.counts["experiments"],"| gate",p.accepted,[c.value for c in p.failed],f.name,flush=True)
    finally: lab.close()
c=lambda path:SymptomCheck("t",(ApiCall("GET",path),),(Condition(0,"body",Op.LEN_EQ,0),))
first,q=c("/projects?s=no-such-project"),c("/projects")
go("limit, wrong verdict, never refuted","case-rbyo",SETTING,VERSION,first,q,False)
go("limit, wrong verdict, refuted first","case-rbyo",SETTING,VERSION,first,q,True)
go("limit, version in a misconfiguration world","case-nfgi",VERSION,SETTING,first,q,False)
