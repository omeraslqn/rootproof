"""Runner: kill -9, concurrent runners, 429 resume, overwrite, trace labels. Local stub model, fake gate."""
import sys, json, os, signal, threading, tempfile, multiprocessing as mp, time, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
R="/Users/user/devpost"; sys.path[:0]=[R+"/src",R+"/tests"]
import cap2
from test_runner import FakeGate, PROPOSAL, MODEL, one_call
from core import *
from runner import *; from runner.batch import *; from runner.__main__ import all_worlds
from runner.llm import CountingClient
import llm.client; llm.client.time.sleep=(lambda f:(lambda s:f(min(s,.01))))(time.sleep)
T=Path(tempfile.mkdtemp()); replies=[]; req=[0]
class H(BaseHTTPRequestHandler):
    def do_POST(s):
        s.rfile.read(int(s.headers["Content-Length"])); req[0]+=1
        st=replies.pop(0) if replies else 200
        if st=="drop": s.connection.close(); return
        b=json.dumps({"error":{"message":"quota"}} if st!=200 else {"choices":[{"message":{"role":"assistant","content":"ok"},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}).encode()
        s.send_response(st); s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s,*a): pass
srv=ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{srv.server_port}/v1"; W={"case-rbyo":all_worlds()["case-rbyo"]}
def go(out,name,run,rep=1,sleep=lambda s:None,**k):
    led=QuotaLedger(T/"q.jsonl",time.time,sleep)
    clock=[time.time()]
    class CL(QuotaLedger): pass
    def c(): return clock[0]
    def sl(s): clock[0]+=s
    led=QuotaLedger(T/f"{out}.q.jsonl",c,sl)
    s=Settings(T/out,lambda lab,r:FakeGate(True),lambda r,cap,log:CountingClient("local",base_url=url,log_path=log,ledger=led,run=r,cap=cap),led,None,MODEL,say=lambda m:None)
    return run_batch({name:Arm(name,run,{},"s")},W,rep,s,**k),led
def st(out): return {str(s):[(r["status"],r["end"] and r["end"]["verdict"]) for r in v] for s,v in attempts(T/out).items()}
def tree(out): return {str(p.relative_to(T)):p.read_bytes() for p in (T/out).rglob("*") if p.is_file() and p.name!=".lock"}
# 429 in run 2 of 3 then resume
replies[:]=[200,429]; d,_=go("a","k3",one_call,3); print("429 in 2nd:",d,st("a"),"requests",req[0]); before=tree("a")
d,_=go("a","k3",one_call,3); print("resume:",d,st("a"),"requests",req[0]); after=tree("a"); print("old files untouched:",all(after[k]==v for k,v in before.items()))
# quota twice
replies[:]=[429]; go("b","k3",one_call); replies[:]=[429]; go("b","k3",one_call); d,_=go("b","k3",one_call); print("quota stop twice, then a third day:",d,st("b"))
d,_=go("b","k3",one_call,retry_failed=True); print("  with --retry-failed:",d,st("b"))
# dropped connection, 500s
n=req[0]; replies[:]=["drop"]; _,led=go("c","k3",one_call); print("drop:",st("c"),"http",req[0]-n,"counted",led.used_today())
n=req[0]; replies[:]=[500,500,500]; 
def swallow(case,tools,llm):
    try: llm.chat([])
    except Exception: pass
_,led=go("d","k4",swallow); print("arm swallows LLMError:",st("d"),"http",req[0]-n,"counted",led.used_today())
def swallow429(case,tools,llm):
    for _ in range(3):
        try: llm.chat([])
        except BaseException: pass
    try: tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))
    except BaseException: pass
n=req[0]; replies[:]=[429]; go("e","k4",swallow429); print("arm swallows 429 with BaseException and proposes NOT_PROVEN:",st("e"),"http",req[0]-n)
# kill -9 in the middle; two runners at once
def slow(case,tools,llm): llm.chat([]); time.sleep(4); tools.propose_verdict(PROPOSAL)
if __name__=="__main__":
    m=mp.get_context("fork"); p=m.Process(target=go,args=("k","k3",slow)); p.start()
    while not any((T/"k").glob("*_r1_*/llm.jsonl")): time.sleep(.1)
    time.sleep(.5); print("live:",st("k")); d,_=go("k","k3",one_call); print("second runner meanwhile:",st("k")); os.kill(p.pid,signal.SIGKILL); p.join()
    print("after kill -9:",st("k")); go("k","k3",one_call); print("rerun, no flag:",st("k")); go("k","k3",one_call,retry_failed=True); print("rerun --retry-failed:",st("k"))
    f=next((T/"a").glob("*_r1_*")); ev=[json.loads(l) for l in open(f/"events.jsonl")]
    print("start keys",{k:(v if len(str(v))<90 else "..") for k,v in ev[0]["data"].items()}); print("spans label",json.loads(open(f/"spans.jsonl").readline())["record"],"| target",json.loads(open(f/"spans.jsonl").readline())["future_agi_target"])
    print("files with 'Future AGI':",[p.name for p in f.iterdir() if "uture AGI" in p.read_text()]); print("replay.json",open(f/"replay.json").read()[:300])
    try:
        RunRecord(f/"events.jsonl"); print("OVERWRITTEN")
    except FileExistsError: print("overwrite refused")
    os.system("pkill -P %d vikunja"%os.getpid())
