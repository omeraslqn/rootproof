"""Round 7: retry/resume/quota/second-chance. Stub model on 127.0.0.1, fake clock, mostly fake gate, real Vikunja copies."""
import sys; sys.argv=["x"]
import json, os, threading, tempfile, time, shutil, signal, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
R="/Users/user/devpost"; sys.path[:0]=[R+"/src",R+"/tests"]
import cap2
from test_runner import PROPOSAL, MODEL
from core import *; from runner import *; import runner.batch as rb
from runner.batch import *; from runner.__main__ import all_worlds
from runner.llm import CountingClient
from scorer.score import Score
T=Path(tempfile.mkdtemp()); rep=[]; http=[0]
OK={"choices":[{"message":{"role":"assistant","content":"ok"},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}
class H(BaseHTTPRequestHandler):
    def do_POST(s):
        s.rfile.read(int(s.headers["Content-Length"])); http[0]+=1; st=rep.pop(0) if rep else 200
        if st=="drop": s.connection.close(); return
        b={"empty":{"choices":[]},"blocked":{"promptFeedback":"x"}}.get(st,OK if st==200 else {"error":{"message":"m"}})
        d=json.dumps(b).encode(); s.send_response(st if isinstance(st,int) else 200); s.send_header("Content-Length",str(len(d))); s.end_headers(); s.wfile.write(d)
    def log_message(s,*a): pass
srv=ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); url=f"http://127.0.0.1:{srv.server_port}/v1"
AW=all_worlds(); W={"case-rbyo":AW["case-rbyo"]}
DAY0=1_798_012_800.0  # 2026-12-23 11:00 Turkish time
CLK=[DAY0+3600.0]
def ledger(out): return QuotaLedger(T/f"{out}.q.jsonl",lambda:CLK[0],lambda s:CLK.__setitem__(0,CLK[0]+s))
class Gate:
    seq=[]
    def evaluate(s,c,p,l):
        x=Gate.seq.pop(0) if Gate.seq else True
        return GateResult(p.verdict,(GateCheck(CheckCode.MEASUREMENT if x is None else CheckCode.GOAL,bool(x)),))
def go(out,arms,n=1,sha="s",prompts={},worlds=W,gate=None,**k):
    led=ledger(out); said=[]
    s=Settings(T/out,gate or (lambda lab,r:Gate()),lambda r,cap,log:CountingClient("local",base_url=url,log_path=log,ledger=led,run=r,cap=cap),led,None,MODEL,say=said.append)
    h=http[0]
    try: d=run_batch({a:Arm(a,f,dict(prompts),sha) for a,f in arms.items()},worlds,n,s,**k)
    except Refused as e: d=f"REFUSED {str(e)[:150]}"
    return d,http[0]-h,said,led
def st(out): return {str(s):[(r["status"],r["end"] and r["end"]["verdict"]) for r in v] for s,v in attempts(T/out).items()}
def one(case,tools,llm): llm.chat([]); tools.propose_verdict(PROPOSAL)
def two(case,tools,llm):
    llm.chat([])
    if not tools.propose_verdict(PROPOSAL).accepted: llm.chat([]); tools.propose_verdict(PROPOSAL)
def P(*a): print(*a,flush=True)
if __name__=="__never__":
    P("## 1 backoff"); n0=CLK[0]; rep[:]=[503]*9; d,h,_,led=go("a",{"k3":one}); P("9x503 then ok",st("a"),"http",h,"used",led.used_today(),"clock +",round(CLK[0]-n0),"s")
    rep[:]=[503]*50; n0=CLK[0]; d,h,said,led=go("b",{"k3":one},4); P("503 forever, 4 repeats:",d,st("b"),"http",h,"used",led.used_today(),"held",led.reserved(),"clock +",round(CLK[0]-n0)); P("  ",said[-3:]); rep.clear()
    d,h,said,_=go("b",{"k3":one},4); P("same command later:",d,st("b")); P("  skipped:",[x for x in said if "skipped" in x])
    d,h,said,_=go("b",{"k3":one},4,retry_failed=True); P("with --retry-failed:",d,st("b"))
    P("## 2 two quota days"); led=ledger("c"); led.set_console_count(440,"t"); 
    def six(case,tools,llm):
        for _ in range(6): llm.chat([])
        tools.propose_verdict(PROPOSAL)
    d,h,said,led=go("c",{"k4":six},9); P("day 1:",d,"used",led.used_today(),st("c")); P("  ",said[-7:-5])
    d,h,said,led=go("c",{"k4":six},9); P("same day again:",d,"http",h,"runs",sum(map(len,st("c").values())))
    CLK[0]=DAY0+86400+5; d,h,said,led=go("c",{"k4":six},9); P("day 2:",d,"used",led.used_today(),"slots",len(st("c")),"completed per slot",sorted({sum(x[0]=="completed" for x in v) for v in st("c").values()}))
    led=ledger("c2"); led.set_console_count(449,"t"); rep[:]=[200,503,503,200]*20; d,h,said,led=go("c2",{"k4":two and six},1); P("stop by retries in mid-run:",d,"used",led.used_today(),st("c2"),"held",led.reserved()); rep.clear()
    CLK[0]=DAY0+3*86400-20; rep[:]=[503]*3; d,h,said,led=go("c3",{"k4":six},1); L=[json.loads(l) for l in open(T/"c3.q.jsonl")]; P("run across 11:00:",st("c3"),{x:sum(e.get("day")==x and e["kind"]=="attempt" for e in L) for x in {e.get("day") for e in L if e["kind"]=="attempt"}},"used now",led.used_today())
    P("## 3 second chance after a bad answer")
    for name,answers in (("429 after a rejected proposal",[200,429]),("503s after a rejected proposal",[200]+[503]*10),("empty choices from the model",["empty"]),("HTTP 200 without choices (blocked)",["blocked"]),("HTTP 400",[400]),("HTTP 408 x1",[408])):
        o="s"+str(abs(hash(name))%9999); Gate.seq=[False] if "rejected" in name else []; rep[:]=answers; go(o,{"k4":two}); a=st(o); rep.clear(); Gate.seq=[]; go(o,{"k4":two}); b=st(o); go(o,{"k4":two},retry_failed=True); P(name,"|",list(a.values()),"| same cmd",list(b.values()),"| --retry-failed",list(st(o).values()))
    def crash(case,tools,llm): llm.chat([]); raise ValueError("arm choked on the model's answer")
    go("e",{"k4":crash}); go("e",{"k4":one}); a=st("e"); go("e",{"k4":one},retry_failed=True); P("arm's own exception:",a,"-> --retry-failed",st("e"))
    def rejected2(case,tools,llm):
        llm.chat([]); tools.propose_verdict(PROPOSAL); tools.propose_verdict(PROPOSAL)
        try: llm.chat([])
        except BaseException: pass
    for nm,a in (("429",[200,429]),("503",[200]+[503]*10)):
        Gate.seq=[False,False]; rep[:]=a; go("f"+nm,{"k4":rejected2}); rep.clear(); P("both proposals rejected, then a hidden",nm,":",st("f"+nm))
    P("quota stops do not run out:",why_skip([{"status":"quota"}]*7,False),"| arm_error+quota:",why_skip([{"status":"arm_error"},{"status":"quota"}],False),"| quota+llm_error:",why_skip([{"status":"quota"},{"status":"llm_error"}],False))
    P("## 4 crash and reboot"); 
    def kill(case,tools,llm): llm.chat([]); os._exit(9)
    pid=os.fork()
    if pid==0: go("g",{"k3":kill}); os._exit(0)
    os.waitpid(pid,0); P("killed:",st("g"),"held",ledger("g").reserved()); d,h,said,_=go("g",{"k3":one},2); P("same command:",d,st("g"),said[0]); d,h,said,_=go("g",{"k3":one},2,retry_failed=True); P("--retry-failed:",st("g"))
    go("h",{"k3":one}); f=next((T/"h").glob("k3*")); L=open(f/"events.jsonl").read().splitlines(); s0=json.loads(L[0]); s0["data"]["pid"]=1; open(f/"events.jsonl","w").write("\n".join([json.dumps(s0),*L[1:3]])+"\n")
    q=T/"h.q.jsonl"; Q=[json.loads(l) for l in open(q)]; [e.update(pid=1) for e in Q if e["kind"]=="reserve"]; q.write_text("".join(json.dumps(e)+"\n" for e in Q if e["kind"]!="release"))
    d,h,said,led=go("h",{"k3":one},retry_failed=True); P("PID TAKEN BY ANOTHER PROCESS AFTER A REBOOT (pid 1):",d,st("h"),said,"held for ever",led.reserved())
    q=T/"g.q.jsonl"; open(q,"a").write('{"ts": 17980'); 
    try: go("g",{"k3":one},3); P("torn ledger line: goes on")
    except Exception as e: P("torn ledger line:",type(e).__name__,str(e)[:60])
    P("## 5 frozen"); go("i",{"k3":one}); 
    P("same",go("i",{"k3":one},2)[0],"| prompt",go("i",{"k3":one},3,prompts={"system":"new words"})[0],"| arm code",go("i",{"k3":one},3,sha="t")[0]); real=rb.engine_sha256; rb.engine_sha256=lambda:"x"; P("engine, same arm",go("i",{"k3":one},3)[0],"| other arm",go("i",{"k2":one},1)[0]); rb.engine_sha256=real
    P("arm code changed, other arm first:",go("i",{"k2":one},1,sha="other")[0]); M2=dict(MODEL,name="other"); 
    P("## 6 probe in the main batch"); led=ledger("j"); s=Settings(T/"j",lambda l,r:Gate(),lambda r,cap,log:CountingClient("local",base_url=url,log_path=log,ledger=led,run=r,cap=cap),led,None,MODEL,say=P,probe_calls=5)
    run_batch({"k4":Arm("k4",one,{},"s")},W,1,s); d,h,said,_=go("j",{"k4":one}); P("then the main batch:",d,said)
    d=go("j",{"k4":one},2)[0]; P("  second repeat:",d)
    try: Score(T/"j",1,("k4",),allow_fake_gate=True); P("scored")
    except Exception as e: P("scorer:",type(e).__name__,str(e)[-40:])
    P("## 7 listing"); s=Score(T/"g",2,("k3",),allow_fake_gate=True); [P("  ",n.name,n.value,[r[-120:] for r in n.records][:2]) for n in s.arm_numbers("k3") if "repeat" in n.name or "infra" in n.name or n.name=="missing"]
    srv.shutdown()
