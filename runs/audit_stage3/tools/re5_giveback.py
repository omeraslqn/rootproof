"""Round 5: the only remaining free route after a real run is the give-back of a broken answer (5xx, 429, no JSON).
Sweep: which requests break, and does breaking depend on what happened before (an outcome oracle)?"""
import sys, json, collections
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from toolbox import *; from toolbox.tools import _broken
from runner.__main__ import all_worlds
W=all_worlds()
def reqs(ref,c0,c1,b):
    t=f"/tasks/{c0}"; v=b; p=b.split("/")[2]; q="2"
    G=["/info","/user","/users?s=mira","/labels","/notifications","/teams","/tokens","/routes","/webhooks/events","/projects","/projects/2","/projects/999","/avatar/mira","/avatar/nobody","/docs.json","/subscriptions","/backgrounds/unsplash/search","/projects/2/background","/projects/2/shares","/projects/2/users","/projects/2/teams","/projects/2/webhooks","/projects/2/projectusers",t,t+"/comments",t+"/attachments",t+"/attachments/1",t+"/labels",t+"/assignees",t+"/reactions",t+"/relations","/tasks","/tasks/all","/user/settings/totp","/user/settings/totp/qrcode","/user/settings/avatar","/user/timezones","/user/settings/token/caldav","/user/export","/user/export/download",v,v+"/tasks",v+"/buckets",f"/projects/{p}/tasks","/projects/2/duplicate"]
    G+=[f"{v}/tasks?{x}" for x in ("page=-1","page=0","per_page=0","per_page=-1","page=9999999999999999999","filter=xx","filter=id%20in%20","filter=due_date%20%3C%20now%2Fx","filter=due_date%20%3C%20%2799999-01-01%27","filter_timezone=Mars%2FX&filter=due_date%20%3C%20now","sort_by=nope","sort_by=position","order_by=x&sort_by=id","filter=(","filter=title%20like%20%25","s=%25","filter=labels%20in%20a","filter=priority%20%3D%20x","expand=nope","expand=reactions","expand=subtasks","filter=created%20%3E%200000-00-00","filter=bucket_id%20%3D%201")]
    out=[("GET",g,None) for g in G]
    W_=[("PUT",t+"/relations",{"task_id":c0,"other_task_id":c1,"relation_kind":"related"}),("PUT",t+"/relations",{"task_id":c0,"other_task_id":c0,"relation_kind":"subtask"}),("PUT",t+"/assignees",{"user_id":1}),("PUT",t+"/labels",{"label_id":1}),("PUT",t+"/reactions",{"value":"x"}),("PUT",t+"/comments",{"comment":"x"}),("PUT","/subscriptions/task/"+str(c0),{}),("POST",v+f"/buckets/{ref['column']}/tasks",{"task_id":c0}),("POST",v+f"/buckets/{ref['column']}/tasks",{"task_id":999}),("POST",v+f"/buckets/{ref['column']}/tasks",{}),("POST",v+f"/buckets/{ref['column']}/tasks",{"task_id":"x"}),("POST",v+f"/buckets/{ref['column']}",{"title":"x","limit":-1}),("POST",v+f"/buckets/{ref['column']}",{"title":"x","limit":10**30}),("POST",t+"/position",{"project_view_id":ref["view"],"position":1e308}),("POST",t+"/position",{"project_view_id":99,"position":0}),("POST","/tasks/bulk",{"task_ids":[c0],"title":"x"}),("POST","/tasks/bulk",{"task_ids":[]}),("PUT","/projects/2/tasks",{"title":"x","bucket_id":999}),("PUT","/projects/2/tasks",{"title":""}),("PUT","/projects",{"title":"x","identifier":"TOOLONGIDENTIFIER"}),("PUT","/filters",{"title":"x","filters":{"filter":"xx"}}),("PUT","/projects/2/duplicate",{}),("PUT","/projects/2/shares",{"right":0}),("PUT","/projects/2/teams",{"team_id":9}),("DELETE",v+f"/buckets/{ref['column']}",None),("DELETE",t,None),("DELETE",t,None),("POST","/notifications",{}),("POST","/user/settings/avatar",{"avatar_provider":"x"}),("PUT","/user/settings/avatar/upload",{}),("PUT",t+"/attachments",{}),("PUT","/projects/2/backgrounds/upload",{}),("POST","/projects/2/backgrounds/unsplash",{"id":"x"}),("PUT","/user/export/request",{"password":"x"}),("POST","/user/export/request",{"password":"x"}),("PUT",v+"/buckets",{"title":None}),("POST","/tasks/99999",{"title":"x"}),("POST",t,{"title":"x","due_date":"bad"}),("POST",t,{"title":"x","project_id":999})]
    return out+W_+W_[:7]
for cid in ("case-qvte","case-hzmo"):
    with SeededLab(W[cid]) as lab:
        ref=lab.refs; b=ref["board"]; c=ref["cards"]; mv=f"{b}/buckets/{ref['column']}/tasks"; res={}
        for state in ("untouched","limit raised + moved"):
            for rep in (1,2):
                with lab.fresh_copy() as k:
                    if state!="untouched": k.request("POST",f"{b}/buckets/{ref['column']}",{"title":"Doing","position":200,"limit":0})
                    s=k.request("POST",mv,{"task_id":c[0]}).status
                    d={}
                    for i,(m,p,body) in enumerate(reqs(ref,c[0],c[1],b)):
                        try: r=k.request(m,p,body); d[i,m,p]=(_broken(r),r.status)
                        except Exception as e: d[i,m,p]=(f"EXC {type(e).__name__}",0)
                    res[state,rep]=d; print(cid,state,"move ->",s,"requests",len(d),"broken",sum(bool(x[0]) for x in d.values()))
        ks=res["untouched",1]; vals=list(res.values())
        print(" broken anywhere:",[(q[1],q[2],[v[q][0] for v in vals]) for q in ks if any(v[q][0] for v in vals)])
        print(" OUTCOME DEPENDENT:",[(q[1],q[2],[v[q] for v in vals]) for q in ks if len({bool(v[q][0]) for v in vals})>1])
