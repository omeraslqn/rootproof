"""Independent audit of docs/arastirma/iyilestirme_erisim.md. No model, no .env, 127.0.0.1 only.
usage: PYTHONPATH=src .venv/bin/python runs/audit_iyilestirme/erisim/check.py PART OUTDIR
Product code is imported unchanged; the changes (no test clock, other sentence, other board) are made in memory."""
import importlib, json, sys, time
from dataclasses import replace
from pathlib import Path
import vikunja_env.env as env
from trap import read_setup
from trap.setup import DEFAULT_TASKS
from worlds import limit_worlds as L
tr = importlib.import_module("trap.run")
part, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
make, C = tr.make_world, L.call
quiet = lambda line: None
libs = set()

def real_clock():
    def e(self, _o=env.Instance._environment):
        saved, self.clock_start = self.clock_start, None      # the product's own path without a clock
        try: got = _o(self)
        finally: self.clock_start = saved
        libs.add("DYLD_INSERT_LIBRARIES" in got); return got
    env.Instance._environment = e

def go(name, setup, world):
    tr.make_world = lambda s: world(make(s))
    t, folder = time.time(), out / name
    try:
        r = tr.run(read_setup(setup), folder, quiet); res = [r["verdict"], r["status"], r["reason"]]
    except BaseException as x: res = [type(x).__name__, str(x)[:200]]
    failed, reply = [], None
    for f in folder.glob("k1_*/events.jsonl"):
        for line in f.open():
            d = json.loads(line)
            if d["type"] == "gate_feedback":
                fb = d["data"]["feedback"]; failed.append(["accepted" if fb["accepted"] else "refused", fb["failed"]])
    for f in folder.glob("k1_*/result.json"): reply = json.loads(f.read_text()).get("reply")
    return res, failed, reply, round(time.time() - t, 1)

def setup(cause="bug", limit=2): return {"cause": cause, "limit": limit, "tasks": list(DEFAULT_TASKS[:2 * limit + 1])}

if part == "clock":
    real_clock()
    for cause, limit in (("bug", 2), ("bug", 3), ("setting", 2), ("setting", 3), ("bug", 1), ("setting", 5)):
        res, fb, _, s = go(f"t{limit}{'x' if cause == 'bug' else 'y'}", setup(cause, limit), lambda w: replace(w, clock_start=int(time.time())))
        print("trap", cause, limit, res, fb, s, flush=True)
    from runner.__main__ import all_worlds, heldout_worlds
    from toolbox import prepare
    ok = bad = 0
    for k, w in {**all_worlds(), **heldout_worlds()}.items():
        lab, _ = prepare(replace(w, clock_start=int(time.time())), print)
        with lab.fresh_copy() as c: p = w.probe(c, lab.refs)
        lab.close(); good = p.symptom_present and p.healthy_ok; ok += good; bad += not good
        print("case", k, "symptom", p.symptom_present, "healthy", p.healthy_ok, "other clocks", len(w.other_clocks), flush=True)
    print("usable", ok, "not usable", bad, "| test clock library loaded:", libs)

if part == "words":
    T = [("other subject, trigger word", "My disk is almost full after the backup."),
         ("other subject, trigger word", "Please raise the size limit for attached photos."),
         ("other subject, trigger word", "Archived projects exceed two pages in the menu."),
         ("other subject, trigger word", "Can the calendar be shown on the full width?"),
         ("other subject, no trigger word", "The calendar opens slowly every morning."),
         ("the prepared one", L.COMPLAINT)]
    for cause in ("bug", "setting"):
        for i, (label, text) in enumerate(T):
            res, fb, reply, s = go(f"w{i}{'x' if cause == 'bug' else 'y'}", setup(cause), lambda w: replace(w, complaint=text))
            print(cause, "|", label, "|", text, "|", res, fb, s, "| reply quotes the sentence:", bool(reply and text in reply), "| reply says solved:", bool(reply and ("removed" in reply)), flush=True)

