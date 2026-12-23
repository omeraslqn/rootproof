"""Round 4: 503 retries. Local stub model, fake gate, fake clock."""
import sys; sys.argv=["x"]
src=open("/Users/user/devpost/runs/audit_stage3/tools/re3_runner_a.py").read().split("# 429 in run 2")[0]
exec(src)
import runner.llm as RL
from collections import Counter
pauses=[]; real=time.sleep; CLK=[time.time()]
def fs(s):
    if s>=1: pauses.append(round(s,1)); CLK[0]+=s
    real(min(s,.01))
time.sleep=fs
def mk(name,pre=0):
    p=T/f"{name}.q.jsonl"; led=QuotaLedger(p,lambda:CLK[0],lambda s:CLK.__setitem__(0,CLK[0]+s))
    if pre: led.set_console_count(pre,"audit")
    return led,p
def go4(out,arms,rep=1,pre=0,led=None,**k):
    if led is None: led,p=mk(out,pre)
    else: p=led.path
    s=Settings(T/out,lambda lab,r:FakeGate(True),lambda r,cap,log:CountingClient("local",base_url=url,log_path=log,ledger=led,run=r,cap=cap),led,None,MODEL,say=lambda m:None)
    n=req[0]; pauses.clear(); d=run_batch({n_:Arm(n_,f,{},"s") for n_,f in arms.items()},W,rep,s,**k)
    L=[json.loads(l) for l in open(p)]; at=[e["ts"] for e in L if e["kind"]=="attempt"]
    peak=max((sum(1 for y in at if x-60<y<=x) for x in at),default=0)
    print("  ",st(out),"| http",req[0]-n,"ledger attempts",len(at),"used",led.used_today(),"held",led.reserved(),"open",len(at)-sum(e["kind"]=="result" for e in L),"peak/60s",peak,"| pauses",pauses[:9],"| statuses",dict(Counter(e["status"] for e in L if e["kind"]=="result")),"| returned",d)
    return led
def t(label,*a,rep_=(),**k): print("#",label); replies[:]=list(rep_); r=go4(*a,**k); replies.clear(); return r
t("K3 503 then ok","a",{"k3":one_call},rep_=[503])
t("K2 503x3 then ok","a2",{"k2":one_call},rep_=[503]*3)
t("K3 503x4 -> infrastructure","b",{"k3":one_call},rep_=[503]*4)
print("   rerun without flag / with flag"); go4("b",{"k3":one_call}); go4("b",{"k3":one_call},retry_failed=True)
t("503 then 429: batch of 3 stops","c",{"k3":one_call},rep=3,rep_=[503,429])
t("plain 429","c2",{"k3":one_call},rep=3,rep_=[429])
t("503 then dropped connection","d",{"k3":one_call},rep_=[503,"drop"])
def loop(case,tools,llm):
    k=0
    try:
        while True: llm.chat([]); k+=1
    except BudgetExceeded: print("   K4 turns answered",k,"calls_left",llm.calls_left)
    tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))
t("K4 25 turns, each with one 503","e",{"k4":loop},rep_=[503,200]*25)
t("K4 25 turns, each 3x503 then ok (worst that survives)","e2",{"k4":loop},rep_=[503,503,503,200]*25)
t("near the stop: 477 used, K3 503 forever","f",{"k3":one_call},rep=3,pre=477,rep_=[503]*20)
t("near the stop: 453 used, K4 with a 503 per turn","g",{"k4":loop},rep=2,pre=453,rep_=[503,200]*40)
print("# two processes/threads near the stop: A retries into the reservation of B")
led,p=mk("h",pre=440); led.reserve("B",25); led.reserve("A",10)
A=CountingClient("local",base_url=url,ledger=led,run="A",cap=10,reasoning_effort=None); B=CountingClient("local",base_url=url,ledger=led,run="B",cap=25,reasoning_effort=None)
replies[:]=[503,503,503,200]*10
from runner.quota import DailyLimit
def drain(c):
    k=0
    try:
        while True: c.chat([]); k+=1
    except Exception as e: return k,type(e).__name__,str(e)[:60]
print("   A",drain(A),"used",led.used_today()); replies.clear(); print("   B",drain(B),"used",led.used_today(),"(limit <480)")
srv.shutdown()
