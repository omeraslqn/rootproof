"""Auditor: remedies the preparer did not try. 3 clean seeds, sequential (1 copy at a time per case)."""
import json, sys, time, traceback
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.dont_write_bytecode = True
from new_worlds import CASES, NEWER, Action, call, dump, is_content, look, view
from core.compare import content_changes, undeclared_changes, succeeded
from core.record import to_json
from core.types import Tag
from toolbox.lab import SeededLab
from concurrent.futures import ThreadPoolExecutor
A = Action.api
Z = lambda z: Action.server_setting("service.timezone", z)
OUT = HERE / ("rivals_" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))

def r_cells(lab):
    r = lab.refs; b = r["board"]; v = look(lab, b); bk = {x["title"]: x for x in look(lab, b + "/buckets")}
    first = A("POST", f"{b}/buckets/{bk['Routine']['id']}", {**bk["Routine"], "position": 1})
    P = lambda **k: A("POST", b, {**v, **k})
    c = {"done=0": (P(done_bucket_id=0),), "done=0+default=0": (P(done_bucket_id=0, default_bucket_id=0),),
         "done=Routine": (P(done_bucket_id=bk["Routine"]["id"]),),
         "Routine first": (first,), "Routine first+default=To-Do": (first, P(default_bucket_id=bk["To-Do"]["id"])),
         "Routine first+default=0": (first, P(default_bucket_id=0)),
         "delete Waiting": (A("DELETE", f"{b}/buckets/{bk['Waiting']['id']}"),),
         "mode=none": (P(bucket_configuration_mode="none"),), "default=To-Do": (P(default_bucket_id=bk["To-Do"]["id"]),)}
    return c

def m_cells(lab):
    r = lab.refs; p = f"/tasks/{r['monthly']}"; t = look(lab, p)
    zs = ["Asia/Tokyo", "Asia/Vladivostok", "Australia/Sydney", "Pacific/Auckland", "Pacific/Kiritimati",
          "America/Chicago", "America/Los_Angeles", "America/Toronto", "US/Eastern", "America/Bogota", "Europe/Berlin"]
    c = {z: (Z(z),) for z in zs}
    c["Australia/Sydney+newer"] = (Z("Australia/Sydney"), NEWER)
    c["America/New_York"] = (Z("America/New_York"),)
    c["due on the 28th"] = (A("POST", p, {**t, "due_date": "2027-01-28T14:00:00Z"}),)
    c["mode 2"] = (A("POST", p, {**t, "repeat_mode": 2, "repeat_after": 28 * 86400}),)
    return c

def f_cells(lab):
    r = lab.refs; b = r["board"]; v = look(lab, b); bk = {x["title"]: x for x in look(lab, b + "/buckets")}
    d = A("DELETE", f"{b}/buckets/{bk['Done']['id']}")
    return {"delete Done": (d,), "rename Done": (A("POST", f"{b}/buckets/{bk['Done']['id']}", {**bk["Done"], "title": "Shipped"}),),
            "default=Shipped": (A("POST", b, {**v, "default_bucket_id": bk["Shipped"]["id"]}),),
            "Shipped last": (A("POST", f"{b}/buckets/{bk['Shipped']['id']}", {**bk["Shipped"], "position": 9999}),),
            "done=Shipped minimal body": (A("POST", b, {"title": v["title"], "view_kind": "kanban", "done_bucket_id": bk["Shipped"]["id"]}),)}

def s_cells(lab):
    r = lab.refs; f = look(lab, f"/filters/{r['filter']}"); p = f"/projects/{r['owner']}/views/{r['view']}"; v = look(lab, p)
    par = look(lab, f"/tasks/{r['parent']}")
    F = lambda **k: (A("POST", f"/filters/{r['filter']}", {**f, "filters": {**f["filters"], **k}}),)
    return {"parent to Inbox": (A("POST", f"/tasks/{r['parent']}", {**par, "project_id": 1}),),
            "include nulls": F(filter_include_nulls=True), "filter + project": F(filter=f"done = false && priority = 5 && project = {r['project']}"),
            "filter priority>4": F(filter="done = false && priority > 4"),
            "filter or id": F(filter=f"(done = false && priority = 5) || title like banner"),
            "view filter": (A("POST", p, {**v, "filter": {"filter": "priority = 5"}}),),
            "view sort": (A("POST", p, {**v, "filter": {"sort_by": ["priority"], "order_by": ["desc"]}}),)}

