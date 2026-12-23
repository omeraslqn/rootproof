"""Round 8: dress rehearsal through the real command line. SCRIPTED model (replays K1's records), fake trace server, fake clock.
Real arms, toolbox, gate, scorer, Vikunja copies. Not a result: the K2-K4 answers are copied from K1."""
import sys, json, gzip, threading, time, collections, functools, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
R="/Users/user/devpost"; sys.path[:0]=[R+"/src"]
import cap3
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
import runner.__main__ as M, runner.batch as B
from runner.quota import QuotaLedger
from runner.llm import CountingClient
OUT=Path(sys.argv[1])/"main"; KEYS={"GEMINI_API_KEY":"FAKEgem/k3y+ab==1234","FI_API_KEY":"FAKEfi-api-0987654321","FI_SECRET_KEY":"FAKEfi/secret+zz==77"}
CLK=[1_798_012_800.0+3600]; spans=collections.defaultdict(list); bodies=[]; turns=collections.Counter(); hide=set(); http=collections.Counter(); faults={}
def k1(case):
    f=max((OUT).glob(f"k1_{case}_r1_*")); ev=[json.loads(l) for l in open(f/"events.jsonl")]; calls=[]; prop=None
    for e in ev:
        d=e["data"]
        if e["type"]=="prediction":
            t=d["tool"]; a={"hypotheses":d["hypotheses"]}
            if t=="check_symptom": a["check"]=d["check"]
            else:
                a|={"predictions":d["predictions"],"reads":d["reads"]}
                if t=="try_actions": a["actions"]=d["actions"]
                else: a|={"step":d["actions"][-1],"config_actions":d["actions"][:-1]}
            calls.append((t,a))
        if e["type"]=="proposal": prop=d["proposal"]
    return calls,{**{k:v for k,v in prop.items() if v is not None},"draft_reply":"draft "+KEYS["GEMINI_API_KEY"]}
def answer(run):
    arm,case=run.split("_")[:2]; n=turns[run]; turns[run]+=1; calls,prop=k1(case)
    if arm=="k4" and n<len(calls): name,args=calls[n]
    else: name,args="propose_verdict",prop
    if (arm,case)==("k2","case-hzmo"):
        args={**args,"verdict":"SOFTWARE_BUG","hypotheses":[{**h,"implies":"SOFTWARE_BUG" if h["id"]==args["chosen_id"] else "MISCONFIGURATION"} for h in args["hypotheses"]]}
    return {"choices":[{"message":{"role":"assistant","content":"key "+KEYS["FI_SECRET_KEY"],"tool_calls":[{"id":f"c{n}","type":"function","function":{"name":name,"arguments":json.dumps(args)}}]},"finish_reason":"tool_calls"}],"usage":{"prompt_tokens":900,"completion_tokens":90,"total_tokens":1100}}
class H(BaseHTTPRequestHandler):
    def out(s,st,b,ct="application/json"): s.send_response(st); s.send_header("Content-Type",ct); s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_POST(s):
        b=s.rfile.read(int(s.headers["Content-Length"]))
        if s.path.endswith("/chat/completions"):
            run=s.path.split("/")[2]; http[run]+=1; key="_".join(run.split("_")[:2]); q=faults.get(key,[]); st=q.pop(0) if q else 200
            if st=="empty": return s.out(200,b'{"choices": []}')
            if st!=200: return s.out(st,json.dumps({"error":{"message":f"no {KEYS['GEMINI_API_KEY']}"}}).encode())
            return s.out(200,json.dumps(answer(run)).encode())
        if s.headers.get("Content-Encoding")=="gzip": b=gzip.decompress(b)
        bodies.append(b)
        if "trace" in s.path:
            r=ExportTraceServiceRequest(); r.ParseFromString(b)
            for a in r.resource_spans:
                for c in a.scope_spans:
                    for x in c.spans: spans[x.trace_id.hex()].append(x)
            return s.out(200,b"","application/x-protobuf")
        s.out(200,b"{}")
    def do_GET(s):
        t=s.path.strip("/").split("/")[-1].replace("-",""); L=spans.get(t,[])
        if not L or any(x.name.startswith(h) for x in L for h in hide): return s.out(404,b"{}")
        s.out(200,json.dumps({"result":[{"observation_span":{"id":x.span_id.hex(),"name":x.name}} for x in L]}).encode())
    def log_message(s,*a): pass
srv=ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); base=f"http://127.0.0.1:{srv.server_port}"
M.dotenv_values=lambda p:{**KEYS,"FI_BASE_URL":base,"FI_TRACES_URL":base}
M.LEDGER=OUT.parent/"q.jsonl"; M.QuotaLedger=lambda p:QuotaLedger(p,lambda:CLK[0],lambda s:CLK.__setitem__(0,CLK[0]+s))
M.CountingClient=lambda prov,api_key,log_path,ledger,run,cap:CountingClient("local",base_url=f"{base}/run/{run.split('/')[-1]}/v1".replace("/run/","/"+"run/"),log_path=log_path,ledger=ledger,run=run,cap=cap)
B.check_trace=functools.partial(B.check_trace,timeout_s=2,poll_s=.3)
cmd=["run","--out",str(OUT),"--repeats","1"]
faults.update({"k3_case-qvte":[503,503],"k3_case-wkdu":["empty"],"k4_case-rbyo":[200,200,429]}); hide.add("k4_case-nfgi")
def go(label,c): t=time.time(); print("#####",label,flush=True); r=M.main(c); print("exit",r,"wall",round(time.time()-t),"s | ledger used",M.QuotaLedger(M.LEDGER).used_today(),flush=True)
go("command 1 (429 in k4 rbyo)",cmd)
CLK[0]+=86400; faults["k2_case-nfgi"]=[503]*10
go("command 2, next quota day, same command (dead service in k2 nfgi)",cmd)
go("command 3, --retry-failed",cmd+["--retry-failed"]); go("command 4, nothing left",cmd+["--retry-failed"])
print("folders per slot",dict(collections.Counter("_".join(p.name.split("_")[:2]) for p in OUT.glob("k*_r1_*"))))
import re
hits=[str(p.relative_to(OUT)) for p in OUT.parent.rglob("*") if p.is_file() and any(k in p.read_text(errors="replace") or json.dumps(k)[1:-1] in p.read_text(errors="replace") for k in KEYS.values())]
print("files with a fake key:",hits,"| trace bodies with a fake key:",sum(any(k.encode() in b for k in KEYS.values()) for b in bodies),"of",len(bodies),"| redacted marks in bodies",sum(b"[REDACTED]" in b for b in bodies))
roots=[x for L in spans.values() for x in L if x.name.startswith("k") and not x.parent_span_id]
print("root",roots[0].name,{a.key:(a.value.string_value or a.value.int_value) for x in roots[:1] for a in x.attributes})
allattr=collections.Counter(a.key for L in spans.values() for x in L for a in x.attributes); print("attribute keys",dict(allattr))
tr=json.load(open(R+"/src/scorer/truth.json")); blob="\n".join(f"{x.name} "+" ".join(a.key for a in x.attributes)+" "+" ".join(a.value.string_value for a in x.attributes if a.key.startswith("run.")) for L in spans.values() for x in L)
print("verdict words, truth or world names in names/run.* attributes:",re.findall(r"SOFTWARE_BUG|MISCONFIGURATION|TWO_CAUSES|truth|expected|limit_a|limit_b|date_a|date_b|index",blob)[:5])
srv.shutdown()
