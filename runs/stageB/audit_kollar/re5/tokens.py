import json,glob
o=t=0
for p in glob.glob("runs/stageB/pilot2/batch/*/events.jsonl"):
    for l in open(p):
        e=json.loads(l)
        if e["type"]=="llm": k=e["data"]["tokens"]; o+=k.get("output",0); t+=k.get("thinking",0)
print("output",o,"thinking",t)
for p in glob.glob("runs/stageB/pilot2/batch/k4*/events.jsonl"):
    prev={}
    for l in open(p):
        e=json.loads(l)
        if e["type"]=="prediction" and "rbyo" in p and e["data"]["experiment_id"]=="e4": print("rbyo e4 pred",e["data"]["predictions"])
for p in glob.glob("runs/stageB/pilot2/batch/*/gate.jsonl"):
    if any(x in p for x in("k3b_case-qvte","k3b_case-hzmo","k4_case-wkdu")):
        for l in open(p):
            d=json.loads(l)["data"]
            def f(x,path=""):
                if isinstance(x,dict):
                    for k,v in x.items():
                        if "arm_check" in k or "own_check" in k: print(p.split("/")[-2][:13],path+k,json.dumps(v)[:200])
                        else: f(v,path+k+".")
            f(d)
