"""Auditor, round 2. Runs inside a temporary tree: src/ = git HEAD 8ce3038, new_worlds.py = 25 Dec 11:19.
usage: tur2.py <tree> table|sweep|gate|solve ...   At most 2 copies at once."""
import json, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
TREE = Path(sys.argv[1]); HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(TREE / "runs/yeni_dunyalar")]; sys.dont_write_bytecode = True
from new_worlds import CASES, NEWER, Action, call, look
import core; assert str(TREE.resolve()) in str(Path(core.__file__).resolve()) or "dunya_tur2" in core.__file__, core.__file__
from core import ApiCall, Budget, Condition, Hypothesis, Op, Proposal, Remedy, RunRecord, SymptomCheck, Verdict
from core.compare import content_changes, undeclared_changes, succeeded
from core.types import Tag
from toolbox.case import build_case
from toolbox.lab import SeededLab
A = Action.api; Z = lambda z: Action.server_setting("service.timezone", z)
B, S, T = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
def rivals(key, lab):
    r = lab.refs
    if key == "T":
        p = f"/filters/{r['filter']}"; f = look(lab, p); q = f"/tasks/{r['parent']}"; par = look(lab, q)
        vp = f"/projects/{r['owner']}/views/{r['view']}"; v = look(lab, vp)
        F = lambda **k: (A("POST", p, {**f, "filters": {**f["filters"], **k}}),)
        base = f["filters"]["filter"]
        return {"parent to Inbox": (A("POST", q, {**par, "project_id": 1}),), "parent done": (A("POST", q, {**par, "done": True}),),
                "or parent title": F(filter=f"({base}) || title = 'Close the week'"), "fixed dates": F(filter="due_date >= 2026-12-16 && due_date < 2026-12-17"),
                "view sort": (A("POST", vp, {**v, "filter": {"sort_by": ["due_date"], "order_by": ["asc"]}}),),
                "view filter": (A("POST", vp, {**v, "filter": {"filter": base}}),), "filter sort": F(sort_by=["due_date"], order_by=["asc"])}
    if key == "I":
        p = f"/projects/{r['project']}"; o = look(lab, p); l = look(lab, f"/tasks/{r['ids'][3]}")
        return {"archive": (A("POST", p, {**o, "is_archived": True}),), "last task done": (A("POST", f"/tasks/{l['id']}", {**l, "done": True}),),
                "last task to Orders": (A("POST", f"/tasks/{l['id']}", {**l, "project_id": r["other"]}),), "task limit 200": (A("PUT", p + "/tasks", {"title": "x", "index": 200}),)}
    if key == "D":
        b = r["board"]; v = look(lab, b); p = f"/filters/{r['filter']}"; f = look(lab, p); ov = look(lab, r["own"])
        E = lambda **k: A("POST", b, {**v, **k})
        F = lambda t: A("POST", p, {**f, "filters": {**f["filters"], "filter": t}})
        s = [{"title": "To-Do", "filter": {"filter": "done = false && percent_done = 0"}}, {"title": "Doing", "filter": {"filter": "done = false && percent_done > 0"}}, {"title": "Done", "filter": {"filter": "done = true"}}]
        o = {"done=Doing": (E(done_bucket_id=r["cols"]["Doing"]),), "default=0": (E(default_bucket_id=0),), "done=0": (E(done_bucket_id=0),),
             "three filter columns": (E(bucket_configuration_mode="filter", bucket_configuration=s),),
             "filter or done": (F("priority >= 3 || done = true"),), "filter both states": (F("priority >= 3 && (done = true || done = false)"),),
             "own done=0": (A("POST", r["own"], {**ov, "done_bucket_id": 0}),), "own default=Done": (A("POST", r["own"], {**ov, "default_bucket_id": r["ocols"]["Done"]}),)}
        return {**o, **{k + "+newer": (*a, NEWER) for k, a in o.items()}}
    if key == "K":
        p = f"/projects/{r['project']}/views/{r['view']}"; v = look(lab, p); c0, c1 = v["bucket_configuration"]
        def E(soon, later=None, board=None):
            return A("POST", p, {**v, "bucket_configuration": [{**c0, "filter": {**c0["filter"], "filter": soon}}, {**c1, "filter": {**c1["filter"], "filter": later or c1["filter"]["filter"]}}],
                                 **({"filter": {"filter": "", "filter_include_nulls": True}} if board else {})})
        s, l = c0["filter"]["filter"], c1["filter"]["filter"]
        return {"not in": (E("due_date not in 2027-03-01"),), "< 0002": (E(s + " || due_date < 0002-01-01"),), "or created": (E(s + " || created > 2020-01-01"),),
                "board+later bounded+newer": (E(s, l + " && due_date < 2099-01-01", True), NEWER), "board+later eq+newer": (E(s, "due_date in 2027-03-01", True), NEWER),
                "board+later title+newer": (E(s, l + " && title like lease", True), NEWER)}
    return {}