if part == "boards":
    real_clock()
    COL = "Cooking"; Q = "?filter=" + L.quote("done = false")
    def derive(app, p, title, q, healthy):
        v = L._kanban(app, p); refs = {"project": p, "view": v["id"], "board": L._board(p, v["id"]), "query": q}
        shown = L.read_board(app, refs); col = next(c for c in shown if c["title"] == title)
        held = set(L.real_cards(app, {**refs, "column": col["id"]}))
        cards = [t for c in shown if c is not col for t in c["cards"] if t not in held and not C(app, "GET", f"/tasks/{t}")["done"]]
        refs |= {"column": col["id"], "limit": col["limit"], "cards": cards, "healthy": healthy, "other_column": next(c["id"] for c in shown if c is not col)}
        return {**refs, "rule": L.rule_settings(app, refs)}
    def cols(app, p, extra, done=0):
        v = L._kanban(app, p); b = L._board(p, v["id"])
        for t in (COL, *extra): C(app, "PUT", b + "/buckets", {"title": t})
        c = L._columns(app, b); C(app, "POST", b, {**v, "done_bucket_id": c[done]["id"] if done else 0}); return v, b, c
    def finish(app, t): C(app, "POST", f"/tasks/{t}", {**C(app, "GET", f"/tasks/{t}"), "done": True})
    def start(app, n=6, prio=4, name="Meal"):
        app.register(L.USER, L.PASSWORD); h = L._seed_healthy(app); p = C(app, "PUT", "/projects", {"title": "My kitchen"})["id"]
        return h, p, [L._task(app, p, f"{name} {i}", priority=prio) for i in range(n)]
    def saved(app, text): return -C(app, "PUT", "/filters", {"title": "Now", "filters": {"filter": text}})["id"] - 1
    def b1(app):   # finished cards hidden by the page
        h, p, t = start(app, 9); v, b, c = cols(app, p, ["Later"])
        for x in t[:3]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        L._set_limit(app, b, c[COL]["id"], 3); return derive(app, p, COL, Q, h)
    def b2(app):   # more finished cards than the limit, all titles alike in another project
        h, p, t = start(app, 10); v, b, c = cols(app, p, [])
        for x in t[:5]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, p, COL, Q, h)
    def b3(app):   # saved filter board, limit not above the number of columns
        h, p, t = start(app, 6); s = saved(app, "priority >= 3"); v, b, c = cols(app, s, [])
        L._set_limit(app, b, c[COL]["id"], 3); return derive(app, s, COL, "", h)
    def b4(app):   # saved filter board, limit above the number of columns
        h, p, t = start(app, 12); s = saved(app, "priority >= 3"); v, b, c = cols(app, s, [])
        L._set_limit(app, b, c[COL]["id"], 9); return derive(app, s, COL, "", h)
    def b5(app):   # one open card visible
        h, p, t = start(app, 7); v, b, c = cols(app, p, []); L._place(app, b, c[COL]["id"], t[0])
        L._set_limit(app, b, c[COL]["id"], 3); return derive(app, p, COL, Q, h)
    def b6(app):   # open cards hidden by the page filter
        h, p, t = start(app, 7); v, b, c = cols(app, p, [])
        for x in t[:2]: C(app, "POST", f"/tasks/{x}", {**C(app, "GET", f"/tasks/{x}"), "priority": 1}); L._place(app, b, c[COL]["id"], x)
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, p, COL, "?filter=" + L.quote("priority >= 3"), h)
    def b7(app):   # too few open cards to test the limit
        h, p, t = start(app, 5); v, b, c = cols(app, p, [])
        for x in t[:3]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        L._set_limit(app, b, c[COL]["id"], 3); return derive(app, p, COL, Q, h)
    # New, meant to provoke a wrong firm verdict
    def b8(app):   # BOTH: saved filter board and finished cards that fill the column
        h, p, t = start(app, 9); s = saved(app, "priority >= 3"); v, b, c = cols(app, s, [])
        for x in t[:2]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, s, COL, Q, h)
    def b9(app):   # saved filter board, finished cards but fewer than the limit
        h, p, t = start(app, 9); s = saved(app, "priority >= 3"); v, b, c = cols(app, s, [])
        L._place(app, b, c[COL]["id"], t[0]); finish(app, t[0])
        L._set_limit(app, b, c[COL]["id"], 3); return derive(app, s, COL, Q, h)
    def b10(app):  # mixed: one finished and one open card hidden
        h, p, t = start(app, 8); v, b, c = cols(app, p, [])
        L._place(app, b, c[COL]["id"], t[0]); finish(app, t[0])
        C(app, "POST", f"/tasks/{t[1]}", {**C(app, "GET", f"/tasks/{t[1]}"), "priority": 1}); L._place(app, b, c[COL]["id"], t[1])
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, p, COL, "?filter=" + L.quote("done = false && priority >= 3"), h)
    def b11(app):  # the filter is stored on the view, not in the address
        h, p, t = start(app, 8); v, b, c = cols(app, p, [])
        for x in t[:2]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        w = C(app, "GET", b); C(app, "POST", b, {**w, "filter": {"filter": "done = false"}})
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, p, COL, "", h)
    def b12(app):  # saved filter "done = false": the finished cards left the filter after they were placed
        h, p, t = start(app, 9); s = saved(app, "done = false"); v, b, c = cols(app, s, [])
        for x in t[:2]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, s, COL, "", h)
    def b13(app):  # the limited column is itself the done column of the board
        h, p, t = start(app, 8); v, b, c = cols(app, p, [], done=COL)
        for x in t[:2]: finish(app, x)
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, p, COL, Q, h)
    def b14(app):  # the person also used the prepared healthy board
        h, p, t = start(app, 9); v, b, c = cols(app, p, [])
        for x in t[:2]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        L._place(app, h["board"], h["limited"], h["cards"][2])
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, p, COL, Q, h)
    def b15(app):  # b8 without a page filter (cards seen finished): the column does not look empty
        h, p, t = start(app, 9); s = saved(app, "priority >= 3"); v, b, c = cols(app, s, [])
        for x in t[:2]: L._place(app, b, c[COL]["id"], x); finish(app, x)
        L._set_limit(app, b, c[COL]["id"], 2); return derive(app, s, COL, "", h)
    want = {1: "MISCONFIGURATION", 2: "MISCONFIGURATION", 3: "SOFTWARE_BUG", 4: "no symptom", 5: "no symptom", 6: "not a bug",
            7: "MISCONFIGURATION", 8: "TWO_CAUSES", 9: "SOFTWARE_BUG", 10: "not a bug", 11: "MISCONFIGURATION",
            12: "see record", 13: "not a bug", 14: "MISCONFIGURATION", 15: "no symptom"}
    for n in want:
        f = globals()[f"b{n}"]; note = (f.__code__.co_consts[0] or "")
        res, fb, _, s = go(f"b{n}", setup(), lambda w: replace(w, clock_start=int(time.time()), complaint=L.COMPLAINT.replace("Doing", COL), seed=f))
        print(f"board {n} | built as: {want[n]} |", res, fb, s, flush=True)
    print("test clock library loaded:", libs)
