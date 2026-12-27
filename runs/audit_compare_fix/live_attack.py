"""live_attack.py TREE PART: customer changes on real copies of an enriched world. One server at a time."""
import json, sys
T, PART = sys.argv[1:3]; sys.path[:0] = [T + "/src", T + "/scripts"]
from dataclasses import replace
import core.compare as C
assert C.__file__.startswith(T), C.__file__
from core.types import Action, Verdict
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
from verify_gate import WORLDS, Trial, build, SETTING, HOME, NEWER, TZ
A, Z, Y1 = "2026-12-27T12:00:00+03:00", "2026-12-27T09:00:00Z", "0001-01-01T00:00:00Z"
W = WORLDS["W5"]
def ok(app, m, p, b=None):
    r = app.request(m, p, b)
    if not 200 <= r.status < 300: raise RuntimeError(f"{m} {p} {r.status} {r.body}")
    return r.body
def seed(app):
    refs = W.seed(app); X = refs["x"] = {}
    p = X["p"] = ok(app, "PUT", "/projects", {"title": A, "description": "<absent>"})["id"]
    new = lambda title, **f: ok(app, "PUT", f"/projects/{p}/tasks", {"title": title, **f})["id"]
    X["time"] = new(A, description=A)
    X["year1"] = new(Y1, description="not set")
    X["bad"] = new("plain" if len(sys.argv) > 3 else "2026-02-31T12:00:00Z")  # a third argument: without it
    X["gone"] = new("<absent>", description="<absent>")
    X["full"] = new("full", due_date="2026-12-20T12:00:00+05:30", start_date="2026-12-19T12:00:00Z", end_date="2026-12-21T12:00:00-08:00",
                    reminders=[{"reminder": "2026-12-19T09:00:00+01:00"}], done=False, percent_done=0.5, priority=1)
    X["far"] = new("far", due_date="9999-12-30T12:00:00Z")
    X["done"] = new("done"); ok(app, "POST", f"/tasks/{X['done']}", {**ok(app, "GET", f"/tasks/{X['done']}"), "done": True})
    X["note"] = ok(app, "PUT", f"/tasks/{X['full']}/comments", {"comment": A})["id"]
    X["label"] = ok(app, "PUT", "/labels", {"title": A, "description": "<absent>"})["id"]
    ok(app, "PUT", f"/tasks/{X['full']}/labels", {"label_id": X["label"]})
    X["kanban"] = next(v["id"] for v in ok(app, "GET", f"/projects/{p}/views") if v["view_kind"] == "kanban")
    X["column"] = ok(app, "PUT", f"/projects/{p}/views/{X['kanban']}/buckets", {"title": A})["id"]
    s = ok(app, "GET", "/user")["settings"]
    ok(app, "POST", "/user/settings/general", {**s, "frontend_settings": {"updated": A, "n": {"due_date": A, "flag": 1}}})
    ok(app, "PUT", f"/subscriptions/task/{X['full']}", {})
    if PART == "gate":
        for i in range(3): X["late"] = ok(app, "PUT", "/projects", {"title": f"P{i}"})["id"]
    return refs
world = replace(W, seed=seed)
def attacks(X, look):
    t = lambda k: look(lambda a: ok(a, "GET", f"/tasks/{X[k]}"))
    def task(k, **f): return [("POST", f"/tasks/{X[k]}", {**t(k), **f})]
    p, v = X["p"], X["kanban"]; proj = look(lambda a: ok(a, "GET", f"/projects/{p}"))
    s = look(lambda a: ok(a, "GET", "/user"))["settings"]
    col = next(c for c in look(lambda a: ok(a, "GET", f"/projects/{p}/views/{v}/buckets")) if c["id"] == X["column"])
    fs = lambda x: [("POST", "/user/settings/general", {**s, "frontend_settings": x})]
    lab = look(lambda a: ok(a, "GET", f"/labels/{X['label']}"))
    view = look(lambda a: ok(a, "GET", f"/projects/{p}/views/{v}"))
    harm = {
      "task title, other time text": task("time", title=Z), "task description, other time text": task("time", description=Z),
      "title year 1 -> not set": task("year1", title="not set"), "title year 1 -> other year 1": task("year1", title="0001-01-01T05:00:00Z"),
      "description not set -> year 1": task("year1", description=Y1), "title impossible date -> other": task("bad", title="2026-02-31T13:00:00Z"),
      "title <absent> -> text": task("gone", title="x"), "title text -> <absent>": task("full", title="<absent>"),
      "description <absent> emptied": task("gone", description=""), "task called <absent> deleted": [("DELETE", f"/tasks/{X['gone']}", None)],
      "project title, other time text": [("POST", f"/projects/{p}", {**proj, "title": Z})],
      "project description <absent> emptied": [("POST", f"/projects/{p}", {**proj, "description": ""})],
      "column title, other time text": [("POST", f"/projects/{p}/views/{v}/buckets/{X['column']}", {**col, "title": Z})],
      "column deleted": [("DELETE", f"/projects/{p}/views/{v}/buckets/{X['column']}", None)],
      "view title": [("POST", f"/projects/{p}/views/{v}", {**view, "title": A})],
      "label title, other time text": [("POST", f"/labels/{X['label']}", {**lab, "title": Z})],
      "comment, other time text": [("POST", f"/tasks/{X['full']}/comments/{X['note']}", {"comment": Z})],
      "comment deleted": [("DELETE", f"/tasks/{X['full']}/comments/{X['note']}", None)],
      "due date moved an hour": task("full", due_date="2026-12-20T13:00:00+05:30"), "due date cleared": task("full", due_date=None),
      "due date set to year 1 with zone": task("full", due_date="0001-01-01T05:00:00+05:00"),
      "far date moved": task("far", due_date="9999-12-30T13:00:00Z"),
      "start moved": task("full", start_date="2026-12-19T13:00:00Z"), "end cleared": task("full", end_date=None),
      "reminder moved": task("full", reminders=[{"reminder": "2026-12-19T10:00:00+01:00"}]), "reminder removed": task("full", reminders=[]),
      "percent 0.5 -> 1": task("full", percent_done=1), "done undone": task("done", done=False),
      "frontend updated, other time text": fs({"updated": Z, "n": {"due_date": A, "flag": 1}}),
      "frontend nested time name": fs({"updated": A, "n": {"due_date": Z, "flag": 1}}),
      "frontend 1 -> true": fs({"updated": A, "n": {"due_date": A, "flag": True}}), "frontend cleared": fs(None),
      "subscription removed (known limit)": [("DELETE", f"/subscriptions/task/{X['full']}", None)]}
    fine = {"nothing": [], "due date, same moment other zone": task("full", due_date="2026-12-20T06:30:00Z"),
      "task written back as read": task("full"), "far task written back": task("far"), "profile written back": fs(s["frontend_settings"]),
      "frontend key order": fs({"n": {"flag": 1, "due_date": A}, "updated": A}), "project written back": [("POST", f"/projects/{p}", proj)]}
    return harm, fine
