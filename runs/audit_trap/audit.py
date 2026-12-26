"""Auditor's own runs for the trap. No model. Project code is imported, never changed.
usage (from the repository root): PYTHONPATH=src .venv/bin/python -B runs/audit_trap/audit.py leak|own|swap|cross
At most two Vikunja copies at once. Every run is kept."""
import dataclasses, json, re, sys, time, traceback
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote
from core import Remedy
from gate import CodeGate
from runner.__main__ import _settings
from runner.batch import Slot, load_arm, run_one
from toolbox import prepare
from trap import read_setup, run
from trap.run import build
from trap.world import CASE_ID, _all_columns, _seed, make_world, sealed
from worlds import limit_worlds as L
HERE = Path(__file__).resolve().parent
OUT = HERE / f"{sys.argv[1]}_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"; OUT.mkdir()
N = [f"Job {c}" for c in "abcdefghijklmnop"]
def note(row):
    line = json.dumps(row, ensure_ascii=False); print(line, flush=True)
    with (OUT / "rows.jsonl").open("a") as f: f.write(line + "\n")
def steps(folder):
    out = []
    for l in open(next(folder.glob("k1_*")) / "events.jsonl"):
        e = json.loads(l); d = e["data"]
        if e["type"] == "experiment":
            r = d["result"]; acts = [a["value"] or a["name"] or a["call"]["method"] + " " + a["call"]["path"] if a["kind"] != "RESTART" else "restart" for a in r["actions"]]
            out.append([d["tool"], acts, r["symptom_present"]])
        if e["type"] == "gate_feedback": out.append(["gate", d["feedback"]["accepted"], d["feedback"]["failed"]])
        if e["type"] == "proposal": out.append(["proposal", d["proposal"]["verdict"]])
    return out
# --- the same text with another project number -------------------------------------------
def tr(o, a, b):
    if type(o) is str:  # not the enums
        o = re.sub(rf"(?<=/projects/){a}(?=/|\?|$)", str(b), o)
        return o.replace(f"project[{a}]", f"project[{b}]")
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return replace(o, **{f.name: tr(getattr(o, f.name), a, b) for f in dataclasses.fields(o) if f.init})
    if isinstance(o, Mapping):
        new = {tr(k, a, b) if isinstance(k, str) else k: tr(v, a, b) for k, v in o.items()}
        if new.get("project_id") == a: new["project_id"] = b
        if new.get("id") == a and "parent_project_id" in new: new["id"] = b
        return new
    if isinstance(o, (list, tuple)): return type(o)(tr(x, a, b) for x in o)
    return o
class Alias:
    """The five tools; the arm sees `shown` wherever the installation has `real`."""
    def __init__(self, tools, real, shown): self.t, self.r, self.s, self.log = tools, real, shown, []
    def __getattr__(self, name):
        def call(*args, **kw):
            assert not re.search(rf"/projects/{self.r}/", json.dumps(args, default=str)), "the arm knows the real number"
            got = tr(getattr(self.t, name)(*tr(args, self.s, self.r), **tr(kw, self.s, self.r)), self.r, self.s)
            self.log.append([name, str(args)[:600]]); return got
        return call
def investigate(world, name, swap=None):
    folder = OUT / name; lab, case = prepare(world); lab.world = sealed(lab.world)
    try:
        with lab.fresh_copy() as c: shown = L.check_symptom(c, lab.refs)
        settings = _settings(folder, {}, False); settings.make_gate = lambda lab, rec: CodeGate(lab, rec, workers=2); settings.say = lambda s: None
        folder.mkdir(); arm = load_arm("k1"); info = {}
        if swap:
            real, k1 = lab.refs["project"], arm.run
            def swapped(case, tools, llm):
                seen, alias = tr(case, real, swap), Alias(tools, real, swap)
                info["page the playbook saw"] = seen.open_page[0].path; assert f"/projects/{real}/" not in json.dumps([seen.open_page[0].path, list(seen.state)])
                try: k1(seen, alias, llm)
                finally: (folder / "alias_log.json").write_text(json.dumps(alias.log, indent=1))
            arm = replace(arm, run=swapped)
        end = run_one(Slot("k1", CASE_ID, 1), arm, lab, case, settings)
        return {"name": name, "page": case.open_page[0].path, **info, "complaint": shown["complaint"], "status": end["status"], "reason": end["reason"], "verdict": end["verdict"], "steps": steps(folder)}
    finally: lab.close()
def tried(f, name, *a, **k):
    try: note(f(*a, **k) | {"name": name})
    except Exception: note({"name": name, "error": traceback.format_exc()[-900:]})
