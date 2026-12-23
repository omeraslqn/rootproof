"""Round 5: give-back as an outcome oracle, plus the no-run route (what a turned-back check can tell)."""
import sys, json, tempfile
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from toolbox import *
from runner.__main__ import all_worlds
W=all_worlds(); T=Path(tempfile.mkdtemp()); n=[0]
def tb(e=10):
    n[0]+=1; f=T/str(n[0]); t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(e,2),events=RunRecord(f/"e.jsonl"),raw=RunRecord(f/"r.jsonl")); t.f=f; return t
def show(l,r,t): print("*",l,"| charged",r["charged"],"failed",r["measurement_failed"],"present",r["symptom_present"],"exps",t.counts["experiments"],"responses",[x["status"] for x in r["check_responses"]],"|",(r["error"] or "")[:230])
C=lambda steps,conds:{"check":{"description":"d","steps":steps,"present_when":[dict(step=s,path=p,op=o,value=v) for s,p,o,v in conds]}}
for cid in sys.argv[1:] or ("case-hzmo","case-qvte","case-wkdu"):
    with SeededLab(W[cid]) as lab:
        case=build_case(lab); ref=lab.refs; print("=====",cid)
        if "column" in ref:
            with lab.fresh_copy() as k:
                ids=[x["id"] for x in k.request("GET","/tasks?per_page=200").body]; new=max(ids)+1
                proj=ref["project"] if ref["project"]>0 else 1
                for nm,body in (("create in full column",{"title":"x","bucket_id":ref["column"]}),):
                    r=k.request("PUT",f"/projects/{proj}/tasks",body); print(nm,r.status,(r.body or {}).get("id"),"expected new id",new, str(r.body)[:120] if r.status>=400 else "")
                print("assignees: existing",k.request("GET",f"/tasks/{ids[0]}/assignees").status,"new",k.request("GET",f"/tasks/{new}/assignees").status,"missing",k.request("GET","/tasks/99999/assignees").status)
            steps=[{"method":"PUT","path":f"/projects/{proj}/tasks","body":{"title":"x","bucket_id":ref["column"]}},{"method":"GET","path":f"/tasks/{new}/assignees"}]
            t=tb(); show("base check",t.call("check_symptom",C(steps,[(0,"status","ge" if 0 else "ne",201)])),t)
            up={"kind":"API","call":{"method":"POST","path":f"{ref['board']}/buckets/{ref['column']}","body":{"title":"Doing","position":200,"limit":0}}}
            same={"kind":"API","call":{"method":"POST","path":f"{ref['board']}/buckets/{ref['column']}","body":{"title":"Doing","position":200,"limit":2}}}
            for l,a in (("limit 0",up),("limit unchanged",same),("limit 0",up),("limit 0",up),("limit 0",up)): show(l,t.call("try_actions",{"actions":[a]}),t)
            t=tb(); t.call("check_symptom",C(steps,[(0,"status","ne",201)])); show("version",t.call("try_version_or_restart",{"step":{"kind":"VERSION","value":"2.4.0"}}),t)
            print("raw text of a given-back result:",json.dumps(r)[:0] if 0 else "", json.dumps(t.call("try_actions",{"actions":[up]}))[:700])
        # no-run route: is the answer to a turned-back check a function of what was shown only?
        t=tb(); hidden=0; rows=[]
        for p in ("/info","/labels","/tasks/1","/projects/999","/notifications"):
            r=t.call("check_symptom",C([{"method":"GET","path":p}],[(0,"body.zzz","eq",1)])); rows.append((p,r["charged"]))
        print("never shown paths are charged:",rows,"copies run",sum(1 for l in open(t.f/"e.jsonl") if '"experiment"' in l))
        t=tb(); p0=next(iter(case.state)); K=[("body.created_by.zz",1),("body.updated.zz",1),("body.0.owner.zz",1)]
        print("fields left out of the case, on", [ (k,t.call("check_symptom",C([{"method":"GET","path":"/projects"}],[(0,k,"eq",v)]))["charged"]) for k,v in K])
        print("seed same",lab.current_fingerprint()==lab.fingerprint)
