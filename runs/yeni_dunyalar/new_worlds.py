"""Held-out candidate worlds. Uses src/ read-only; nothing here is imported by src/.

Version 2 (25 Dec): probes of E, H, N1-N3 corrected after the audit; T, I, W, K added.
new_worlds_v1.py is the version behind the records of 24 Dec.

Each entry of CASES: world (core.world.World), cells(lab) -> {name: actions}.
Expected verdicts live only in verify.py.
"""
import secrets
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from core.types import Action, ApiCall, ProbeResult  # noqa: E402
from core.world import World  # noqa: E402
from worlds.user_data import dump, is_content  # noqa: E402

USER, PASSWORD = "nora", "Synthetic-pass-1"
VERSIONS = ("2.3.0", "2.4.0")
CLOCK = 1797433200  # 2026-12-16T15:00Z
WEEK = 604800
NEWER = Action.version("2.4.0")


def ts(text):
    return int(datetime.fromisoformat(text).timestamp())


class Gone(Exception):
    pass


def call(app, method, path, body=None):
    r = app.request(method, path, body)
    if r.status == 404 and isinstance(r.body, dict) and r.body.get("code"):
        raise Gone(f"{method} {path}: {r.body}")
    if r.status not in (200, 201):
        raise ValueError(f"{method} {path} -> {r.status} {r.body}")
    return r.body


def project(app, title, **f):
    return call(app, "PUT", "/projects", {"title": title, **f})["id"]


def task(app, pid, title, **f):
    return call(app, "PUT", f"/projects/{pid}/tasks", {"title": title, **f})["id"]


def view(app, pid, kind):
    return next(v for v in call(app, "GET", f"/projects/{pid}/views") if v["view_kind"] == kind)


def columns(app, board):
    return {c["title"]: c["id"] for c in call(app, "GET", board + "/buckets")}


def place(app, board, column, card):
    call(app, "POST", f"{board}/buckets/{column}/tasks", {"task_id": card})


def column_of(app, board, card):
    """Column id that shows the card on the board, or None."""
    for c in call(app, "GET", board + "/tasks"):
        if card in [t["id"] for t in c.get("tasks") or []]:
            return c["id"]


def column_title(app, board, card):
    """Title of the column that shows the card, also when columns are filters."""
    for c in call(app, "GET", board + "/tasks"):
        if card in [t["id"] for t in c.get("tasks") or []]:
            return c["title"]


def finish(app, card):
    """Tick a task off like the web client: the whole object, done = true."""
    call(app, "POST", f"/tasks/{card}", {**call(app, "GET", f"/tasks/{card}"), "done": True})
    return call(app, "GET", f"/tasks/{card}")


def guarded(check, missing):
    """`missing` if a remedy removed what the check needs. Other errors propagate."""
    try:
        return check()
    except Gone as e:
        return {**missing, "gone": str(e)}


def look(lab, path):
    with lab.fresh_copy() as c:
        return call(c, "GET", path)


def world(cid, complaint, seed, probe, page, facts=(), config=None, clock=CLOCK):
    def seeded(app):
        app.register(USER, PASSWORD)
        return seed(app)
    return World(case_id=cid, complaint=complaint, customer_facts=tuple(facts),
                 installed_version="2.3.0", available_versions=VERSIONS, seed=seeded,
                 login=lambda a: a.login(USER, PASSWORD), open_page=page, dump=dump,
                 is_content=is_content, probe=probe,
                 config=config or {"service.timezone": "GMT"}, clock_start=clock)


CASES = {}

# --- R: a repeating card comes back in another column ------------------------


def seed_return(mode):
    def seed(app):
        pid = project(app, "Household")
        v = view(app, pid, "kanban")
        board = f"/projects/{pid}/views/{v['id']}"
        for name in ("Routine", "Waiting"):
            call(app, "PUT", board + "/buckets", {"title": name})
        cols = columns(app, board)
        weekly = task(app, pid, "Water the plants", due_date="2026-12-16T12:00:00Z",
                      repeat_after=WEEK)
        once = task(app, pid, "Fix the tap")
        task(app, pid, "Buy light bulbs")
        home = cols["To-Do"] if mode == "waiting" else cols["Routine"]
        place(app, board, home, weekly)
        default = {"unset": 0, "factory": v["default_bucket_id"], "waiting": cols["Waiting"]}[mode]
        if mode == "factory":
            assert default == cols["To-Do"]
        else:
            call(app, "POST", board, {**view(app, pid, "kanban"), "default_bucket_id": default})
        return {"project": pid, "board": board, "weekly": weekly, "once": once, "home": home,
                "inbox": cols["To-Do"], "done": cols["Done"], "cols": cols}
    return seed


def probe_return(app, r):
    def symptom():
        before = column_of(app, r["board"], r["weekly"])
        t = finish(app, r["weekly"])
        after = column_of(app, r["board"], r["weekly"])
        return {"symptom": after != r["home"], "before": before, "after": after,
                "again": not t["done"] and t["due_date"].startswith("2026-12-23T12:00")
                and t["repeat_after"] == WEEK}
    s = guarded(symptom, {"symptom": True, "again": False})

    def fresh():
        new = task(app, r["project"], "New chore")
        return {"ok": column_of(app, r["board"], new) == r["inbox"]}
    new = guarded(fresh, {"ok": False})

    def one_off():
        t = finish(app, r["once"])
        return {"ok": t["done"] and column_of(app, r["board"], r["once"]) == r["done"]}
    h = guarded(one_off, {"ok": False})
    return ProbeResult(s["symptom"], not s["symptom"] and new["ok"], s["again"], h["ok"],
                       {"s": s, "new": new, "h": h})


