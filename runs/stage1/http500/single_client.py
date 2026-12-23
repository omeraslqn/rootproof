"""One sequential client, more or fewer saved filters: does the server's own
background work after each new task make the next request fail? HTTP and event logs on."""
import sys, json; sys.path.insert(0,"/Users/user/devpost/src")
from pathlib import Path
from vikunja_env import start
from worlds.index_date_adapter import WORLDS
w=WORLDS["date_a"]; out=Path(__file__).parent; res=[]
logs={"log.http":"stdout","log.events":"stdout","log.eventslevel":"error"}
for extra in (0,5,30):
  for matching in (True,False):
    with start("2.3.0",config={**w.config,**logs},clock_start=w.clock_start) as a:
        r=w.seed(a)
        for i in range(extra): a.request("PUT","/filters",{"title":"F%d"%i,"filters":{"filter":"done = false" if matching else "done = true"}})
        first=len(a.records)
        for i in range(300): a.request("PUT","/projects/%d/tasks"%r["project"],{"title":"c%d"%i,"due_date":"2026-12-16T18:00:00Z" if matching else None})
        st=[x["status"] for x in a.records[first:]]
        log=a.log_path.read_text(errors="replace"); bad=[l[:420] for l in log.splitlines() if "locked" in l or "500" in l and "ERR" in l]
        row=dict(extra_filters=extra,matching=matching,requests=len(st),http500=st.count(500),locked_lines=sum("database is locked" in l for l in log.splitlines()),sample=bad[:2]); res.append(row); print(row)
        if extra==30 and matching: (out/"single_client_30.log").write_text(log)
(out/"single_client.json").write_text(json.dumps(res,indent=1))