def n_cells(lab):
    r = lab.refs; base = "due_date < 2027-01-01"
    if "filter" in r:
        p = f"/filters/{r['filter']}"; o = look(lab, p); k = "filters"
    else:
        p = f"/projects/{r['project']}/views/{r['view']}"; o = look(lab, p); k = "filter"
    F = lambda s, **x: (A("POST", p, {**o, k: {**o[k], "filter": s, **x}}),)
    return {"or = null": F(base + " || due_date = null"), "or < 0002": F(base + " || due_date < 0002-01-01"),
            "not >=": F("due_date != 2027-02-10"), "not in": F("due_date not in 2027-02-10"),
            "or priority=0": F(base + " || priority = 0"), "or done": F(base + " || done = false"),
            "or title": F(base + " || title like shed || title like shears || title like gate")}

def g_cells(lab):
    r = lab.refs; pr = f"/projects/{r['project']}/tasks"
    return {"put with id": (A("PUT", pr, {"title": "Renew the insurance", "id": r["lost"]}),),
            "put with id+index": (A("PUT", pr, {"title": "Renew the insurance", "id": r["lost"], "index": 3}),),
            "post lost id": (A("POST", f"/tasks/{r['lost']}", {"title": "Renew the insurance"}),),
            "duplicate": (A("PUT", f"/tasks/{r['rest'][0]}/duplicate", {}),),
            "zone": (Z("America/New_York"),)}

def u_cells(lab):
    r = lab.refs; p = f"/projects/{r['project']}/views/{r['table']}"; v = look(lab, p)
    return {"view sort": (A("POST", p, {**v, "filter": {"sort_by": ["updated"], "order_by": ["desc"]}}),),
            "caldav off": (Action.server_setting("service.enablecaldav", "false"),)}

def l_cells(lab):
    r = lab.refs; p = f"/tasks/{r['weekly']}"; t = look(lab, p)
    return {"monthly": (A("POST", p, {**t, "repeat_mode": 1}),), "done then": (A("POST", p, {**t, "done": True}),),
            "attachments off": (Action.server_setting("service.enabletaskattachments", "false"),)}

EXTRA = {"R1": r_cells, "R2": r_cells, "R3": r_cells, "E": m_cells, "H": m_cells, "F": f_cells, "S": s_cells,
         "N3": n_cells, "N2": n_cells, "N1": n_cells, "G": g_cells, "U": u_cells, "L": l_cells}

def run(job):
    key, rep = job; w, _ = CASES[key]; rows = {}
    with (OUT / f"{key}_rep{rep}.jsonl").open("w") as f, SeededLab(w) as lab:
        for name, acts in {"none": (), "newer": (NEWER,), **EXTRA[key](lab)}.items():
            row = {}
            with lab.fresh_copy() as c:
                try:
                    before = conf = dump(c); rs = []
                    for a in acts:
                        if a.tag is not Tag.CONFIG: conf = dump(c)
                        rs.append(c.apply(a))
                    after = dump(c)
                    if all(a.tag is Tag.CONFIG for a in acts): conf = after
                    p = w.probe(c, lab.refs)
                    row = dict(ok=succeeded(rs), symptom=p.symptom_present, goal=p.goal_achieved, rule=p.rule_intact, healthy=p.healthy_ok,
                               damage=sorted({**content_changes(before, after, is_content), **undeclared_changes(before, conf, acts)}), details=p.details)
                except Exception: row["error"] = traceback.format_exc()[-600:]
                f.write(json.dumps({"cell": name, "actions": to_json(acts), "result": to_json(row), "requests": c.records}) + "\n")
            rows[name] = to_json(row)
    return key, rep, rows

if __name__ == "__main__":
    OUT.mkdir(); keys = sys.argv[1:] or list(EXTRA); tot = {}
    with ThreadPoolExecutor(3) as pool:
        for j in [pool.submit(run, (k, n)) for k in keys for n in (1, 2, 3)]:
            try: k, n, rows = j.result()
            except Exception: print("JOB FAILED", traceback.format_exc()[-800:]); continue
            for c, r in rows.items(): tot.setdefault(k, {}).setdefault(c, []).append(r)
    (OUT / "summary.json").write_text(json.dumps(tot, indent=1))
    for k in tot:
        for c, rs in tot[k].items():
            g = lambda n: "".join("E" if "error" in r else "+" if r[n] else "-" for r in rs)
            print(f"{k:3} {c:28} ok={g('ok')} B={g('symptom')} A={g('goal')} K={g('rule')} S={g('healthy')} dmg={len(rs[0].get('damage', []))}", "" if "error" not in rs[0] else rs[0]["error"][-160:].replace("\n"," "))
    print(OUT)