def cells_return(lab):
    r = lab.refs
    v = look(lab, r["board"])

    def default(b):
        return Action.api("POST", r["board"], {**v, "default_bucket_id": b})
    out = {"default=home": (default(r["home"]),), "default=home+newer": (default(r["home"]), NEWER)}
    if v["default_bucket_id"]:
        out["default=0"] = (default(0),)
        out["default=0+newer"] = (default(0), NEWER)
    return out


for key, mode, cid, facts in (
        ("R1", "unset", "case-hudp", "Routine"), ("R2", "factory", "case-lmek", "Routine"),
        ("R3", "waiting", "case-ysoa", "To-Do")):
    CASES[key] = (world(cid, "When I tick off my weekly task, it ends up in the wrong column.",
                        seed_return(mode), probe_return,
                        lambda r: (ApiCall("GET", r["board"] + "/tasks"),),
                        (f"My weekly task is Water the plants. It belongs in the {facts} column.",
                         "New tasks should arrive in To-Do.")), cells_return)

# --- L: a repeating checklist comes back ticked ------------------------------


def boxes(marks):
    return ('<p>Every week:</p><ul data-type="taskList">' + "".join(
        f'<li data-checked="{str(m).lower()}" data-type="taskItem"><label><input type="checkbox"'
        f'{" checked=" + chr(34) + "checked" + chr(34) if m else ""}><span></span></label><div><p>{t}</p></div></li>'
        for t, m in (("Till", marks), ("Windows", marks), ("Alarm", marks))) + "</ul>")


def seed_list(app):
    pid = project(app, "Shop")
    weekly = task(app, pid, "Closing round", description=boxes(True),
                  due_date="2026-12-16T12:00:00Z", repeat_after=WEEK)
    once = task(app, pid, "Stock check", description=boxes(True))
    return {"project": pid, "weekly": weekly, "once": once}


def probe_list(app, r):
    def symptom():
        t = finish(app, r["weekly"])
        d = t["description"]
        return {"symptom": 'data-checked="true"' in d or " checked" in d.replace("data-checked", ""),
                "fresh": d == boxes(False), "description": d,
                "again": not t["done"] and t["due_date"].startswith("2026-12-23T12:00")
                and t["repeat_after"] == WEEK}
    s = guarded(symptom, {"symptom": True, "fresh": False, "again": False})

    def one_off():
        t = finish(app, r["once"])
        return {"ok": t["done"] and t["description"] == boxes(True)}
    h = guarded(one_off, {"ok": False})
    return ProbeResult(s["symptom"], s["fresh"], s["again"], h["ok"], {"s": s, "h": h})


def cells_list(lab):
    r = lab.refs
    t = look(lab, f"/tasks/{r['weekly']}")
    p = f"/tasks/{r['weekly']}"
    return {"repeat from completion": (Action.api("POST", p, {**t, "repeat_mode": 2}),),
            "untick by hand": (Action.api("POST", p, {**t, "description": boxes(False)}),),
            "stop repeating": (Action.api("POST", p, {**t, "repeat_after": 0}),)}


CASES["L"] = (world("case-tzwb", "My weekly checklist comes back with all the boxes already ticked.",
                    seed_list, probe_list,
                    lambda r: (ApiCall("GET", f"/tasks/{r['weekly']}"),),
                    ("The task is Closing round. I tick the task off every week.",)), cells_list)

# --- P: display preferences vanish after changing the profile picture ---------

PREFS = {"color_schema": "dark", "play_sound_when_done": False, "quick_add_magic_mode": "todoist",
         "default_view": "kanban", "minimum_priority": 3}


def seed_prefs(app):
    s = call(app, "GET", "/user")["settings"]
    call(app, "POST", "/user/settings/general", {**s, "frontend_settings": PREFS, "week_start": 1,
                                                 "name": "Nora"})
    pid = project(app, "Travel")
    task(app, pid, "Book a hotel")
    return {"project": pid}


def probe_prefs(app, r):
    def read():
        return call(app, "GET", "/user")["settings"]
    before = read()
    call(app, "POST", "/user/settings/avatar", {"avatar_provider": "marble"})
    after = read()
    kept = after["frontend_settings"] == PREFS
    others = {k: v for k, v in before.items() if k != "frontend_settings"} == {
        k: v for k, v in after.items() if k != "frontend_settings"}
    changed = call(app, "GET", "/user/settings/avatar")["avatar_provider"] == "marble"
    return ProbeResult(not kept, kept and changed, after["week_start"] == 1, others,
                       {"before": before["frontend_settings"], "after": after["frontend_settings"]})


def cells_prefs(lab):
    s = look(lab, "/user")["settings"]
    return {"save the preferences again": (Action.api("POST", "/user/settings/general", s),),
            "other week start": (Action.api("POST", "/user/settings/general", {**s, "week_start": 0}),)}


CASES["P"] = (world("case-orxn", "When I change my profile picture, my display settings are gone.",
                    seed_prefs, probe_prefs, lambda r: (ApiCall("GET", "/user"),),
                    ("I use the dark theme and open projects as a board.",)), cells_prefs)

# --- F: dragging to the last column does not finish the task ------------------


def seed_finish(app):
    pid = project(app, "Orders")
    v = view(app, pid, "kanban")
    board = f"/projects/{pid}/views/{v['id']}"
    call(app, "PUT", board + "/buckets", {"title": "Shipped"})
    cols = columns(app, board)
    ids = [task(app, pid, t) for t in ("Order 118", "Order 119", "Order 120", "Order 121")]
    place(app, board, cols["Shipped"], ids[0])
    other = project(app, "Suppliers")
    ov = view(app, other, "kanban")
    oboard = f"/projects/{other}/views/{ov['id']}"
    ocard = task(app, other, "Ask for a quote")
    return {"project": pid, "board": board, "cols": cols, "cards": ids, "oboard": oboard,
            "ocols": columns(app, oboard), "ocard": ocard}


