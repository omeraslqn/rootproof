"""Auditor: a harmful remedy whose damage makes one condition false and another unreadable. Real copies, real gate."""
import sys,tempfile; sys.path[:0]=["src","tests"]
from test_toolbox import *
from core.types import ApiCall as AC
O=Path(sys.argv[1]); C=lambda p,o,v:Condition(0,p,o,v)
lab=SeededLab(WORLDS["case-rbyo"])
try:
    case=build_case(lab)
    ps=case.state["/projects"]; ps=ps.get("summary",ps) if isinstance(ps,dict) else ps
    print([(i,p.get("id"),p.get("title")) for i,p in enumerate(ps)])
    real=[(i,p) for i,p in enumerate(ps) if p["id"]>0]; n=len(ps); last=n-1
    tgt=real[1][1]
    chk=SymptomCheck("t",(AC("GET","/projects"),),(C("body",Op.LEN_EQ,n),C("body.1.id",Op.EQ,2)))
    D=Action.api("DELETE",f"/projects/{tgt['id']}")
    slip=SymptomCheck("s",(AC("GET","/projects"),),(C("body",Op.LEN_EQ,n),C("body.0.titel",Op.EQ,"x")))
    err=SymptomCheck("e",(AC("GET",f"/projects/{tgt['id']}"),),(C("body.title",Op.EQ,tgt["title"]),C("body.id",Op.EQ,tgt["id"])))
    f=Path(tempfile.mkdtemp(dir=O,prefix="vanish_"))
    with RunRecord(f/"events.jsonl") as ev, RunRecord(f/"raw.jsonl") as raw, RunRecord(f/"gate.jsonl") as g:
        t=ArmToolbox(lab=lab,case=case,gate=CodeGate(lab,g,workers=2),budget=Budget(10,2),events=ev,raw=raw)
        d=Hypothesis("d","d",Verdict.MISCONFIGURATION,Remedy((D,)))
        r=t.check_symptom(slip,(d,VERSION)); print("slip untouched:",r.symptom_present,r.charged,r.error[:150] if r.error else None)
        r=t.check_symptom(err); print("object check:",r.symptom_present)
        r=t.try_actions((D,)); print("deleted object, 404:",r.symptom_present,(r.error or "")[:120])
        r=t.check_symptom(chk,(d,VERSION)); print("list check:",r.symptom_present,r.error)
        r=t.try_version_or_restart(VERSION.remedy.actions[0],(),(),(Prediction(VERSION.id,False),)); print("version:",r.symptom_present,dict(r.hypothesis_status))
        r=t.try_actions((D,),(),(Prediction("d",False),)); print("  data",str(r.reads.get("data_changes"))[:300],[x.status for x in r.action_responses],(r.error or "")[:160]); print("delete:",r.symptom_present,{k:v.value for k,v in r.hypothesis_status.items()},r.refuted_by,r.check_note[:60])
        p=t.propose_verdict(Proposal(Verdict.MISCONFIGURATION,(d,VERSION),"d",VERSION.id)); print("gate:",p.accepted,[x.value for x in p.failed],f.name)
finally: lab.close()
