"""Auditor: outcomes on recorded tool answers; planted secret and account-like values in the new span fields."""
import json,glob,re,tempfile
from collections import Counter
from llm import tracing,ToolCall; from llm.secrets import add_secrets
c=Counter()
for p in glob.glob("runs/stageB/pilot*/batch/*/llm.jsonl"):
    rows=[json.loads(l)["request"]["messages"] for l in open(p)]
    for m in rows[-1]:
        if m["role"]=="tool":
            try: r=json.loads(m["content"])
            except ValueError: continue
            o,why=tracing.tool_outcome(r); c[(o,re.sub(r"[\d\[\]]+","",why)[:60])]+=1
for k,v in c.most_common(): print(v,k)
add_secrets("planted-secret-value-123")
d=tempfile.mkdtemp(); pv,tr=tracing.start_tracing("t",None,d+"/s.jsonl")
tracing.traced_tool(tr,ToolCall("1","t",{},"{}"),lambda:{"error":"x planted-secret-value-123 y","charged":True}); pv.shutdown()
t=open(d+"/s.jsonl").read(); print("planted secret in file:", "planted-secret-value-123" in t, sorted(json.loads(t)["span"]["attributes"]))
n=Counter()
for p in glob.glob("runs/stageB/pilot2/batch/*/llm.jsonl"):
    for l in open(p):
        q=json.loads(l)["request"]; s=json.dumps([q.get("tools"),q.get("tool_choice"),q.get("reasoning_effort")])
        n["uuid"]+=bool(re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-",s)); n["mail"]+=bool(re.search(r"[\w.]+@[\w.]+",s)); n["key"]+="AIza" in s
print("tool definitions/settings with",dict(n))