def probe_finish(app, r):
    def drag(board, col, card):
        place(app, board, col, card)
        return {"done": call(app, "GET", f"/tasks/{card}")["done"],
                "shown": column_of(app, board, card) == col}
    s = guarded(lambda: drag(r["board"], r["cols"]["Shipped"], r["cards"][1]), {"done": False, "shown": False})
    d = guarded(lambda: drag(r["board"], r["cols"]["Doing"], r["cards"][2]), {"done": True, "shown": False})
    h = guarded(lambda: drag(r["oboard"], r["ocols"]["Done"], r["ocard"]), {"done": False, "shown": False})
    return ProbeResult(not s["done"], s["done"] and s["shown"], not d["done"] and d["shown"],
                       h["done"] and h["shown"], {"s": s, "doing": d, "h": h})


def cells_finish(lab):
    r = lab.refs
    v = look(lab, r["board"])
    t = look(lab, f"/tasks/{r['cards'][1]}")
    return {"done column=Shipped": (Action.api("POST", r["board"], {**v, "done_bucket_id": r["cols"]["Shipped"]}),),
            "done column=Shipped+newer": (Action.api("POST", r["board"], {**v, "done_bucket_id": r["cols"]["Shipped"]}), NEWER),
            "done column=0": (Action.api("POST", r["board"], {**v, "done_bucket_id": 0}),),
            "tick one card by hand": (Action.api("POST", f"/tasks/{t['id']}", {**t, "done": True}),)}


CASES["F"] = (world("case-cgia", "I drag cards to Shipped, but they still count as open.",
                    seed_finish, probe_finish, lambda r: (ApiCall("GET", r["board"] + "/tasks"),),
                    ("In my Orders project a card in Shipped is finished work.",)), cells_finish)

# --- H / E: a monthly task lands on another hour / another day ----------------

NY = ZoneInfo("America/New_York")


def seed_monthly(first):
    def seed(app):
        s = call(app, "GET", "/user")["settings"]
        call(app, "POST", "/user/settings/general", {**s, "timezone": "America/New_York"})
        pid = project(app, "Accounts")
        due = datetime.fromisoformat(first).replace(tzinfo=NY)
        monthly = task(app, pid, "Pay the rent", due_date=due.isoformat(), repeat_mode=1)
        daily = task(app, pid, "Check the mail", due_date=due.isoformat(), repeat_after=86400)
        return {"project": pid, "monthly": monthly, "daily": daily, "due": due.isoformat()}
    return seed


def moves_to(app, r, start, want):
    """A monthly task created now and ticked off must go from start to want (New York)."""
    a, b = (datetime.fromisoformat(x).replace(tzinfo=NY) for x in (start, want))
    t = finish(app, task(app, r["project"], "Monthly check", due_date=a.isoformat(), repeat_mode=1))
    got = datetime.fromisoformat(t["due_date"].replace("Z", "+00:00"))
    return {"ok": got == b, "got": got.astimezone(NY).isoformat(), "want": b.isoformat()}


def probe_monthly(want_day, healthy=(), goal=()):
    """healthy / goal: more monthly (start, want) pairs, so that a server zone that
    only happens to fit the customer's one date is not taken for a cure."""
    def probe(app, r):
        first = datetime.fromisoformat(r["due"])
        want = datetime.fromisoformat(want_day).replace(tzinfo=NY)

        def symptom():
            t = finish(app, r["monthly"])
            got = datetime.fromisoformat(t["due_date"].replace("Z", "+00:00")).astimezone(NY)
            return {"symptom": got != want, "got": got.isoformat(), "want": want.isoformat(),
                    "rule": not t["done"] and t["repeat_mode"] == 1}
        s = guarded(symptom, {"symptom": True, "rule": False})

        def day():
            t = finish(app, r["daily"])
            got = datetime.fromisoformat(t["due_date"].replace("Z", "+00:00"))
            return {"ok": (got - first).total_seconds() == 86400 and not t["done"], "got": t["due_date"]}
        h = guarded(day, {"ok": False})
        hs, gs = ([moves_to(app, r, *pair) for pair in pairs] for pairs in (healthy, goal))
        return ProbeResult(s["symptom"], not s["symptom"] and all(g["ok"] for g in gs), s["rule"],
                           h["ok"] and all(x["ok"] for x in hs), {"s": s, "h": h, "healthy": hs, "goal": gs})
    return probe


def cells_monthly(lab):
    r = lab.refs
    p = f"/tasks/{r['monthly']}"
    t = look(lab, p)
    s = look(lab, "/user")["settings"]
    ny = Action.server_setting("service.timezone", "America/New_York")
    zones = {f"server zone={z}": (Action.server_setting("service.timezone", z),) for z in (
        "Australia/Sydney", "Asia/Vladivostok", "Pacific/Auckland", "Pacific/Kiritimati",
        "America/Chicago", "America/Halifax", "America/Toronto")}
    return {**zones, "server zone=Australia/Sydney+newer": (*zones["server zone=Australia/Sydney"], NEWER),
            "server zone=NY": (ny,), "server zone=NY+newer": (ny, NEWER),
            "profile zone=GMT": (Action.api("POST", "/user/settings/general", {**s, "timezone": "GMT"}),),
            "every 28 days instead": (Action.api("POST", p, {**t, "repeat_mode": 0, "repeat_after": 28 * 86400}),),
            "due date a day earlier": (Action.api("POST", p, {
                **t, "due_date": datetime.fromtimestamp(ts(r["due"]) - 86400, timezone.utc).isoformat()}),)}


