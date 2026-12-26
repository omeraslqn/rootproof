import json,glob
for d in sorted(glob.glob("runs/stageB/pilot3/batch/k*_*")):
    ev=[json.loads(l) for l in open(d+"/events.jsonl")]; n=d.split("/")[-1][:13]
    for e in ev:
        if e["type"]=="reply": print(n,"REPLY",json.dumps(e["data"],ensure_ascii=False)[:1100])
    kinds={}
    for e in ev: kinds[e["type"]]=kinds.get(e["type"],0)+1
    llm=[json.loads(l) for l in open(d+"/llm.jsonl")]
    calls=sum(len(((r.get("response") or {}).get("choices") or [{}])[0].get("message",{}).get("tool_calls") or []) for r in llm)
    sp=[json.loads(l)["span"]["name"] for l in open(d+"/spans.jsonl")]
    print(n,"events",kinds,"| http",len(llm),"tool calls",calls,"tool spans",sum(s.startswith("tool") for s in sp),"llm spans",sum(s.startswith("llm") for s in sp),"trace_checks",[json.loads(l).get("confirmed") for l in open(d+"/trace_checks.jsonl")] if glob.glob(d+"/trace_checks.jsonl") else None)
