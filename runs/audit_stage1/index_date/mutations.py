"""Do the author's healthy()/state() notice deliberate damage?"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from vikunja_env import start
from worlds import index_world as I, date_worlds as D
def rq(m, p, **b): return lambda a, f: I._ok(a.request(m, p.format(**f), b or None))
def edit(path, **b):
    def g(a, f):
        p = path.format(**f); o = I._ok(a.request("GET", p)); I._ok(a.request("POST", p, {**o, **b}))
    return g
def setting(**b):
    def g(a, f):
        s = I._ok(a.request("GET", "/user"))["settings"]; I._ok(a.request("POST", "/user/settings/general", {**s, **b}))
    return g
def filt(text):
    def g(a, f):
        o = I._ok(a.request("GET", "/filters/%d" % f["filter"])); o["filters"]["filter"] = text; I._ok(a.request("POST", "/filters/%d" % f["filter"], o))
    return g
now = int(datetime(2026, 12, 16, 15, tzinfo=timezone.utc).timestamp())
def run(w, seed, cfg, clk, muts):
    with start("2.3.0", config=cfg, clock_start=clk) as a:
        f = seed(a); a.stop(); s = a.snapshot()
    for n, m in muts.items():
        with start("2.3.0", snapshot=s) as a:
            a.login(w.USER, w.PASSWORD); b = w.state(a, f)
            try: m(a, f); h = w.healthy(a, f)
            except Exception as e: h = "ERR " + str(e)[:90]
            try: c = w.state(a, f) != b
            except Exception as e: c = "ERR " + str(e)[:90]
            print(json.dumps({"world": w.__name__, "damage": n, "healthy": h, "state_changed": c}), flush=True)
    s.delete()
run(I, I.seed, I.CONFIG, None, {
 "none": lambda a, f: None, "other project identifier changed": edit("/projects/{other_project}", identifier="ZZ"),
 "other project task deleted": rq("DELETE", "/tasks/28"), "main task deleted": rq("DELETE", "/tasks/3"),
 "main task done": edit("/tasks/3", done=True), "main task priority": edit("/tasks/3", priority=5),
 "main project archived": edit("/projects/{project}", is_archived=True),
 "main project description": edit("/projects/{project}", description="x"),
 "list view deleted": rq("DELETE", "/projects/{project}/views/5"),
 "profile name": setting(name="x")})
run(D, lambda a: D.seed(a, "a", now), D.config("a"), now, {
 "none": lambda a, f: None, "today noon task deleted": rq("DELETE", "/tasks/2"), "due date moved": edit("/tasks/3", due_date="2026-12-16T17:00:00Z"),
 "filter widened": filt("due_date >= now/d-2d && due_date < now/d+3d"), "filter equivalent rewrite": filt("due_date >= now/d && due_date < now/d+24h"),
 "task priority": edit("/tasks/2", priority=5), "profile week_start+name": setting(week_start=3, name="x"),
 "filter title": edit("/filters/{filter}", title="zzz")})