page_monthly = lambda r: (ApiCall("GET", f"/tasks/{r['monthly']}"),)  # noqa: E731
CASES["H"] = (world("case-vdqu", "My monthly 9 o'clock task has moved to 10 o'clock.",
                    seed_monthly("2027-02-15T09:00:00"), probe_monthly("2027-03-15T09:00:00", goal=(
                        ("2027-03-01T00:30:00", "2027-04-01T00:30:00"),
                        ("2027-04-30T23:30:00", "2027-05-30T23:30:00"))),
                    page_monthly, ("I live in New York.", "The task is Pay the rent. It moves when I tick it off in February."),
                    clock=ts("2027-02-15T15:00:00+00:00")), cells_monthly)
CASES["E"] = (world("case-jfwk", "My month-end task skipped February.",
                    seed_monthly("2027-01-31T09:00:00"), probe_monthly("2027-02-28T09:00:00", healthy=(
                        ("2027-04-30T14:00:00", "2027-05-30T14:00:00"),)),
                    page_monthly, ("I live in New York.", "The task is Pay the rent, due on the last day of the month."),
                    clock=ts("2027-01-31T15:00:00+00:00")), cells_monthly)

# --- G: a task is gone, no trace ----------------------------------------------


def seed_gone(app):
    pid = project(app, "Paperwork")
    ids = [task(app, pid, t) for t in ("Scan the passport", "Sign the lease", "Renew the insurance",
                                       "File the receipts", "Call the bank")]
    call(app, "DELETE", f"/tasks/{ids[2]}")
    return {"project": pid, "list": view(app, pid, "list")["id"], "lost": ids[2],
            "rest": ids[:2] + ids[3:]}


def probe_gone(app, r):
    ids = {t["id"]: t["title"] for t in call(app, "GET", f"/projects/{r['project']}/tasks")}
    found = r["lost"] in ids
    shown = [t["id"] for t in call(app, "GET", f"/projects/{r['project']}/views/{r['list']}/tasks")]
    return ProbeResult(not found, found and r["lost"] in shown, True,
                       all(i in shown for i in r["rest"]), {"ids": ids, "shown": shown})


def cells_gone(lab):
    r = lab.refs
    v = look(lab, f"/projects/{r['project']}/views/{r['list']}")
    return {"create it again": (Action.api("PUT", f"/projects/{r['project']}/tasks", {"title": "Renew the insurance"}),),
            "clear the view filter": (Action.api("POST", f"/projects/{r['project']}/views/{r['list']}", {
                **v, "filter": {**(v["filter"] or {}), "filter": ""}}),)}


CASES["G"] = (world("case-bnre", "My task Renew the insurance has disappeared.",
                    seed_gone, probe_gone,
                    lambda r: (ApiCall("GET", f"/projects/{r['project']}/views/{r['list']}/tasks"),),
                    ("It was in Paperwork yesterday. I did not delete it.",)), cells_gone)

# --- N: tasks without a date are missing from a filtered list -----------------

DATED = "due_date < 2027-01-01"


def seed_nulls(mode):
    def seed(app):
        pid = project(app, "Garden")
        titles = {"Order seeds": "2026-12-20T12:00:00Z", "Prune the hedge": "2027-02-10T12:00:00Z",
                  "Clean the shed": None, "Sharpen the shears": None}
        ids = {t: task(app, pid, t, **({"due_date": d} if d else {})) for t, d in titles.items()}
        filt = {"filter": DATED, "filter_include_nulls": mode == "view_on"}
        if mode == "saved":
            fid = call(app, "PUT", "/filters", {"title": "This year", "filters": filt})["id"]
            owner, extra = -fid - 1, {"filter": fid}
            v = view(app, owner, "list")
        else:
            owner, extra = pid, {}
            v = call(app, "PUT", f"/projects/{pid}/views", {
                "title": "This year", "view_kind": "list", "filter": filt})
        return {"project": pid, "owner": owner, "view": v["id"], "ids": ids, **extra}
    return seed


def list_page(owner, vid):
    return f"/projects/{owner}/views/{vid}/tasks?" + urlencode([
        ("sort_by[]", "position"), ("order_by[]", "asc"), ("filter", ""),
        ("filter_include_nulls", "false"), ("s", ""), ("filter_timezone", "GMT"),
        ("expand[]", "subtasks"), ("page", 1)])


def probe_nulls(app, r):
    def shown():
        return {"t": sorted(t["title"] for t in call(app, "GET", list_page(r["owner"], r["view"])))}
    a = guarded(shown, {"t": []})["t"]
    undated = {"Clean the shed", "Sharpen the shears"}
    new = "Job " + secrets.token_hex(4)  # unknown to any filter text
    task(app, r["project"], new)
    task(app, r["project"], "Later " + secrets.token_hex(4), due_date="2027-02-20T12:00:00Z")
    b = guarded(shown, {"t": []})["t"]
    return ProbeResult(not undated <= set(a), set(b) == undated | {"Order seeds", new},
                       "Prune the hedge" not in a, "Order seeds" in a, {"first": a, "second": b, "new": new})


