"""Rapid task creation in the date_a world; stop at the first non-2xx and keep the server log."""
import sys,time,json,threading; sys.path.insert(0,"/Users/user/devpost/src")
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from vikunja_env import start
from worlds.index_date_adapter import WORLDS
world,mode,secs,out=sys.argv[1],sys.argv[2],float(sys.argv[3]),Path(sys.argv[4]); out.mkdir(parents=True,exist_ok=True)
w=WORLDS[world]
with start("2.3.0",config=dict(w.config),clock_start=w.clock_start-3600) as a:
    r=w.seed(a); a.stop(); s=a.snapshot()
end=time.time()+secs; lock=threading.Lock(); n={"copies":0,"writes":0,"bad":0}
def worker(k):
    while time.time()<end:
        with lock: n["copies"]+=1; c=n["copies"]
        with start("2.3.0",snapshot=s,clock_start=w.clock_start if mode!="realclock" else None) as a:
            w.login(a)
            if mode=="probe":
                w.dump(a); 
                try: w.probe(a,r)
                except RuntimeError: pass
            else:
                for i in range(40):
                    a.request("PUT","/projects/%d/tasks"%r["project"],{"title":"t%d"%i,"due_date":"2026-12-16T18:00:00Z"})
            bad=[x for x in a.records if x["status"]>=500]
            with lock: n["writes"]+=sum(x["method"]!="GET" for x in a.records); n["bad"]+=len(bad)
            if bad: 
                (out/("%s_%s_%d.log"%(world,mode,c))).write_text(a.log_path.read_text(errors="replace")); (out/("%s_%s_%d.json"%(world,mode,c))).write_text(json.dumps(a.records))
with ThreadPoolExecutor(3) as p: list(p.map(worker,range(3)))
s.delete(); print(world,mode,n)
