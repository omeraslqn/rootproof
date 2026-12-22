"""Independent reproduction. Own seed and HTTP client; only process launch is shared. Does not import limit_worlds."""
import json, sqlite3, sys, urllib.request, urllib.error, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from vikunja_env import start
LOG = []
def h(app, m, p, b=None, tok=None):
    r = urllib.request.Request("http://127.0.0.1:%d/api/v1%s" % (app.port, p), method=m,
        data=None if b is None else json.dumps(b).encode(), headers={"Content-Type": "application/json"})
    if tok or getattr(app, "tk", None): r.add_header("Authorization", "Bearer " + (tok or app.tk))
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=30) as x: s, t = x.status, x.read()
    except urllib.error.HTTPError as e: s, t = e.code, e.read()
    t = json.loads(t or b"null")
    if "/login" not in p and "/register" not in p: LOG.append([app.version, m, p, b, s, t])
    return s, t
def login(app):
    app.tk = None; app.tk = h(app, "POST", "/login", {"username": "aud", "password": "Synthetic-pass-9"})[1]["token"]
def seed(kind):
    app = start("2.3.0")
    h(app, "POST", "/register", {"username": "aud", "password": "Synthetic-pass-9", "email": "aud@example.invalid"}); login(app)
    p = h(app, "PUT", "/projects", {"title": "P"})[1]["id"]
    mk = lambda t, **k: h(app, "PUT", "/projects/%d/tasks" % p, {"title": t, **k})[1]["id"]
    fin = [mk("f%d" % i, priority=5) for i in range(2)]; cards = [mk("c%d" % i, priority=5) for i in range(5)]
    q = ""
    if kind == "A":
        f = h(app, "PUT", "/filters", {"title": "F", "filters": {"filter": "priority >= 3"}})[1]["id"]; p = -f - 1
    v = next(x for x in h(app, "GET", "/projects/%d/views" % p)[1] if x["view_kind"] == "kanban")
    B = "/projects/%d/views/%d" % (p, v["id"])
    col = {c["title"]: c for c in h(app, "GET", B + "/buckets")[1]}
    d = col["Doing"]
    if kind == "B":
        h(app, "POST", B, {**v, "done_bucket_id": 0})
        for t in fin:
            assert h(app, "POST", "%s/buckets/%d/tasks" % (B, d["id"]), {"task_id": t})[0] == 200
            h(app, "POST", "/tasks/%d" % t, {**h(app, "GET", "/tasks/%d" % t)[1], "done": True})
        q = "?filter=" + urllib.parse.quote("done = false")
    h(app, "POST", "%s/buckets/%d" % (B, d["id"]), {**d, "limit": 2})
    app.stop(); s = app.snapshot(); app.destroy()
    return s, dict(B=B, d=d["id"], done=col["Done"]["id"], n=len(col), cards=cards, fin=fin, q=q, p=p)
def dbrows(app, d):
    app.stop(); c = sqlite3.connect(str(app.data / "app.db")); n = c.execute("select count(*) from task_buckets where bucket_id=?", (d,)).fetchone()[0]; c.close(); return n
def shown(app, r): return [t["id"] for c in h(app, "GET", r["B"] + "/tasks" + r["q"])[1] if c["id"] == r["d"] for t in c.get("tasks") or []]
def limit(n): 
    def f(app, r):
        b = next(b for b in h(app, "GET", r["B"] + "/buckets")[1] if b["id"] == r["d"]); assert h(app, "POST", "%s/buckets/%d" % (r["B"], r["d"]), {**b, "limit": n})[0] == 200
    return f
def out(app, r):
    for t in r["fin"]: assert h(app, "POST", "%s/buckets/%d/tasks" % (r["B"], r["done"]), {"task_id": t})[0] == 200
def save(app, r):
    v = h(app, "GET", r["B"])[1]; assert h(app, "POST", r["B"], {**v, "filter": {"filter": "done = false"}})[0] == 200; r["q"] = ""
def cell(kind, name, s, r, act=None, up=False, restart=False):
    r = dict(r); app = start("2.3.0", snapshot=s); login(app)
    if act: act(app, r)
    if restart: app.stop(); app.start(); login(app)
    if up:
        app.stop(); s2 = app.snapshot(); app.destroy(); app = start("2.4.0", snapshot=s2); s2.delete(); login(app)
    b = shown(app, r); st = []
    for t in r["cards"]:
        c, x = h(app, "POST", "%s/buckets/%d/tasks" % (r["B"], r["d"]), {"task_id": t}); st.append(c if c == 200 else "%s/%s" % (c, x.get("code")))
        if c != 200: break
    v = shown(app, r); n = dbrows(app, r["d"]); app.destroy()
    line = dict(world=kind, cell=name, columns=r["n"], shown_before=len(b), moves=st, first_card_visible=r["cards"][0] in v, db_rows_end=n); print(json.dumps(line), flush=True); return line
res = []
s, r = seed("A")
for a in (("baseline",), ("restart", None, False, True), ("2.4.0 only", None, True), ("move cards out", out), ("limit 3", limit(3)), ("limit 4", limit(4))):
    if a[0] == "move cards out": continue
    res.append(cell("A", a[0], s, r, *a[1:]))
s, r = seed("B")
for a in (("baseline",), ("restart", None, False, True), ("2.4.0 only", None, True), ("move cards out", out), ("saved view filter", save), ("saved view filter + 2.4.0", save, True)):
    res.append(cell("B", a[0], s, r, *a[1:]))
Path(__file__).with_name("repro.json").write_text(json.dumps({"cells": res, "http": LOG}, indent=1))
