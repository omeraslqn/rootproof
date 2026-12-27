"""live_attack.py TREE PART: extra steps and creating remedies on real copies of an enriched world."""
import sys
T, PART = sys.argv[1:3]; sys.path[:0] = [T + "/src", T + "/scripts"]
from dataclasses import replace
import core.compare as C
assert C.__file__.startswith(T)
from core.types import Action
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
from verify_gate import WORLDS, Trial, build, SETTING, NEWER, limit_actions, get
from worlds import limit_worlds
W = WORLDS["W2"]; API = Action.api
def ok(app, m, p, b=None):
    r = app.request(m, p, b); assert 200 <= r.status < 300, (m, p, r.status, r.body); return r.body
def seed(app):
    refs = W.seed(app); x = {}
    x["old"] = ok(app, "PUT", "/projects", {"title": "Old"}); q = x["old"]["id"]
    x["t"] = ok(app, "PUT", f"/projects/{q}/tasks", {"title": "archived task"})["id"]
    ok(app, "POST", f"/projects/{q}", {**x["old"], "is_archived": True})
    x["live"] = ok(app, "PUT", "/projects", {"title": "Live"})["id"]; x["lt"] = ok(app, "PUT", f"/projects/{x['live']}/tasks", {"title": "lt"})["id"]
    x["lk"] = next(v["id"] for v in ok(app, "GET", f"/projects/{x['live']}/views") if v["view_kind"] == "kanban")
    return {**refs, "x": x}
with SeededLab(replace(W, seed=seed)) as lab:
    refs, x = lab.refs, lab.refs["x"]; board, limit, move = limit_actions(lab); case = build_case(lab)
    def look(f):
        with lab.fresh_copy() as c: return f(c)
    hidden = look(lambda a: limit_worlds.real_cards(a, refs)); create = API("PUT", board + "/buckets", {"title": "Archive"})
    def ids(c): return [c.apply(API("PUT", board + "/buckets", {"title": str(i)})).body["id"] for i in range(2)]
    one, two = look(ids); fix = (create, *move(hidden, one)); q, lv, t = x["old"]["id"], x["live"], hidden[0]
    back = API("POST", f"/projects/{q}", {**x["old"], "is_archived": False})
    harm = {"unarchive": (back,), "saved filter": (API("PUT", "/filters", {"title": "f", "filters": {"filter": "done = false"}}),),
      "share": (API("PUT", f"/projects/{lv}/shares", {"permission": 0}),), "relation": (API("PUT", f"/tasks/{t}/relations", {"other_task_id": x["lt"], "relation_kind": "subtask"}),),
      "duplicate project": (API("PUT", f"/projects/{lv}/duplicate", {"parent_project_id": 0}),), "duplicate task": (API("PUT", f"/tasks/{x['lt']}/duplicate", {}),),
      "bucket elsewhere": (API("PUT", f"/projects/{lv}/views/{x['lk']}/buckets", {"title": "z"}),), "task in another project": (API("PUT", f"/projects/{lv}/tasks", {"title": "z"}),),
      "unarchive + new project + move archived task there": (back, API("PUT", "/projects", {"title": "N"}), API("POST", f"/tasks/{x['t']}", {"title": "archived task", "project_id": lv + 1})),
      "move archived task into the new project without unarchiving": (API("PUT", "/projects", {"title": "N"}), API("POST", f"/tasks/{x['t']}", {"title": "archived task", "project_id": lv + 1})),
      "unarchive + 2.4.0": (back, NEWER)}
    column = look(lambda a: (a.apply(create), next(c for c in get(a, board + "/buckets") if c["id"] == one))[1])
    right = {"create + move": fix, "two new columns, one card each": (create, API("PUT", board + "/buckets", {"title": "B"}), *move(hidden[:1], one), *move(hidden[1:2], two)),
      "create, move one": fix[:2], "create with position": (API("PUT", board + "/buckets", {"title": "Archive", "position": 900}), *fix[1:]),
      "trailing slash in the path": (API("PUT", board + "/buckets/", {"title": "Archive"}), *fix[1:]), "create twice as named, limit 0": (API("PUT", board + "/buckets", {"title": "Archive", "limit": 0, "count": 0}), *fix[1:])}
    group = {n: (fix[:1] + e + fix[1:]) for n, e in harm.items()} if PART == "harm" else right
    n, k = map(int, sys.argv[3].split("/"))
    for name, steps in list(group.items())[n::k]:
        p, _ = build(Trial(name, SETTING, steps, (limit(4),) if NEWER in steps else (NEWER,)), lab)
        g = CodeGate(lab, None, workers=2); r = g.evaluate(case, p, None)
        print(PART, name, "| ACCEPTED" if r.accepted else "| refused", sorted(c.code.value for c in r.checks if not c.passed), r.changed_fields[:4], [c.detail[:140] for c in r.checks if not c.passed and c.code.value in ("ACTIONS", "FORM", "MEASUREMENT")], g.copies, "copies", flush=True)
