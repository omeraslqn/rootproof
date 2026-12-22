"""Independent audit probe. Prints one JSON line per check."""
import base64, email.utils, json, sqlite3, subprocess, sys, time, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from vikunja_env import start
P = "Synthetic-pass-1"
def out(check, **kw): print(json.dumps({"check": check, **kw}), flush=True)
def socks(i):
    r = subprocess.run(["/usr/sbin/lsof","-nP","-a","-p",str(i._process.pid),"-i"],capture_output=True,text=True).stdout
    return [" ".join(l.split()[7:]) for l in r.splitlines()[1:]]
def jwt(t): return json.loads(base64.urlsafe_b64decode(t.split(".")[1] + "=="))
def claims(t): return {k: v for k, v in jwt(t).items() if k in ("iat","exp","nbf")}
def q(i, sql):
    with sqlite3.connect("file:%s?mode=ro" % (i.data/"app.db"), uri=True) as d: return d.execute(sql).fetchall()

def board(i, done_cards, open_in_doing, extra_open, limit, stored):
    """Doing gets done_cards + open_in_doing cards; extra_open stay in To-Do."""
    p = i.request("PUT","/projects",{"title":"B"}).body["id"]
    v = [x for x in i.request("GET",f"/projects/{p}/views").body if x["view_kind"]=="kanban"][0]
    b = f"/projects/{p}/views/{v['id']}"
    v["done_bucket_id"] = 0; assert i.request("POST",b,v).status == 200
    bs = i.request("GET",b+"/buckets").body; doing = bs[1]
    mk = lambda n: i.request("PUT",f"/projects/{p}/tasks",{"title":n}).body["id"]
    for n in range(done_cards+open_in_doing):
        t = mk(f"c{n}"); r = i.request("POST",f"{b}/buckets/{doing['id']}/tasks",{"task_id":t}); assert r.status in (200,201), r
        if n < done_cards: assert i.request("POST",f"/tasks/{t}",{"title":f"c{n}","done":True}).body["done"]
    for n in range(extra_open): mk(f"x{n}")
    mover = mk("mover")
    doing["limit"] = limit; assert i.request("POST",f"{b}/buckets/{doing['id']}",doing).status == 200
    qs = "?filter=done%20%3D%20false"
    if stored:
        v = i.request("GET",b).body; v["filter"] = {"filter":"done = false"}; assert i.request("POST",b,v).body["filter"]["filter"]=="done = false"; qs = ""
    cols = i.request("GET",b+"/tasks"+qs).body
    db = q(i, f"select count(*) from task_buckets where bucket_id={doing['id']}")[0][0]
    # the move is also sent WITH the query filter when it is not stored
    r = i.request("POST",f"{b}/buckets/{doing['id']}/tasks"+qs,{"task_id":mover})
    return dict(buckets=len(bs), limit=limit, shown_in_doing=[len(c.get("tasks") or []) for c in cols if c["id"]==doing["id"]][0],
                rows_in_doing=db, status=r.status, code=r.body.get("code"))

for ver in ("2.3.0","2.4.0"):
    with start(ver) as i:
        out("socket", version=ver, sockets=socks(i)); i.register("aud",P)
        out("socket_after_use", version=ver, sockets=socks(i))
        for stored in (True, False):
            for name, a in (("2 hidden done, limit 2",(2,0,0,2)),("same, limit 4",(2,0,0,4)),
                            ("2 open cards, limit 2",(0,2,0,2)),("empty, 5 open elsewhere, limit 4",(0,0,5,4)),("empty, 0 elsewhere, limit 2",(0,0,0,2))):
                out("move", version=ver, filter="stored" if stored else "query", case=name, **board(i,*a,stored))
        pid=i._process.pid
    out("cleanup", version=ver, process_gone=subprocess.run(["ps","-p",str(pid)],capture_output=True).returncode!=0, folder_gone=not i.root.exists())

# same 2.3.0 data (stored filter) upgraded and restarted
with start("2.3.0") as i:
    i.register("aud",P); out("upgrade_base", **board(i,2,0,0,2,True))
    last=[r for r in i.records if r["path"].endswith("/tasks") and r["method"]=="POST"][-1]
    body=last["request"]; i.restart(); r=i.request("POST",last["path"],body); out("restart_only", status=r.status, code=r.body.get("code"))
    i.stop(); s=i.snapshot()
    with start("2.4.0",snapshot=s) as c:
        c.login("aud",P); r=c.request("POST",last["path"],body); out("upgrade_2_4_0", status=r.status, code=r.body.get("code"), sockets=socks(c))
    s.delete()

for ver in ("2.3.0","2.4.0"):
    for label, T in (("past",1767312000),("future",1830000000),("no shim",None)):
        with start(ver, clock_start=T) as i:
            i.register("aud",P); base = T or time.time()
            hdr = i._send("GET","/info",None,None).headers.get("Date")
            p = i.request("PUT","/projects",{"title":"A"}).body["id"]
            t1 = i.request("PUT",f"/projects/{p}/tasks",{"title":"a"}).body
            time.sleep(3)
            t2 = i.request("PUT",f"/projects/{p}/tasks",{"title":"b"}).body
            i.login("aud",P); tok=claims(i.token)
            i.restart()
            after = i.request("GET","/user").status
            t3 = i.request("PUT",f"/projects/{p}/tasks",{"title":"c"}).body
            out("clock", version=ver, label=label, clock_start=T, now_real=int(time.time()),
                date_minus_expected=(email.utils.parsedate_to_datetime(hdr).timestamp()-base) if hdr else None,
                created=[t.get("created") for t in (t1,t2,t3)], ids=[t.get("id") for t in (t1,t2,t3)],
                jwt={k:v-int(base) for k,v in tok.items()}, old_token_after_restart=after,
                db_created=q(i,"select created from tasks order by id"), db_user=q(i,"select created from users"),
                migrations_time_like=q(i,"select sql from sqlite_master where sql like '%CURRENT_TIMESTAMP%'"))
            # token across a large jump
            if T:
                i.stop(); s=i.snapshot()
                for d in (-172800, 172800):
                    with start(ver,snapshot=s,clock_start=T+d) as c:
                        c.token=i.token; old=c.request("GET","/user").status; c.login("aud",P)
                        out("token_jump", version=ver, label=label, delta=d, old_token=old, fresh_login=c.request("GET","/user").status)
                s.delete()
    # day rollover while running
    with start(ver, clock_start=1767312000-4) as i:
        i.register("aud",P); p=i.request("PUT","/projects",{"title":"A"}).body["id"]
        i.request("PUT",f"/projects/{p}/tasks",{"title":"a","due_date":"2026-01-02T12:00:00Z"})
        f=f"/projects/{p}/tasks?filter=due_date%20%3E%3D%20now%2Fd%20%26%26%20due_date%20%3C%20now%2Fd%2B1d"
        a=len(i.request("GET",f).body or []); time.sleep(5); b=len(i.request("GET",f).body or [])
        out("rollover", version=ver, before=a, after=b, log=[l for l in i.log_tail().splitlines() if "ERROR" in l or "panic" in l])
