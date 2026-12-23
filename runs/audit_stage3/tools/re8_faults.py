"""Round 8: who gets another run? Restart/PID, freeze, gate_error, trace server trouble. Stub model, fake clock, fake gate."""
import sys; sys.path.insert(0,"/Users/user/devpost/runs/audit_stage3/tools")
exec(open("/Users/user/devpost/runs/audit_stage3/tools/re8_base.py").read())
from runner.batch import why_skip, INFRASTRUCTURE
from runner.quota import this_process, is_alive
import runner.batch as rb, functools, dataclasses
from llm.tracing import TraceTarget
def last(o): r=[x for v in attempts(T/o).values() for x in v]; return [(x["status"],x["end"] and x["end"]["verdict"],(x["end"] or {}).get("arm_failure")) for x in r]
n=[0]
def chain(name,run,answers=(),gate=(),arm="k4"):
    n[0]+=1; o=f"f{n[0]}"; Gate.seq=list(gate); rep[:]=list(answers); d,h,said,_=go(o,{arm:run}); a=last(o); rep.clear(); Gate.seq=[]
    go(o,{arm:one}); b=len(last(o)); go(o,{arm:one},retry_failed=True); c=len(last(o))
    P(f"{name:52}",a,"| http",h,"| runs after same cmd",b,"after --retry-failed",c)
def exc(e):
    def f(case,tools,llm): llm.chat([]); raise e
    return f
def hide(case,tools,llm):
    try: llm.chat([])
    except Exception: pass
def big(case,tools,llm): llm.chat([{"role":"user","content":"x"*900000}])
def rej_then(e):
    def f(case,tools,llm):
        llm.chat([]); tools.propose_verdict(PROPOSAL); raise e
    return f
P("## arm or model at fault (must stay at 1 run)")
chain("arm raises",exc(ValueError("x"))); chain("arm raises KeyError after a rejected proposal",rej_then(KeyError("x")),gate=[False]); chain("arm raises an LLMError itself",exc(LLMError("fake")) if "LLMError" in globals() else exc(RuntimeError("x")))
chain("empty choices",one,["empty"]); chain("blocked",one,["blocked"]); chain("HTTP 400, control answered",one,[400,200]); chain("HTTP 413",one,[413,200]); chain("400 hidden by the arm",hide,[400,200]); chain("K2 empty",one,["empty"],arm="k2"); chain("K3 400",one,[400,200],arm="k3"); chain("prompt over the pace limit",big)
chain("400, control inconclusive (429)",one,[400,429]); chain("400, control dead",one,[400]+[503]*10)
chain("gate rejects both",two,gate=[False,False])
P("## infrastructure (may be repeated)")
chain("503 x10",one,[503]*10); chain("dropped x10",one,["drop"]*10); chain("400 for everything (bad key)",one,[400,400]); chain("401 for everything",one,[401,401]); chain("429",one,[429]); chain("gate cannot measure (K3)",one,gate=[None],arm="k3")
P("## gate_error")
class Bad:
    def evaluate(s,*a): raise RuntimeError("bug in the gate")
d,h,said,_=go("ge",{"k4":one},gate=lambda l,r:Bad()); P(d,last("ge")); d,h,said,_=go("ge",{"k4":one},retry_failed=True); P("again:",said,last("ge")); s=Score(T/"ge",1,("k4",),allow_fake_gate=True); [P("  ",x.name,"|",x.value,"|",x.status,"|",[r[-110:] for r in x.records][:1]) for x in s.arm_numbers("k4")+s.criteria() if x.name.startswith(("missing","other","infra","right verdicts","wrong definite verdicts that"))]
P("## restart and PID"); me=this_process(); P("me",me,is_alive(me),"| same pid, other start",is_alive({**me,"pid_started":"Thu Dec 17 19:21:51 2026"}),"| pid 1, my start",is_alive({"pid":1,"pid_started":me["pid_started"]}),"| no start kept",is_alive({"pid":1}))
go("r",{"k3":one}); f=next((T/"r").glob("k3*")); L=open(f/"events.jsonl").read().splitlines(); s0=json.loads(L[0]); s0["data"]|={"pid":1}; open(f/"events.jsonl","w").write("\n".join([json.dumps(s0),*L[1:3]])+"\n")
q=T/"r.q.jsonl"; Q=[json.loads(l) for l in open(q)]; [e.update(pid=1) for e in Q if e["kind"]=="reserve"]; q.write_text("".join(json.dumps(e)+"\n" for e in Q if e["kind"]!="release")+'{"ts": 179')
d,h,said,led=go("r",{"k3":one},retry_failed=True); P("pid now belongs to launchd, torn ledger:",d,st("r"),"held",led.reserved(),"used",led.used_today(),"broken file",(T/"r.q.broken").exists())
def slow(case,tools,llm): llm.chat([]); time.sleep(8); tools.propose_verdict(PROPOSAL)
pid=os.fork()
if pid==0: go("live",{"k3":slow}); os._exit(0)
for _ in range(100):
    if (T/"live").exists() and any((T/"live").glob("k3*/llm.jsonl")): break
    time.sleep(.1)
