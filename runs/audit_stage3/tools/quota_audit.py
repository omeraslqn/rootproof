"""Quota ledger with fake clocks and real processes."""
import json, multiprocessing as mp, os, sys, tempfile, time
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0, "/Users/user/devpost/src")
from runner.quota import *
from runner.quota import DAILY_STOP
T=Path(tempfile.mkdtemp())
class C:
    def __init__(s,n): s.now=n
    def __call__(s): return s.now
    def sleep(s,x): s.now+=x
def ts(*a): return datetime(*a,tzinfo=timezone.utc).timestamp()
# reset 10:59:59 / 11:00 TSI
c=C(ts(2026,12,24,7,59,50)); L=QuotaLedger(T/"a.jsonl",c,c.sleep)
L.set_console_count(300,"t"); L.acquire("r",10); print("before reset",quota_day(c.now),L.used_today())
c.now=ts(2026,12,24,8,0,0); print("at 11:00 TSI",quota_day(c.now),L.used_today()); 
# full day
c=C(ts(2026,12,24,9,0)); L=QuotaLedger(T/"b.jsonl",c,c.sleep); n=0; times=[]
try:
    while True:
        a=L.acquire("r",18000); times.append(c.now); L.settle(a,[200,503,429,None][n%4],None); n+=1
except DailyLimit as e: print("stopped after",n,e)
print("max calls in any 60s",max(sum(t<=u<t+60 for u in times) for t in times),"max est tokens/60s",18000*max(sum(t<=u<t+60 for u in times) for t in times))
L2=QuotaLedger(T/"b.jsonl",c,c.sleep); print("new object sees",L2.used_today())
# reserve then refused
for want in (1,):
    try: L2.reserve("x",want); print("RESERVED?!")
    except DailyLimit as e: print("reserve refused:",e)
# clock jumping back / torn line
c=C(ts(2026,12,24,9,0)); L=QuotaLedger(T/"c.jsonl",c,c.sleep); L.acquire("r",1); c.now-=3600; t0=c.now; L.acquire("r",1); print("clock 1h back -> waits",c.now-t0)
open(T/"c.jsonl","a").write('{"ts": 1, "ki')
try: L.used_today(); print("torn line tolerated")
except Exception as e: print("torn last line ->",type(e).__name__,"(fails closed)")
# real processes, real clock, shortened: 3 procs x 4 calls must be spaced 5 s
def w(p,q):
    L=QuotaLedger(p)
    for _ in range(3): L.acquire("r",100); q.put(time.time())
if __name__=="__main__":
    m=mp.get_context("fork"); q=m.Queue(); ps=[m.Process(target=w,args=(T/"d.jsonl",q)) for _ in range(3)]
    [p.start() for p in ps]; x=sorted(q.get(timeout=120) for _ in range(9)); [p.join() for p in ps]
    e=[json.loads(l)["ts"] for l in open(T/"d.jsonl")]
    print("9 calls, 3 real processes; gaps",[round(b-a,2) for a,b in zip(e,e[1:])])