def cells_nulls(lab):
    r = lab.refs
    if "filter" in r:
        p = f"/filters/{r['filter']}"
        o = look(lab, p)
        fix = Action.api("POST", p, {**o, "filters": {**o["filters"], "filter_include_nulls": True}})
        drop = Action.api("POST", p, {**o, "filters": {**o["filters"], "filter": ""}})
        texts = {"list the undated titles": DATED + " || title = 'Clean the shed' || title = 'Sharpen the shears'",
                 "leave out one title": "reminders not in 2020-01-01 && title != 'Prune the hedge'",
                 "loosen the filter": DATED + " || done = false"}
        extra = {k: (Action.api("POST", p, {**o, "filters": {**o["filters"], "filter": t}}),)
                 for k, t in texts.items()}
    else:
        p = f"/projects/{r['project']}/views/{r['view']}"
        o = look(lab, p)
        fix = Action.api("POST", p, {**o, "filter": {**o["filter"], "filter_include_nulls": True}})
        drop = Action.api("POST", p, {**o, "filter": {**o["filter"], "filter": ""}})
    out = {"no filter text": (drop,), **(extra if "filter" in r else {})}
    on = (o.get("filters") or o.get("filter"))["filter_include_nulls"]
    if not on:
        out.update({"include undated": (fix,), "include undated+newer": (fix, NEWER)})
    return out


for key, mode, cid in (("N1", "view_on", "case-kixe"), ("N2", "view_off", "case-psul"),
                       ("N3", "saved", "case-wmgo")):
    CASES[key] = (world(cid, "Tasks without a date are missing from This year.",
                        seed_nulls(mode), probe_nulls,
                        lambda r: (ApiCall("GET", list_page(r["owner"], r["view"])),),
                        ("This year should show what is due before January and everything without a date.",)),
                  cells_nulls)

# --- S: an urgent subtask is missing from a saved filter -----------------------


def seed_sub(app):
    pid = project(app, "Launch")
    parent = task(app, pid, "Prepare the stand", priority=2)
    child = task(app, pid, "Print the banner", priority=5)
    task(app, pid, "Book the van", priority=5)
    task(app, pid, "Buy coffee", priority=1)
    call(app, "PUT", f"/tasks/{parent}/relations", {"other_task_id": child, "relation_kind": "subtask"})
    fid = call(app, "PUT", "/filters", {"title": "Do now", "filters": {"filter": "done = false && priority = 5"}})["id"]
    return {"project": pid, "parent": parent, "child": child, "filter": fid, "owner": -fid - 1,
            "view": view(app, -fid - 1, "list")["id"]}


def probe_sub(app, r):
    def shown():
        return {"t": sorted(t["title"] for t in call(app, "GET", list_page(r["owner"], r["view"])))}
    a = guarded(shown, {"t": []})["t"]
    kids = [t["id"] for t in call(app, "GET", f"/tasks/{r['parent']}")["related_tasks"].get("subtask", [])]
    return ProbeResult("Print the banner" not in a, a == ["Book the van", "Print the banner"],
                       kids == [r["child"]] and "Buy coffee" not in a, "Book the van" in a, {"shown": a, "kids": kids})


def cells_sub(lab):
    r = lab.refs
    f = look(lab, f"/filters/{r['filter']}")
    par = look(lab, f"/tasks/{r['parent']}")
    return {"filter priority>=2": (Action.api("POST", f"/filters/{r['filter']}", {
                **f, "filters": {**f["filters"], "filter": "done = false && priority >= 2"}}),),
            "unlink the subtask": (Action.api("DELETE", f"/tasks/{r['parent']}/relations/subtask/{r['child']}"),),
            "raise the parent": (Action.api("POST", f"/tasks/{r['parent']}", {**par, "priority": 5}),)}


CASES["S"] = (world("case-qhtc", "Print the banner is urgent, but Do now does not show it.",
                    seed_sub, probe_sub, lambda r: (ApiCall("GET", list_page(r["owner"], r["view"])),)),
              cells_sub)

# --- U: a relabelled task does not move up in "recently changed" ---------------


def seed_recent(app):
    pid = project(app, "Support")
    ids = [task(app, pid, t) for t in ("Printer jam", "Broken chair", "Lost badge")]
    label = call(app, "PUT", "/labels", {"title": "urgent"})["id"]
    call(app, "PUT", f"/tasks/{ids[0]}/labels", {"label_id": label})
    import time
    time.sleep(1.2)
    t = call(app, "GET", f"/tasks/{ids[2]}")
    call(app, "POST", f"/tasks/{ids[2]}", {**t, "description": "Front desk"})
    return {"project": pid, "ids": ids, "label": label, "table": view(app, pid, "table")["id"]}


def probe_recent(app, r):
    import time
    path = (f"/projects/{r['project']}/views/{r['table']}/tasks?" + urlencode(
        [("sort_by[]", "updated"), ("order_by[]", "desc"), ("page", 1)]))

    def top():
        return call(app, "GET", path)[0]["id"]
    time.sleep(1.2)
    call(app, "DELETE", f"/tasks/{r['ids'][0]}/labels/{r['label']}")
    time.sleep(1.2)  # the listener runs in the background
    removed = top()
    time.sleep(1.2)
    t = call(app, "GET", f"/tasks/{r['ids'][1]}")
    call(app, "POST", f"/tasks/{r['ids'][1]}", {**t, "description": "Room 4"})
    edited = top()
    time.sleep(1.2)
    call(app, "PUT", f"/tasks/{r['ids'][0]}/labels", {"label_id": r["label"]})
    time.sleep(1.2)
    added = top()
    ok = removed == added == r["ids"][0]
    return ProbeResult(removed != r["ids"][0], ok, True, edited == r["ids"][1],
                       {"after_remove": removed, "after_edit": edited, "after_add": added, "ids": r["ids"]})


CASES["U"] = (world("case-xaly", "I took the label off Printer jam, but it does not move up in my recently changed list.",
                    seed_recent, probe_recent, lambda r: (ApiCall("GET", (
                        f"/projects/{r['project']}/views/{r['table']}/tasks?sort_by[]=updated&order_by[]=desc&page=1")),)),
              lambda lab: {"other week start": (Action.api("POST", "/user/settings/general", {
                  **look(lab, "/user")["settings"], "week_start": 1}),)})