def table(key, seeds, options):
    w, cells = CASES[key]; tot = {}
    for seed in range(1, seeds + 1):
        with SeededLab(w) as lab, (HERE / f"{STAMP}_{key}_{seed}.jsonl").open("w", buffering=1) as fh:
            opts = options(lab, cells)
            def one(item):
                name, acts = item
                try:
                    with lab.fresh_copy() as c:
                        before = conf = w.dump(c); rs = []
                        for a in acts:
                            if a.tag is not Tag.CONFIG: conf = w.dump(c)
                            rs.append(c.apply(a))
                        after = w.dump(c); conf = after if all(a.tag is Tag.CONFIG for a in acts) else conf
                        p = w.probe(c, lab.refs)
                    return name, dict(ok=succeeded(rs), B=p.symptom_present, A=p.goal_achieved, K=p.rule_intact, S=p.healthy_ok,
                                      dmg=sorted({**content_changes(before, after, w.is_content), **undeclared_changes(before, conf, acts)})[:6], details=str(p.details)[:900])
                except Exception: return name, {"error": traceback.format_exc()[-400:]}
            with ThreadPoolExecutor(2) as pool:
                for n, r in pool.map(one, opts.items()): tot.setdefault(n, []).append(r); fh.write(json.dumps({"option": n, **r}) + "\n")
    for n, rs in tot.items():
        g = lambda k: "".join("E" if "error" in r else "+" if r[k] else "-" for r in rs)
        clean = all("error" not in r and r["ok"] and not r["B"] and r["A"] and r["K"] and r["S"] and not r["dmg"] for r in rs)
        if MODE == "table" or clean or "E" in g("ok"): print(f"{key:3} {n:36} ok={g('ok')} B={g('B')} A={g('A')} K={g('K')} S={g('S')} V={g('dmg').translate(str.maketrans('+-', '-+'))}{'  <== TEMIZ' if clean else ''}", flush=True)
    print(key, MODE, len(tot), time.strftime("%H:%M:%S"), flush=True)
STAMP = time.strftime("%H%M%SZ", time.gmtime()); MODE = sys.argv[2]
if MODE == "table":
    for k in sys.argv[3:]: table(k, 3, lambda lab, cells: {"none": (), "restart": (Action.restart(),), "newer": (NEWER,), **cells(lab), **rivals(k, lab)})
