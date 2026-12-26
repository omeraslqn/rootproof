import json,glob
B="runs/stageB/pilot2/batch"
import os
tot=[0,0]
for d in sorted(os.listdir(B)):
    p=f"{B}/{d}/events.jsonl"
    if not os.path.exists(p): continue
    ev=[json.loads(l) for l in open(p)]
    print("==",d,sorted({e.get("kind") or e.get("type") or e.get("event") for e in ev}))
    s=json.dumps(ev)
    for e in ev:
        def walk(x):
            if isinstance(x,dict):
                for k,v in x.items():
                    if k in("output_tokens","completion_tokens") and isinstance(v,int): tot[0]+=v
                    if k in("thinking_tokens","reasoning_tokens") and isinstance(v,int): tot[1]+=v
                    walk(v)
            elif isinstance(x,list):
                for v in x: walk(v)
        walk(e)
        data=e.get("data",e); r=data.get("result") if isinstance(data,dict) else None
        if isinstance(r,dict) and "experiment_id" in r and any(w in d for w in("rbyo","qvte","wkdu","hzmo","nfgi")) and d.startswith("k4"):
            print(" ",r["experiment_id"],"present",r["symptom_present"],"chg",r.get("charged"),{k:v for k,v in r["hypothesis_status"].items()},(r.get("error") or "")[:110],[a.get("setting") or a.get("version") or (a.get("call")or{}).get("path") for a in r.get("actions",[])])
print("tokens",tot)
