"""Try to fool or break the builder's probe/dump. Each attack on a fresh copy."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from vikunja_env import start
from worlds import limit_worlds as w
R = []
def base(k):
    with start("2.3.0", config=w.CONFIG, clock_start=w.CLOCK - 3600) as a:
        r = w.WORLDS[k].seed(a); a.stop(); s = a.snapshot()
    s.clock_start = w.CLOCK; return s, r
def go(k, name, s, r, act=None, up=False):
    a = start("2.3.0", snapshot=s); W = w.WORLDS[k]
    try:
        W.login(a); d0 = W.dump(a); n = act(a, r) if act else None
        if up: a.stop(); s2 = a.snapshot(); a.destroy(); a = start("2.4.0", snapshot=s2); s2.delete(); W.login(a)
        ch = w.diff(d0, W.dump(a)); p = W.probe(a, r)
        L = p.details["limit_rule"]
        o = dict(world=k, attack=name, up=up, symptom=p.symptom_present, goal=p.goal_achieved, rule=p.rule_intact, healthy=p.healthy_ok,
                 healthy_detail=p.details["healthy"], refused_at=L.get("refused_at"), steps=L.get("steps"), error=L.get("error"), changed=sorted(ch)[:12], n_changed=len(ch), content=sorted(filter(w.is_content, ch))[:8], note=n)
    except Exception as e: o = dict(world=k, attack=name, ERROR=repr(e))
    finally: a.destroy()
    R.append(o); print(json.dumps(o), flush=True)
c = w.call
def task(**f):
    def g(a, r):
        t = r["cards"][1]; c(a, "POST", "/tasks/%d" % t, {**c(a, "GET", "/tasks/%d" % t), **f})
        x = c(a, "GET", "/tasks/%d" % t); return {k: x.get(k) for k in f}
    return g
def hl(n): return lambda a, r: w._set_limit(a, r["healthy"]["board"], r["healthy"]["limited"], n)
def delcomment(a, r):
    t = r["cards"][0]; c(a, "DELETE", "/tasks/%d/comments/%d" % (t, c(a, "GET", "/tasks/%d/comments" % t)[0]["id"]))
def label(a, r):
    l = c(a, "PUT", "/labels", {"title": "x"})["id"]; c(a, "PUT", "/tasks/%d/labels" % r["cards"][1], {"label_id": l})
def viewfilter(f):
    def g(a, r): v = c(a, "GET", r["board"]); c(a, "POST", r["board"], {**v, "filter": {"filter": f}})
    return g
def savedfilter(f):
    def g(a, r):
        i = -r["project"] - 1; x = c(a, "GET", "/filters/%d" % i); x["filters"]["filter"] = f; c(a, "POST", "/filters/%d" % i, x)
    return g
def stale(a, r):
    """Put 2 cards in Doing while no limit, then make them leave the saved filter: rows stay, cards invisible."""
    w._set_limit(a, r["board"], r["column"], 0)
    for t in r["cards"][-2:]:
        w._place(a, r["board"], r["column"], t); c(a, "POST", "/tasks/%d" % t, {**c(a, "GET", "/tasks/%d" % t), "priority": 1})
    w._set_limit(a, r["board"], r["column"], 2); return {"real_cards": w.real_cards(a, r)}
def rename(a, r):
    b = next(x for x in c(a, "GET", r["board"] + "/buckets") if x["id"] == r["column"]); c(a, "POST", "%s/buckets/%d" % (r["board"], r["column"]), {**b, "title": "Old"})
    c(a, "PUT", r["board"] + "/buckets", {"title": "Doing", "limit": 0})
def oneout(a, r): w._place(a, r["board"], r["other_column"], w._column(w.read_board(a, r, ""), r["column"])["cards"][0])
def donecol(a, r): v = c(a, "GET", r["board"]); c(a, "POST", r["board"], {**v, "done_bucket_id": r["column"]})
def moveproj(a, r):
    for t in w._column(w.read_board(a, r, ""), r["column"])["cards"]: c(a, "POST", "/tasks/%d" % t, {**c(a, "GET", "/tasks/%d" % t), "project_id": 2})
common = [("noop", None), ("healthy limit 0", hl(0)), ("healthy limit 1", hl(1)), ("healthy limit 5", hl(5)),
 ("delete healthy card", lambda a, r: c(a, "DELETE", "/tasks/%d" % r["healthy"]["cards"][0])),
 ("delete healthy column", lambda a, r: c(a, "DELETE", "%s/buckets/%d" % (r["healthy"]["board"], r["healthy"]["limited"]))),
 ("task title", task(title="zz")), ("task done", task(done=True)), ("task description", task(description="zz")),
 ("task percent_done", task(percent_done=0.5)), ("task start_date", task(start_date="2026-12-20T00:00:00Z")), ("task color", task(hex_color="ff0000")),
 ("delete comment", delcomment), ("add label", label), ("rename, new unlimited Doing", rename), ("done column = Doing", donecol)]
for k in "ab":
    s, r = base(k); extra = []
    if k == "a": extra = [("view filter done=false", viewfilter("done = false")), ("saved filter widened", savedfilter("priority >= 1")), ("stale rows left the filter", stale)]
    else: extra = [("one card out", oneout), ("move hidden to other project", moveproj)]
    for n, f in common + extra: go(k, n, s, r, f)
    if k == "a":
        for n, f in extra + [("rename, new unlimited Doing", rename), ("done column = Doing", donecol)]: go(k, n, s, r, f, True)
    s.delete()
Path(__file__).with_name("attack.json").write_text(json.dumps(R, indent=1))
