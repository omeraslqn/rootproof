"""Which body fields does the real API require? Untouched copy of an old world; no model."""
import sys
from core import ApiCall
from runner.__main__ import all_worlds
from toolbox import prepare
lab, case = prepare(all_worlds()["case-rbyo"], lambda _: None)
with lab, lab.fresh_copy() as c:
    rq=lambda m,p,b=None: c.request(m,p,b)
    P=next(p["id"] for p in rq("GET","/projects").body if p["id"]>0)
    views=rq("GET",f"/projects/{P}/views").body
    V=next(v["id"] for v in views if v["view_kind"]=="kanban")
    B=rq("GET",f"/projects/{P}/views/{V}/buckets").body[0]["id"]
    T=rq("PUT",f"/projects/{P}/tasks",{"title":"probe"}).body["id"]
    F=rq("PUT","/filters",{"title":"f","filters":{"filter":"done = false"}}); print("filter",F.status); F=F.body["id"]
    full={"title":"n"}
    for m,p,b in [("PUT","/projects",{"title":"n","identifier":"ZZ"}),("POST",f"/projects/{P}",{"title":"n","identifier":"ZY"}),
      ("PUT",f"/projects/{P}/views/{V}/buckets",{"title":"n","limit":0}),("POST",f"/projects/{P}/views/{V}/buckets/{B}",{"title":"n","limit":1,"position":5}),
      ("POST",f"/projects/{P}/views/{V}/buckets/{B}/tasks",{"task_id":T}),("PUT",f"/projects/{P}/tasks",{"title":"n","description":"d"}),
      ("POST",f"/tasks/{T}",{"title":"n","description":"d"}),("POST",f"/tasks/{T}/position",{"project_view_id":V,"position":4}),
      ("PUT","/filters",{"title":"f","filters":{"filter":"done = false"}}),("POST",f"/filters/{F}",{"title":"f","filters":{"filter":"done = false"}}),
      ("POST",f"/projects/{P}/views/{V}",{"title":"n","view_kind":"kanban"})]:
        r=rq(m,p,b); print(m,p.replace(str(P),"p"),"full",r.status, r.body.get("message") if r.status>299 else "")
        for k in b:
            s={x:y for x,y in b.items() if x!=k} or {"zz":1}
            r=rq(m,p,s); print("   without",k,r.status,str(r.body.get("message") if r.status>299 else {x:r.body.get(x) for x in b})[:150])