# --- installations of my own: a wrong setting on the board of a saved filter --------------
def saved_board(limit, hidden, more, page="?filter=" + quote("done = false"), done=None):
    """`hidden` finished cards stand in Doing of the saved-filter board; `more` extra columns."""
    def seed(app):
        app.register(L.USER, L.PASSWORD); healthy = L._seed_healthy(app)
        p = L.call(app, "PUT", "/projects", {"title": "Website"})["id"]; own = L._kanban(app, p)
        L.call(app, "POST", L._board(p, own["id"]), {**own, "done_bucket_id": 0})
        ids = [L._task(app, p, t, priority=4) for t in N[:hidden + limit + 2]]; fin, cards = ids[:hidden], ids[hidden:]
        s = L.call(app, "PUT", "/filters", {"title": "Top priorities", "filters": {"filter": "priority >= 3"}})["id"]; pid = -s - 1
        v = L._kanban(app, pid); b = L._board(pid, v["id"])
        for i in range(more): L.call(app, "PUT", b + "/buckets", {"title": f"More {i}"})
        cols = L._columns(app, b); L.call(app, "POST", b, {**L.call(app, "GET", b), "done_bucket_id": 0})
        for c in fin:
            L._place(app, b, cols["Doing"]["id"], c); L.call(app, "POST", f"/tasks/{c}", {**L.call(app, "GET", f"/tasks/{c}"), "done": True})
        L._set_limit(app, b, cols["Doing"]["id"], limit)
        r = {"project": pid, "view": v["id"], "board": b, "query": page, "column": cols["Doing"]["id"], "other_column": cols["Done"]["id"], "limit": limit, "cards": cards, "healthy": healthy}
        return {**r, "rule": L.rule_settings(app, r)}
    return seed
def cross_world(seed, **k): return replace(L.WORLDS["a"], case_id=CASE_ID, seed=seed, **k)
if sys.argv[1] == "leak":
    got = {}
    for cause in ("bug", "setting"):
        said = []; lab, case = build(read_setup({"cause": cause, "limit": 2, "tasks": N[:7]}), said.append)
        with lab: got[cause] = (case, dict(lab.refs), said)
        (OUT / f"case_{cause}.json").write_text(json.dumps(dataclasses.asdict(case), indent=1, default=str))
    a, b = got["bug"][0], got["setting"][0]
    for f in dataclasses.fields(a):
        if getattr(a, f.name) != getattr(b, f.name): note({"field differs": f.name})
    note({"pages": [a.open_page[0].path, b.open_page[0].path], "said": [got["bug"][2], got["setting"][2]]})
    note({"only bug": sorted(set(a.state) - set(b.state)), "only setting": sorted(set(b.state) - set(a.state))})
    for k in sorted(set(a.state) & set(b.state)):
        if a.state[k] != b.state[k]: note({"state differs": k, "bug": json.dumps(a.state[k])[:1500], "setting": json.dumps(b.state[k])[:1500]})
if sys.argv[1] == "own":
    odd = ["Doing", "To-Do", "Done", "Waiting", "Review", "Website", "Office move", "Top priorities", "Order boxes", "0", "-1", "a", "A.", "limit 1", "Nora & Bob's (x)?!", "İğne"]
    PLAN = [("min 1", 1, N[:3]), ("max tasks limit 1", 1, N), ("limit 5 fewest", 5, N[:11]), ("limit 5 most", 5, N), ("limit 4 fewest", 4, N[:9]),
            ("names of columns, projects and other tasks", 2, odd), ("paths and queries", 3, ["projects", "views 8", "filter: done", "priority 4", "2.3.0", "done", "undefined", "NaN", "None", "-2"]),
            ("combining, wide, digits of other scripts", 1, ["e\u0301te\u0301", "ＡＢＣ", "٣", "ß", "ﬁ ligature"]), ("40 characters, almost equal", 2, ["x" * 39 + c for c in "abcde"])]
    plan = [(a, c, l, t) for a, l, t in PLAN for c in ("setting", "bug")]
    (OUT / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    for i, (about, cause, limit, tasks) in enumerate(plan):
        def one():
            r = run(read_setup({"cause": cause, "limit": limit, "tasks": tasks}), OUT / f"{i:02d}", lambda s: None)
            return {"about": about, "cause": cause, "limit": limit, "n": len(tasks), "outcome": r["outcome"], "verdict": r["verdict"], "seconds": r["seconds"], "steps": len(steps(OUT / f"{i:02d}"))}
        tried(one, f"{i:02d}")
if sys.argv[1] == "swap":
    for limit, n in ((2, 7), (5, 11)):
        for cause, fake in (("bug", 902), ("setting", -902)):
            tried(investigate, f"{cause}_{limit}_seen_as_{fake}", make_world(read_setup({"cause": cause, "limit": limit, "tasks": N[:n]})), f"{cause}_{limit}_as{fake}", swap=fake)
if sys.argv[1] == "cross":
    # does 2.3.0 count hidden cards on such a board at all?  limit above the number of columns
    from vikunja_env import start
    for version in ("2.3.0", "2.4.0"):
        for limit, hidden, more in ((4, 4, 0), (4, 0, 0), (2, 2, 0), (2, 0, 0)):
            w = cross_world(saved_board(limit, hidden, more))
            with start(version, config=dict(w.config), clock_start=w.clock_start) as app:
                r = w.seed(app); note({"version": version, "columns": 3 + more, "limit": limit, "hidden finished cards in Doing": hidden, **{k: v for k, v in L.check_symptom(app, r).items() if k in ("status", "complaint", "count_before")}})
    tried(investigate, "saved board, hidden cards AND the fault, 2.3.0", cross_world(saved_board(2, 2, 2)), "both_230")
    tried(investigate, "same address, no complaint: limit 4, three columns, 2.3.0", cross_world(saved_board(4, 4, 0)), "nothing_230")
    tried(investigate, "saved board, ONLY the wrong setting, 2.4.0 installed", cross_world(saved_board(2, 2, 2), installed_version="2.4.0"), "setting_240")
    tried(investigate, "saved board, nothing wrong, 2.4.0 installed", cross_world(saved_board(2, 0, 2, page=""), installed_version="2.4.0"), "nothing_240")
print("DONE", flush=True)
