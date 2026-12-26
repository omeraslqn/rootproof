import json,glob,os
B="runs/stageB/pilot2/batch"; o=th=0
def ev(d): return [json.loads(l) for l in open(f"{B}/{d}/events.jsonl")]
for d in sorted(os.listdir(B)):
    if not os.path.exists(f"{B}/{d}/events.jsonl"): continue
    regs={}
    for e in ev(d):
        x=e["data"]
        if e["type"]=="llm":
            u=x.get("usage") or (x.get("answer") or {}).get("usage") or {}
            last=(u,list(x)); o+=u.get("output_tokens",u.get("output",0)) or 0; th+=u.get("thinking_tokens",u.get("thinking",0)) or 0
    print(d[:14],[ (json.loads(l).get("data") or json.loads(l)) .keys() for l in open(f"{B}/{d}/gate.jsonl")][:1] if os.path.exists(f"{B}/{d}/gate.jsonl") else None)
print("usage example",last,"sum",o,th)
for d in os.listdir(B):
    if d.startswith("k4_case-rbyo"):
        for e in ev(d):
            if e["type"]=="prediction": print(json.dumps(e)[:300])
    if d.startswith(("k4_case-","k3b_case-rbyo","k3b_case-wkdu","k3b_case-hzmo")):
        for e in ev(d):
            if e["type"]=="gate_feedback": print(d[:13],json.dumps(e)[:420])
