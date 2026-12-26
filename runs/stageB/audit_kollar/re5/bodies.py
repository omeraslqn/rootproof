"""Auditor: request bytes of traced_chat, from recorded pilot-2 requests, to a stub on 127.0.0.1."""
import sys,json,glob,hashlib,threading,tempfile,os
from http.server import *
from llm import LLMClient; from llm import tracing
got=[]
class H(BaseHTTPRequestHandler):
    def do_POST(s):
        got.append(s.rfile.read(int(s.headers["Content-Length"])))
        b=json.dumps({"choices":[{"message":{"role":"assistant","content":"x"},"finish_reason":"stop"}],"usage":{"prompt_tokens":5,"completion_tokens":2,"total_tokens":10}}).encode()
        s.send_response(200); s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(*a): pass
srv=ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
rows=[json.loads(l)["request"] for p in sorted(glob.glob("runs/stageB/pilot2/batch/*/llm.jsonl")) for l in open(p)]
d=tempfile.mkdtemp(); pv,tr=tracing.start_tracing("t",None,d+"/s.jsonl"); same=0
for q in rows:
    c=LLMClient("local",base_url=f"http://127.0.0.1:{srv.server_port}/v1",model=q["model"],reasoning_effort=q.get("reasoning_effort"))
    k={"tool_choice":q["tool_choice"]} if "tool_choice" in q else {}
    tracing.traced_chat(tr,c,q["messages"],q.get("tools"),**k); same+=json.loads(got[-1])==q
pv.shutdown()
print(tracing.__file__.split("/")[-4:],len(rows),"requests, same content as recorded:",same,"sha",hashlib.sha256(b"\n".join(got)).hexdigest())
a=[json.loads(l)["span"]["attributes"] for l in open(d+"/s.jsonl")]
print(sorted({k for x in a for k in x})); print({x.get("gen_ai.request.parameters") for x in a})