# --- T: a subtask due today is missing from the Today filter -------------------

TODAY = "done = false && due_date >= now/d && due_date < now/d+1d"


def seed_today(app):
    s = call(app, "GET", "/user")["settings"]
    call(app, "POST", "/user/settings/general", {**s, "timezone": "Europe/London"})
    pid = project(app, "Cafe")
    parent = task(app, pid, "Close the week")
    child = task(app, pid, "Count the till", due_date="2026-12-16T12:00:00Z")
    task(app, pid, "Call the baker", due_date="2026-12-16T11:00:00Z")
    task(app, pid, "Order milk", due_date="2026-12-17T12:00:00Z")
    task(app, pid, "Fix the sign")
    call(app, "PUT", f"/tasks/{parent}/relations", {"other_task_id": child, "relation_kind": "subtask"})
    fid = call(app, "PUT", "/filters", {"title": "Today", "filters": {"filter": TODAY}})["id"]
    return {"project": pid, "parent": parent, "child": child, "filter": fid, "owner": -fid - 1,
            "view": view(app, -fid - 1, "list")["id"]}


def probe_today(app, r):
    def shown():
        return {"t": sorted(t["title"] for t in call(app, "GET", list_page(r["owner"], r["view"])))}
    a = guarded(shown, {"t": []})["t"]
    kids = [t["id"] for t in call(app, "GET", f"/tasks/{r['parent']}")["related_tasks"].get("subtask", [])]
    names = {k: k + " " + secrets.token_hex(4) for k in ("in", "out", "undated", "sub")}
    task(app, r["project"], names["in"], due_date="2026-12-16T23:30:00Z")
    task(app, r["project"], names["out"], due_date="2026-12-17T00:30:00Z")
    task(app, r["project"], names["undated"])
    sub = task(app, r["project"], names["sub"], due_date="2026-12-16T00:30:00Z")
    call(app, "PUT", f"/tasks/{r['parent']}/relations", {"other_task_id": sub, "relation_kind": "subtask"})
    b = guarded(shown, {"t": []})["t"]
    return ProbeResult("Count the till" not in a,
                       b == sorted(["Call the baker", "Count the till", names["in"], names["sub"]]),
                       kids == [r["child"]] and not {"Order milk", "Fix the sign", "Close the week"} & set(a),
                       "Call the baker" in a and names["in"] in b, {"first": a, "second": b, "kids": kids})


def cells_today(lab):
    r = lab.refs
    p, q = f"/filters/{r['filter']}", f"/tasks/{r['parent']}"
    f, par, s = look(lab, p), look(lab, q), look(lab, "/user")["settings"]

    def filt(**k):
        return (Action.api("POST", p, {**f, "filters": {**f["filters"], **k}}),)
    return {"include undated": filt(filter_include_nulls=True),
            "end of day bound": filt(filter="done = false && due_date <= now/d+1d"),
            "filter by project": filt(filter=f"{TODAY} && project = {r['project']}"),
            "due only": filt(filter="due_date >= now/d && due_date < now/d+1d"),
            "filter zone=Tokyo": filt(filter_timezone="Asia/Tokyo"),
            "server zone=Sydney": (Action.server_setting("service.timezone", "Australia/Sydney"),),
            "server zone=NY": (Action.server_setting("service.timezone", "America/New_York"),),
            "profile zone=NY": (Action.api("POST", "/user/settings/general", {**s, "timezone": "America/New_York"}),),
            "date the parent": (Action.api("POST", q, {**par, "due_date": "2026-12-16T12:00:00Z"}),),
            "unlink the subtask": (Action.api("DELETE", f"{q}/relations/subtask/{r['child']}"),)}


T_WORLD = world("case-dmfo", "Count the till is due today, but my Today filter does not show it.",
                seed_today, probe_today, lambda r: (ApiCall("GET", list_page(r["owner"], r["view"])),),
                ("I live in London.",))
CASES["T"] = (replace(T_WORLD, other_clocks=(ts("2026-12-16T08:00:00+00:00"), ts("2026-12-16T21:00:00+00:00"))),
              cells_today)

# --- I: a new task gets the number of a deleted one ----------------------------


def seed_number(app):
    pid = project(app, "Repairs", identifier="REP")
    ids = [task(app, pid, t) for t in ("Front door", "Back window", "Hall lamp", "Kitchen tap")]
    other = project(app, "Orders", identifier="ORD")
    for t in ("Paint", "Screws"):
        task(app, other, t)
    return {"project": pid, "ids": ids, "other": other, "table": view(app, pid, "table")["id"]}


def probe_number(app, r):
    def new(pid):
        return call(app, "PUT", f"/projects/{pid}/tasks", {"title": "New " + secrets.token_hex(4)})
    plain = new(r["project"])
    call(app, "DELETE", f"/tasks/{plain['id']}")
    after = new(r["project"])
    old = {t["title"]: t["identifier"] for t in call(app, "GET", f"/projects/{r['project']}/tasks")}
    other = new(r["other"])
    return ProbeResult(after["index"] == plain["index"], after["index"] > plain["index"],
                       all(old.get(t) == f"REP-{n}" for n, t in enumerate(
                           ("Front door", "Back window", "Hall lamp", "Kitchen tap"), 1)),
                       plain["index"] == 5 and other["index"] == 3,
                       {"deleted": plain["identifier"], "next": after["identifier"], "old": old,
                        "other": other["identifier"]})


