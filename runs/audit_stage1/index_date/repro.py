"""Independent audit client: does not import src/worlds. Usage: repro.py OUTDIR"""
import json, sqlite3, sys, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from vikunja_env import start
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
NYZ = ZoneInfo("America/New_York"); NY = "America/New_York"
U, P = "auditor", "Audit-synthetic-1"
FILT = "due_date >= now/d && due_date < now/d+1d"
summary = []

def ok(r):
    assert 200 <= r.status < 300, (r.status, r.body)
    return r.body

def db(app, sql, *a):
    c = sqlite3.connect("file:%s?mode=ro" % (app.data / "app.db"), uri=True)
    try: return c.execute(sql, a).fetchall()
    finally: c.close()

def full(app):
    """every table row, except volatile session/token content"""
    c = sqlite3.connect("file:%s?mode=ro" % (app.data / "app.db"), uri=True)
    c.row_factory = sqlite3.Row
    try:
        out = {}
        for (n,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall():
            if n in ("sessions", "migration", "user_tokens"): continue
            out[n] = [dict(r) for r in c.execute('select * from "%s"' % n)]
        return out
    finally: c.close()

def diff(a, b):
    d = {}
    for t in a:
        if t not in b: d[t] = "table gone"; continue
        cols = set(a[t][0]) if a[t] else set()
        key = lambda r: json.dumps({k: v for k, v in r.items() if not cols or k in cols}, default=str, sort_keys=True)
        x, y = [key(r) for r in a[t]], [key(r) for r in b[t]]
        for i in list(x):
            if i in y: x.remove(i); y.remove(i)
        if x or y:
            ch = set()
            if len(x) == len(y):
                for p, q in zip(x, y):
                    p, q = json.loads(p), json.loads(q)
                    ch |= {k for k in p if p[k] != q.get(k)}
            d[t] = {"gone": len(x), "new": len(y), "columns": sorted(ch)}
    return d

def up(app): app.stop(); app.version = "2.4.0"; app.start(); app.login(U, P)
def rs(app): app.restart(); app.login(U, P)

# ---- world 3
def seed3(app):
    app.register(U, P)
    a = ok(app.request("PUT", "/projects", {"title": "Warehouse refit"}))["id"]
    for i in range(1, 26): ok(app.request("PUT", "/projects/%d/tasks" % a, {"title": "job %d" % i}))
    b = ok(app.request("PUT", "/projects", {"title": "Other", "identifier": "OTH"}))["id"]
    for i in range(1, 7): ok(app.request("PUT", "/projects/%d/tasks" % b, {"title": "other %d" % i}))
    v = {x["view_kind"]: x["id"] for x in ok(app.request("GET", "/projects/%d/views" % a))}
    vb = {x["view_kind"]: x["id"] for x in ok(app.request("GET", "/projects/%d/views" % b))}
    return dict(a=a, b=b, v=v, vb=vb)

def table(app, p, v):
    out, page = [], 1
    while True:
        r = app.request("GET", "/projects/%d/views/%d/tasks?sort_by[]=index&order_by[]=desc&filter=&filter_include_nulls=false&s=&filter_timezone=UTC&expand[]=comment_count&expand[]=is_unread&page=%d" % (p, v, page))
        out += ok(r)
        if page >= int({k.lower(): x for k, x in r.headers.items()}.get("x-pagination-total-pages", 1)): return out
        page += 1

def cell_text(t):  # models/task.ts constructor, then ProjectTable.vue
    ident = "" if t["identifier"] == "-%d" % t["index"] else t["identifier"]
    return "#%d" % t["index"] if ident == "" else ident

def ident(app, f):
    p = ok(app.request("GET", "/projects/%d" % f["a"])); p["identifier"] = "WRF"
    ok(app.request("POST", "/projects/%d" % f["a"], p))
def pos(value):
    def g(app, f):
        ok(app.request("POST", "/tasks/25/position", {"project_view_id": f["v"]["table"], "position": value}))
    return g

def look3(app, f):
    rows = table(app, f["a"], f["v"]["table"]); ids = [t["id"] for t in rows]
    other = [cell_text(t) for t in table(app, f["b"], f["vb"]["table"])]
    lst = table(app, f["a"], f["v"]["list"])
    return {"rows": len(rows), "distinct": len(set(ids)), "bare": [x for x in map(cell_text, rows) if x[0] == "#"][:3],
            "n_bare": sum(cell_text(t)[0] == "#" for t in rows),
            "dup_raw": [(t["id"], t["index"], t["identifier"], t["position"]) for t in rows if ids.count(t["id"]) > 1],
            "list_view_rows": len(lst), "other_ok": other == ["OTH-%d" % i for i in range(6, 0, -1)]}

def recur(app, f):
    for n in range(1, 81):
        ok(app.request("PUT", "/projects/%d/tasks" % f["a"], {"title": "later %d" % n}))
        rows = table(app, f["a"], f["v"]["table"])
        if any(cell_text(t)[0] == "#" for t in rows) or len(rows) != len({t["id"] for t in rows}):
            return n
    return None

W3 = {"none": [], "restart": [lambda a, f: rs(a)], "identifier": [ident], "position_recalc": [pos(0)], "position_move": [pos(1000)],
      "v240": [lambda a, f: up(a)], "identifier+recalc": [ident, pos(0)], "identifier+move": [ident, pos(1000)],
      "identifier+v240": [ident, lambda a, f: up(a)]}

# ---- worlds 4/5
def due(days, h, m=0, now=None):
    d = datetime.fromtimestamp(now, NYZ).date() + timedelta(days=days)
    return datetime(d.year, d.month, d.day, h, m, tzinfo=NYZ).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def setprof(z):
    def g(app, f):
        s = ok(app.request("GET", "/user"))["settings"]; s["timezone"] = z
        ok(app.request("POST", "/user/settings/general", s))
    return g
def setsrv(z):
    def g(app, f): app.stop(); app.config["service.timezone"] = z; app.start(); app.login(U, P)
    return g
D = {"evening20": (0, 20), "noon": (0, 12), "early0030": (0, 0, 30), "late2330": (0, 23, 30),
     "yday20": (-1, 20), "yday12": (-1, 12), "tmrw0030": (1, 0, 30), "tmrw12": (1, 12)}
def seed45(prof, now):
    def g(app):
        app.register(U, P); f = {}; setprof(prof)(app, f)
        p = ok(app.request("PUT", "/projects", {"title": "P"}))["id"]
        for t, d in D.items():
            ok(app.request("PUT", "/projects/%d/tasks" % p, {"title": t, "due_date": due(*d, now=now) if len(d) == 3 else due(d[0], d[1], 0, now)}))
        s = ok(app.request("PUT", "/filters", {"title": "Due today", "filters": {"filter": FILT}}))
        f["fp"] = -s["id"] - 1
        f["lv"] = [v["id"] for v in ok(app.request("GET", "/projects/%d/views" % f["fp"])) if v["view_kind"] == "list"][0]
        return f
    return g
def look45(app, f):
    z = ok(app.request("GET", "/user"))["settings"]["timezone"]
    q = "/projects/%d/views/%d/tasks?sort_by[]=position&order_by[]=asc&filter=&filter_include_nulls=false&s=&expand[]=subtasks&page=1" % (f["fp"], f["lv"])
    got = {t["title"] for t in ok(app.request("GET", q + "&filter_timezone=" + z))}
    notz = {t["title"] for t in ok(app.request("GET", q))}
    want = {t for t, d in D.items() if d[0] == 0}
    return {"evening_listed": "evening20" in got, "exact_day": got == want, "missing": sorted(want - got),
            "extra": sorted(got - want), "same_without_tz_param": got == notz}
W4 = {"none": [], "restart": [lambda a, f: rs(a)], "v240": [lambda a, f: up(a)], "profile_utc": [setprof("UTC")], "server_utc": [setsrv("UTC")]}
W5 = {"none": [], "restart": [lambda a, f: rs(a)], "v240": [lambda a, f: up(a)], "profile_ny": [setprof(NY)], "server_ny": [setsrv(NY)]}

def world(name, seed, look, cells, cfg, clock, after=None):
    for cell, acts in cells.items():          # every cell seeds a brand new instance
        with start("2.3.0", config=cfg, clock_start=clock) as app:
            f = seed(app); before = look(app, f); d0 = full(app)
            for a in acts: a(app, f)
            res = {"world": name, "cell": cell, "before": before, "after": look(app, f), "db_diff": diff(d0, full(app)),
                   "server_date": app.request("GET", "/info").headers.get("Date")}
            if after and cell in after: res["tasks_until_recurrence"] = after[cell](app, f)
            (OUT / ("%s_%s.jsonl" % (name, cell))).write_text("".join(json.dumps(r) + "\n" for r in app.records + [res]))
        summary.append(res); print(json.dumps({k: v for k, v in res.items() if k != "before"}), flush=True)

world("w3", seed3, look3, W3, {"service.timezone": "UTC"}, None,
      {"identifier+recalc": recur, "identifier+move": recur, "identifier+v240": recur})
fixed = int(datetime(2026, 12, 16, 15, tzinfo=timezone.utc).timestamp())
for tag, clk in (("fixed", fixed), ("real", None)):
    now = clk or int(time.time())
    if datetime.fromtimestamp(now, NYZ).date() != datetime.fromtimestamp(now, timezone.utc).date(): print("skip", tag); continue
    world("w4" + tag, seed45(NY, now), look45, W4, {"service.timezone": NY}, clk)
    world("w5" + tag, seed45("UTC", now), look45, W5, {"service.timezone": "UTC"}, clk)
(OUT / "summary.json").write_text(json.dumps(summary, indent=1))