d,h,said,_=go("live",{"k3":one},retry_failed=True); P("second runner while the first lives:",said,st("live")); os.waitpid(pid,0); P("  after it ended",st("live"))
P("## freeze"); A={a:load_arm(a) for a in ("k1","k2","k3","k4")}
def fr(o,first,then,all1,all2):
    def g(arms,allarms):
        led=ledger(o); s=Settings(T/o,lambda l,r:Gate(),lambda r,cap,log:CountingClient("local",base_url=url,log_path=log,ledger=led,run=r,cap=cap),led,None,MODEL,say=lambda m:None,all_arms=allarms)
        try: return run_batch(arms,W,1,s)
        except Refused as e: return f"REFUSED {str(e)[:90]}"
    return g(first,all1),g(then,all2)
ar=lambda x,**k:dataclasses.replace(A[x],run=one,**k); AL={k:ar(k) for k in A}
P("K3 first, then K4 with changed prompt:",fr("z1",{"k3":ar("k3")},{"k4":ar("k4",prompts={"system":"new"})},AL,{**AL,"k4":ar("k4",prompts={"system":"new"})}))
P("K3 first, then K2 with changed code:",fr("z2",{"k3":ar("k3")},{"k2":ar("k2",source_sha256="x")},AL,{**AL,"k2":ar("k2",source_sha256="x")}))
P("nothing changed:",fr("z3",{"k3":ar("k3")},{"k2":ar("k2")},AL,AL)); P("frozen.json arms",sorted(json.load(open(T/"z3/frozen.json"))["arms"]))
P("## trace server trouble: same outcome?")
class TH(BaseHTTPRequestHandler):
    mode="hang"
    def do(s):
        try: s.rfile.read(int(s.headers.get("Content-Length") or 0))
        except Exception: pass
        if TH.mode=="hang": time.sleep(3)
        try: s.send_response({"500":500,"401":401,"redirect":302,"garbage":200,"hang":200}[TH.mode]); s.send_header("Location","http://127.0.0.1:1/"); b=b"<html>\x00"; s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
        except OSError: pass
    do_GET=do_POST=do
    def log_message(s,*a): pass
ts=ThreadingHTTPServer(("127.0.0.1",0),TH); threading.Thread(target=ts.serve_forever,daemon=True).start()
rb.check_trace=functools.partial(rb.check_trace,timeout_s=2,poll_s=.3)
for m in ("hang","500","401","redirect","garbage","closed"):
    TH.mode=m if m!="closed" else "500"; u=f"http://127.0.0.1:{ts.server_port if m!='closed' else 9}"; led=ledger("t"+m); said=[]
    s=Settings(T/("t"+m),lambda l,r:Gate(),lambda r,cap,log:CountingClient("local",base_url=url,log_path=log,ledger=led,run=r,cap=cap),led,TraceTarget("local",u,u,"FAKEKEY-abc-123","FAKESECRET-xyz-9"),MODEL,say=said.append)
    t0=time.time(); d=run_batch({"k4":Arm("k4",two,{},"s")},W,1,s); e=next(iter(attempts(T/("t"+m)).values()))[0]["end"]; P(m,d,e["status"],e["verdict"],"arm seconds",e["seconds"],"sending",e["trace"]["sending_s"],"wall",round(time.time()-t0,1),"|",said[-1][-110:])
srv.shutdown(); ts.shutdown()