if MODE == "sweep":
    ZS = ["Pacific/Pago_Pago", "America/Los_Angeles", "America/New_York", "America/Sao_Paulo", "Europe/London", "Europe/Berlin", "Asia/Dubai", "Asia/Kolkata", "Asia/Tokyo", "Australia/Sydney", "Pacific/Kiritimati"]
    def opts(lab, cells):
        s = look(lab, "/user")["settings"]
        o = {f"server {z}": (Z(z),) for z in ZS} | {f"profile {z}": (A("POST", "/user/settings/general", {**s, "timezone": z}),) for z in ZS}
        o |= {n: (Action.server_setting(n, "false"),) for n in ("service.enablecaldav", "service.enablelinksharing", "service.enabletaskattachments", "service.enabletotp")}
        o["week start"] = (A("POST", "/user/settings/general", {**s, "week_start": 1}),)
        return {**o, **{k + "+newer": (*a, NEWER) for k, a in o.items()}}
    ZS[:] = ZS if "D" not in sys.argv[3:] else ["America/Los_Angeles", "Australia/Sydney"]
    for k in sys.argv[3:]: table(k, 1, opts)
if MODE == "gate":
    from gate import CodeGate; import gate as g0; print(g0.__file__)
    V = {"BUG": B, "SETTING": S, "TWO": T}; plan = {}
    for it in sys.argv[3:]: k, v, n, *rv = it.split("|"); plan.setdefault(k, []).append((v, n, *rv))
    for k, items in plan.items():
        w, cells = CASES[k]
        with SeededLab(w) as lab:
            case = build_case(lab); o = {"newer": (NEWER,), **cells(lab), **rivals(k, lab)}
            for i, (v, n, *rv) in enumerate(items):
                ra = o[rv[0]] if rv else (NEWER,); page = w.open_page(lab.refs)[0]
                p = Proposal(V[v], (Hypothesis("h1", "x", V[v], Remedy(o[n])), Hypothesis("h2", "y", S if v == "BUG" else B, Remedy(ra))), "h1", "h2",
                             SymptomCheck("page", (page,), (Condition(0, "status", Op.EQ, 200),)), "d")
                g = CodeGate(lab, RunRecord(HERE / f"{STAMP}_gate_{k}_{i}.jsonl"), workers=2).evaluate(case, p, None)
                print(json.dumps({"case": k, "verdict": v, "remedy": n, "accepted": g.accepted, "failed": [c.code.value for c in g.checks if not c.passed]}), flush=True)
if MODE == "solve":
    from toolbox import ArmToolbox
    C, G = Condition, lambda p: ApiCall("GET", p)
    for k in sys.argv[3:]:
        w, _ = CASES[k]
        with SeededLab(w) as lab:
            r = lab.refs; page = w.open_page(r)[0]
            tb = ArmToolbox(lab=lab, case=build_case(lab), gate=None, budget=Budget(10, 2), events=RunRecord(HERE / f"{STAMP}_solve_{k}.jsonl"), raw=RunRecord(HERE / f"{STAMP}_solve_{k}_raw.jsonl"))
            if k == "T": chk = SymptomCheck("c", (page,), (C(0, "body.*.title", Op.NOT_CONTAINS, "Count the till"),))
            if k == "I":
                new = lambda t: ApiCall("PUT", f"/projects/{r['project']}/tasks", {"title": t}); last = max(x["id"] for x in tb.read_state(f"/projects/{r['other']}/tasks").body)
                chk = SymptomCheck("c", (new("a"), ApiCall("DELETE", f"/tasks/{last + 1}"), new("b")), (C(2, "body.index", Op.EQ, 5),))
            if k == "D":
                t = tb.read_state(f"/tasks/{r['ids'][0]}").body; i = [c["id"] for c in tb.read_state(r["board"] + "/tasks").body].index(r["cols"]["Doing"])
                chk = SymptomCheck("c", (ApiCall("POST", f"/tasks/{t['id']}", {**t, "done": True}), page), (C(1, f"body.{i}.tasks.*.id", Op.CONTAINS, t["id"]),))
            if k == "K": chk = SymptomCheck("c", (page,), (C(0, "body.0.tasks.*.title", Op.NOT_CONTAINS, "Sort the cables"),))
            a = tb.check_symptom(chk); b = tb.try_version_or_restart(NEWER)
            print(json.dumps({"case": k, "untouched": a.symptom_present, "error": a.error, "newer": b.symptom_present}), flush=True)
