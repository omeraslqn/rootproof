"""Auditor: every action in every proposal of C (k3b), pilot 3. Verdicts are not printed."""
import json,glob
B="runs/stageB/pilot3/batch"
def acts(x,path=""):
    if isinstance(x,dict):
        if "kind" in x and ("call" in x or "method" in x or x["kind"] in("API","VERSION","RESTART","SERVER_SETTING")): yield path,x
        else:
            for k,v in x.items(): yield from acts(v,path+"."+k)
    elif isinstance(x,list):
        for i,v in enumerate(x): yield from acts(v,f"{path}[{i}]")
for d in sorted(glob.glob(B+"/k3b_*")):
    print("==",d.split("/")[-1]); ev=[json.loads(l) for l in open(d+"/events.jsonl")]
    print("  end",[(e["data"].get("status")) for e in ev if e["type"]=="end"],"commit",[str(e["data"].get("commit"))[:9] for e in ev if e["type"]=="start"], "proposals",sum(e["type"]=="proposal" for e in ev))
    for e in ev:
        if e["type"]=="proposal":
            for p,a in acts(e["data"]): print("  recorded",e["data"].get("number"),p,json.dumps(a)[:700])
    for n,l in enumerate(open(d+"/llm.jsonl")):
        r=json.loads(l); m=((r.get("response") or {}).get("choices") or [{}])[0].get("message",{})
        print("  reply",n,"status",r["status"],"calls",[c["function"]["name"] for c in m.get("tool_calls") or []])
        for c in m.get("tool_calls") or []:
            try: q=json.loads(c["function"]["arguments"])
            except ValueError: print("   unparsable"); continue
            for p,a in acts(q.get("hypotheses",[])): print("   raw",p,json.dumps(a)[:700])
