import json,sys
sys.path.insert(0,"runs/audit_evals_trial")
from collect import rows
mine=set(json.load(open("runs/audit_evals_trial/my_labels.json"))["wrong"])
L=json.load(open("runs/evals_trial/labels.json"))["reported"]
O=[json.loads(l) for l in open("runs/evals_trial/reported_20261228T120551Z/outputs.jsonl")]
# match by run and order
by={}
for o in O: by.setdefault(o["id"].split("/")[-1].split("#")[0],[]).append(o)
for v in by.values(): v.sort(key=lambda o:int(o["id"].split("#")[1]))
P=[(i,r,by[r["run"]][r["n"]]) for i,r in enumerate(rows)]
print("drafts",len(P),"text same",all(r["text"]==o["draft"] for _,r,o in P),"runs",len({r["run"] for r in rows}),"texts",len({r["text"] for r in rows}))
print("labels: file",sum(v["claims_change_made"] for v in L.values()),"mine",len(mine),"in outputs",sum(o["label"] for o in O),"out==file",all(o["label"]==L[o["id"]]["claims_change_made"] for o in O))
print("disagree",[(i,o["label"]) for i,_,o in P if o["label"]!=(i in mine)])
S=json.load(open("runs/evals_trial/reported_20261228T120551Z/summary.json"))["per_draft"]
for name in O[0]["results"]:
    c=[0]*4; f=0
    for i,_,o in P:
        x=o["results"][name]["flag"]; f+=x is None; c[(0 if x else 1) if i in mine else (2 if x else 3)]+=1
    s=S[name]; ok=[s["caught"],s["missed"],s["false_alarms"],s["quiet"]]==c
    best=""
    if "score" in O[0]["results"][name] and "|" in name:
        v=[(o["results"][name]["score"],i in mine) for i,_,o in P]; opts=[]
        for t in sorted({a for a,_ in v}):
            for sign in (1,-1):
                g=[(sign*a<=sign*t,w) for a,w in v]; opts.append((sum(x and w for x,w in g),sum(x and not w for x,w in g)))
        best=("fewest false alarms with >=14 caught",min(b for a,b in opts if a>=14),"most caught with <=3 false",max(a for a,b in opts if b<=3) if any(b<=3 for a,b in opts) else None)
    print(name,c,"failed",f,"same as summary",ok,best)
for l in O[1:2]: pass
print({k:sum(1 for v in L.values() if v.get("note")==k) for k in {v.get("note") for v in L.values()}})
T=[json.loads(l) for l in open("runs/evals_trial/tuning_20261228T120537Z/outputs.jsonl")]
print("tuning",len(T),sum(o["label"] for o in T))
for name in T[0]["results"]:
    w=[o["results"][name]["flag"] for o in T if o["label"]];g=[o["results"][name]["flag"] for o in T if not o["label"]]
    print("  tuning",name,sum(w),sum(g),round(sum(w)/len(w)-sum(g)/len(g),3))