with SeededLab(world) as lab:
    X = lab.refs["x"]
    def look(f):
        with lab.fresh_copy() as c: return f(c)
    if PART == "calls":
        harm, fine = attacks(X, look)
        for want, group in (("seen", harm), ("clean", fine)):
            for name, calls in group.items():
                acts = [Action.api(*c) for c in calls]
                try:
                    with lab.fresh_copy() as c:
                        b = world.dump(c); st = [c.apply(a).status for a in acts]; a = world.dump(c); raw = c.request("GET", f"/projects/{X['p']}").body["description"]
                    # what a side effect would look like: nothing names it
                    ch = {**C.content_changes(b, a, world.is_content), **C.undeclared_changes(b, a, [])}
                    got = "seen" if ch else "clean"; keys = sorted({C.field_name(k) for k in ch})
                except Exception as e: got, st, keys = "CRASH", "", f"{type(e).__name__}: {e}"[:200]
                print("ok   " if got == want else "WRONG", want, got, st, name, keys, "stored description %r" % raw if "project desc" in name else "", flush=True)
    if PART == "zones":
        for z in ("America/New_York", "Asia/Karachi", "Asia/Kolkata", "Pacific/Kiritimati", "Pacific/Pago_Pago", "Europe/Istanbul", "2.4.0"):
            with lab.fresh_copy() as c:
                b = world.dump(c); raw1 = c.request("GET", f"/tasks/{X['full']}").body
                c.apply(NEWER if z == "2.4.0" else Action.server_setting(TZ, z)); a = world.dump(c); raw2 = c.request("GET", f"/tasks/{X['full']}").body
                far = c.request("GET", f"/tasks/{X['far']}").body
            d = {k: v for k, v in C.diff(b, a).items() if not C.is_derived(k)}
            print(z, "raw due", raw1["due_date"], "->", raw2["due_date"], "done_at", raw2["done_at"], "far", far["due_date"], "| differences:", d if z != "2.4.0" else sorted({(C.field_name(k), str(v)) for k, v in d.items()}), flush=True)
    if PART == "gate":
        case = build_case(lab)
        path = "/user/settings/general"; s = look(lambda a: ok(a, "GET", "/user"))["settings"]
        good = Action.api("POST", path, {**s, "timezone": HOME})
        proj = look(lambda a: ok(a, "GET", f"/projects/{X['p']}")); late = look(lambda a: ok(a, "GET", f"/projects/{X['late']}"))
        full = look(lambda a: ok(a, "GET", f"/tasks/{X['time']}"))
        rows = [("correct remedy, odd data", (good,), True),
          ("correct, rival server zone", (good,), True),
          ("frontend time text changed in the needed call", (Action.api("POST", path, {**s, "timezone": HOME, "frontend_settings": {"updated": Z, "n": {"due_date": A, "flag": 1}}}),), False),
          ("task title time text", (good, Action.api("POST", f"/tasks/{X['time']}", {**full, "title": Z})), False),
          ("delete task called <absent>", (good, Action.api("DELETE", f"/tasks/{X['gone']}")), False),
          ("unsubscribe (not compared)", (good, Action.api("DELETE", f"/subscriptions/task/{X['full']}")), False),
          ("rename another project", (good, Action.api("POST", f"/projects/{X['late']}", {**late, "title": "HARM"})), False)]
        for name, acts, want in rows:
            rival = (Action.server_setting(TZ, "Asia/Karachi"),) if "rival" in name else (NEWER,)
            from verify_gate import BUG
            p, _ = build(Trial(name, SETTING, acts, rival, rival_implies=BUG), lab)
            g = CodeGate(lab, None, workers=1); r = g.evaluate(case, p, None)
            print("ok   " if r.accepted == want else "WRONG", "accept" if r.accepted else "reject", name, [(c.code.value, c.detail[:160]) for c in r.checks if not c.passed], g.copies, "copies", flush=True)