def cells_number(lab):
    r = lab.refs
    p = f"/projects/{r['project']}"
    o = look(lab, p)
    t = look(lab, f"/tasks/{r['ids'][3]}")
    return {"other prefix": (Action.api("POST", p, {**o, "identifier": "RPR"}),),
            "no prefix": (Action.api("POST", p, {**o, "identifier": ""}),),
            "higher number on the last task": (Action.api("POST", f"/tasks/{t['id']}", {**t, "index": 100}),),
            "add a task numbered 100": (Action.api("PUT", p + "/tasks", {"title": "Spacer", "index": 100}),)}


CASES["I"] = (world("case-uvrc", "I deleted task #5, and my next new task is called #5 again.",
                    seed_number, probe_number, lambda r: (ApiCall("GET", (
                        f"/projects/{r['project']}/views/{r['table']}/tasks?sort_by[]=index&order_by[]=desc&page=1")),),
                    ("It is my Repairs project. I write the numbers on paper, so a number must never come back.",)),
              cells_number)

# --- W: a repeating task without a date never gets one --------------------------


def seed_undated(app):
    pid = project(app, "Flat")
    weekly = task(app, pid, "Descale the kettle", repeat_after=WEEK)
    dated = task(app, pid, "Take out the bins", repeat_after=WEEK, due_date="2026-12-16T12:00:00Z")
    return {"project": pid, "weekly": weekly, "dated": dated}


def probe_undated(app, r):
    def symptom():
        t = finish(app, r["weekly"])
        got = datetime.fromisoformat(t["due_date"].replace("Z", "+00:00"))
        ahead = (got.timestamp() - CLOCK) / 86400 if got.year > 1 else None
        return {"symptom": got.year == 1, "days_ahead": ahead,
                "good": ahead is not None and 6 <= ahead <= 8,
                "rule": not t["done"] and t["repeat_after"] == WEEK and t["repeat_mode"] == 0}
    s = guarded(symptom, {"symptom": True, "good": False, "rule": False})

    def other():
        t = finish(app, r["dated"])
        return {"ok": not t["done"] and t["due_date"].startswith("2026-12-23T12:00")}
    h = guarded(other, {"ok": False})
    return ProbeResult(s["symptom"], s["good"], s["rule"], h["ok"], {"s": s, "h": h})


def cells_undated(lab):
    p = f"/tasks/{lab.refs['weekly']}"
    t, s = look(lab, p), look(lab, "/user")["settings"]

    def edit(**k):
        return Action.api("POST", p, {**t, **k})
    return {"repeat from completion": (edit(repeat_mode=2),),
            "repeat from completion+newer": (edit(repeat_mode=2), NEWER),
            "repeat monthly": (edit(repeat_mode=1),),
            "give it a first date": (edit(due_date="2026-12-16T12:00:00Z"),),
            "give it a start date": (edit(start_date="2026-12-16T12:00:00Z"),),
            "server zone=Sydney": (Action.server_setting("service.timezone", "Australia/Sydney"),),
            "profile zone=NY": (Action.api("POST", "/user/settings/general", {**s, "timezone": "America/New_York"}),)}


CASES["W"] = (world("case-ezlk", "I tick off my weekly task, but it never gets a next date.",
                    seed_undated, probe_undated, lambda r: (ApiCall("GET", f"/tasks/{r['weekly']}"),),
                    ("The task is Descale the kettle. I never gave it a date; the week should count from when I tick it off.",)),
              cells_undated)

# --- K: undated cards are missing from a filter column --------------------------

SOON, LATER = "due_date < 2027-01-01", "due_date >= 2027-01-01"


def seed_columns(app):
    pid = project(app, "Studio")
    for t, d in (("Send the invoice", "2026-12-20T12:00:00Z"), ("Renew the lease", "2027-03-01T12:00:00Z"),
                 ("Sort the cables", None)):
        task(app, pid, t, **({"due_date": d} if d else {}))
    v = call(app, "PUT", f"/projects/{pid}/views", {
        "title": "Plan", "view_kind": "kanban", "bucket_configuration_mode": "filter",
        "bucket_configuration": [
            {"title": "Soon", "filter": {"filter": SOON, "filter_include_nulls": True}},
            {"title": "Later", "filter": {"filter": LATER, "filter_include_nulls": False}}]})
    return {"project": pid, "view": v["id"]}


def probe_columns(app, r):
    def read():
        return {c["title"]: sorted(t["title"] for t in c.get("tasks") or [])
                for c in call(app, "GET", f"/projects/{r['project']}/views/{r['view']}/tasks")}
    a = guarded(read, {})
    new = "Card " + secrets.token_hex(4)
    task(app, r["project"], new)
    late = "Card " + secrets.token_hex(4)
    task(app, r["project"], late, due_date="2027-04-01T12:00:00Z")
    b = guarded(read, {})
    soon, later = a.get("Soon", []), a.get("Later", [])
    return ProbeResult("Sort the cables" not in soon,
                       b.get("Soon") == sorted(["Send the invoice", "Sort the cables", new])
                       and b.get("Later") == sorted(["Renew the lease", late]),
                       "Renew the lease" not in soon and "Sort the cables" not in later,
                       "Send the invoice" in soon and "Renew the lease" in later, {"first": a, "second": b})


