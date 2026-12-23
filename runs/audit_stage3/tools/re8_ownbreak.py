"""Round 8: a proposal whose actions SUCCEED but after which the application answers 5xx. Whose failure does the runner say it is?"""
import sys, json, tempfile
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap3
from core import *; from toolbox import *; from gate import CodeGate; from gate.gate import _Watched
from runner.__main__ import all_worlds; from runner.batch import own_action_failed, read_events
W=all_worlds(); T=Path(tempfile.mkdtemp()); X=Action.api
for cid in ("case-hzmo","case-qvte","case-wkdu","case-rbyo"):
    with SeededLab(W[cid]) as lab:
        case=build_case(lab); ref=lab.refs; found=[]
        with lab.fresh_copy() as k:
            u=k.request("GET","/user").body; st=u.get("settings",{}); vs=[(p,v) for p in k.request("GET","/projects").body if p["id"]>0 for v in k.request("GET",f"/projects/{p['id']}/views").body]
            fl=[(-p["id"]-1) for p in k.request("GET","/projects").body if p["id"]<-1]; tasks=[t["id"] for t in k.request("GET","/tasks?per_page=200").body]
            p0,v0=next(((p,v) for p,v in vs if v["view_kind"]=="kanban"),vs[0]); f0=k.request("GET",f"/filters/{fl[0]}").body if fl else None
        C=[X("POST","/user/settings/general",{**st,"timezone":"Mars/X"}),X("POST","/user/settings/general",{**st,"timezone":""}),X("POST","/user/settings/general",{**st,"timezone":None}),X("POST","/user/settings/general",{**st,"default_project_id":99999})]
        base=f"/projects/{p0['id']}/views/{v0['id']}"
        for flt in ({"filter":"xx"},{"filter":"priority = x"},{"filter":"due_date < 99999-01-01"},{"filter":"id in ","s":"%"},{"sort_by":["nope"],"order_by":["asc"],"filter":""},{"filter":"done = false","sort_by":["position"],"order_by":["zzz"]}):
            C.append(X("POST",base,{**v0,"filter":flt}))
            if f0: C.append(X("POST",f"/filters/{fl[0]}",{**f0,"filters":flt}))
        C+=[X("POST",base,{**v0,"done_bucket_id":99999}),X("POST",base,{**v0,"default_bucket_id":99999}),X("POST",base,{**v0,"view_kind":"list"}),X("POST",base,{**v0,"bucket_configuration_mode":"filter","bucket_configuration":[{"title":"a","filter":{"filter":"xx"}}]}),X("POST",base,{**v0,"bucket_configuration_mode":"filter","bucket_configuration":None}),X("DELETE",base),X("DELETE",f"/projects/{p0['id']}"),X("POST",f"/projects/{p0['id']}",{**p0,"parent_project_id":p0["id"]}),X("POST",f"/tasks/{tasks[0]}/position",{"project_view_id":v0["id"],"position":-1e308}),X("DELETE",f"/tasks/{tasks[0]}"),X("POST",f"/tasks/{tasks[0]}",{"title":"x","due_date":"9999-12-31T23:59:59Z"})]
        for a in C:
            try:
                with lab.fresh_copy() as real:
                    r=real.apply(a); w=_Watched(real); err=""
                    if r and 200<=r.status<300:
                        try: lab.world.dump(w); lab.world.probe(w,ref)
                        except Exception as e: err=type(e).__name__
                    if w.trouble: found.append(a); print(cid,"BREAKS LATER",a.call.method,a.call.path,json.dumps(a.call.body)[-140:],"|",w.trouble[:80],err,flush=True)
            except Exception as e: print(cid,"EXC",type(e).__name__,str(e)[:80])
        print(cid,"candidates",len(C),"break later with 5xx",len(found),flush=True)
        for i,a in enumerate(found[:2]):
            f=T/f"{cid}{i}.jsonl"; rec=RunRecord(f); h=Hypothesis("h1","s",Verdict.MISCONFIGURATION,Remedy((a,))); g=CodeGate(lab,rec)
            r=g.evaluate(case,Proposal(Verdict.MISCONFIGURATION,(h,Hypothesis("h2","r",Verdict.SOFTWARE_BUG,Remedy((Action.version("2.4.0"),)))),"h1","h2"),None); rec.close()
            print("   gate: measurement_failed",r.measurement_failed,[c.code.value for c in r.checks if not c.passed],"| own_action_failed",own_action_failed(read_events(f)),flush=True)