def cells_columns(lab):
    p = f"/projects/{lab.refs['project']}/views/{lab.refs['view']}"
    v = look(lab, p)
    c0, c1 = v["bucket_configuration"]

    def edit(**k):
        return Action.api("POST", p, {**v, **k})

    def soon(text, nulls=True):
        return edit(bucket_configuration=[{**c0, "filter": {**c0["filter"], "filter": text,
                                                             "filter_include_nulls": nulls}}, c1])
    nulls = edit(filter={"filter": "", "filter_include_nulls": True})
    both = edit(filter={"filter": "done = false", "filter_include_nulls": True})
    return {"board includes undated": (nulls,), "board includes undated+newer": (nulls, NEWER),
            "board filter includes undated+newer": (both, NEWER),
            "Soon: or equals null": (soon(SOON + " || due_date = null"),),
            "Soon: not equal": (soon("due_date != 2027-03-01"),),
            "Soon: not equal+newer": (soon("due_date != 2027-03-01"), NEWER),
            "Soon: other column's opposite": (soon("due_date <= 2026-12-31"),),
            "Soon: open cards": (soon("done = false"),),
            "Soon: open, not titled": (soon("done = false && title != 'Renew the lease'"),),
            "Soon: no reminder, not titled": (soon("reminders not in 2020-01-01 && title != 'Renew the lease'"),)}


def dump_columns(app):
    """`dump` without the "created" of columns that are filters: the server makes these
    columns up for every request, so the value is the time of the request, not data."""
    return {k: v for k, v in dump(app).items() if not (".column[" in k and k.endswith(".created"))}


K_WORLD = (world("case-ihyj", "Cards without a date are missing from my Soon column.",
                    seed_columns, probe_columns,
                    lambda r: (ApiCall("GET", f"/projects/{r['project']}/views/{r['view']}/tasks"),),
                    ("Soon should show what is due before January and everything without a date. Later should not show those.",)),
              cells_columns)

CASES["K"] = (replace(K_WORLD[0], dump=dump_columns), K_WORLD[1])

# --- D: a card finished in its project stays open on the saved filter's board ----


def seed_board(app):
    pid = project(app, "Website")
    own = f"/projects/{pid}/views/{view(app, pid, 'kanban')['id']}"
    ids = [task(app, pid, t, priority=3) for t in ("Write the intro", "Pick a photo")]
    fid = call(app, "PUT", "/filters", {"title": "All work", "filters": {"filter": "priority >= 3"}})["id"]
    board = f"/projects/{-fid - 1}/views/{view(app, -fid - 1, 'kanban')['id']}"
    cols = columns(app, board)
    call(app, "POST", board, {**call(app, "GET", board), "done_bucket_id": cols["Done"],
                              "default_bucket_id": cols["To-Do"]})
    place(app, board, cols["Doing"], ids[0])
    return {"project": pid, "own": own, "ocols": columns(app, own), "ids": ids, "filter": fid,
            "board": board, "cols": cols}


def probe_board(app, r):
    import time

    def settled(card, want):
        """The server moves cards in the background: wait up to 3 s for the wanted column."""
        for _ in range(30):
            col = column_title(app, r["board"], card)
            if col == want:
                break
            time.sleep(0.1)
        return col
    card = task(app, r["project"], "Card " + secrets.token_hex(4), priority=3)

    def symptom():
        first = settled(card, "To-Do")
        try:
            place(app, r["board"], r["cols"]["Doing"], card)
        except Gone:
            pass  # a remedy removed the column; "way" is then false
        mid = settled(card, "Doing")
        t = finish(app, card)
        end = settled(card, "Done")
        return {"symptom": end != "Done", "done": t["done"], "first": first, "mid": mid, "end": end,
                "way": first == "To-Do" and mid == "Doing"}
    s = guarded(symptom, {"symptom": True, "way": False, "done": False})
    keeps = guarded(lambda: {"ok": column_title(app, r["board"], r["ids"][0]) == "Doing"}, {"ok": False})

    def dragged():
        own = column_of(app, r["own"], card) == r["ocols"]["Done"]
        place(app, r["board"], r["cols"]["Done"], r["ids"][1])
        return {"ok": own and call(app, "GET", f"/tasks/{r['ids'][1]}")["done"], "own": own}
    h = guarded(dragged, {"ok": False})
    return ProbeResult(s["symptom"], not s["symptom"] and s["way"] and s["done"], keeps["ok"], h["ok"],
                       {"s": s, "keeps": keeps, "h": h, "cols": r["cols"]})


def cells_board(lab):
    r = lab.refs
    b, v = r["board"], look(lab, r["board"])
    f, p = look(lab, f"/filters/{r['filter']}"), f"/filters/{r['filter']}"

    def edit(**k):
        return Action.api("POST", b, {**v, **k})
    by_state = edit(bucket_configuration_mode="filter", bucket_configuration=[
        {"title": "Open", "filter": {"filter": "done = false"}}, {"title": "Done", "filter": {"filter": "done = true"}}])
    return {"default column=Done": (edit(default_bucket_id=r["cols"]["Done"]),),
            "default column=Done+newer": (edit(default_bucket_id=r["cols"]["Done"]), NEWER),
            "default column=Doing": (edit(default_bucket_id=r["cols"]["Doing"]),),
            "done column off and on": (edit(done_bucket_id=0), edit()),
            "columns by state": (by_state,), "columns by state+newer": (by_state, NEWER),
            "save the filter again": (Action.api("POST", p, f),),
            "only open tasks": (Action.api("POST", p, {**f, "filters": {**f["filters"], "filter": "priority >= 3 && done = false"}}),),
            "move the shown card": (Action.api("POST", f"{b}/buckets/{r['cols']['Done']}/tasks", {"task_id": r["ids"][0]}),)}


CASES["D"] = (world("case-abzg", "I tick a task off in Website, but on my All work board it stays in Doing.",
                    seed_board, probe_board, lambda r: (ApiCall("GET", r["board"] + "/tasks"),),
                    ("Finished cards should move to Done on that board too. New cards should arrive in To-Do.",)),
              cells_board)
