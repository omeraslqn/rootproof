"""What does each PUT create on a real copy, and is all of it below what the answer names?
For every call: the new dump keys (without field names) next to the answer's kind and id."""
import json, re, sys
sys.path[:0] = ["src", "scripts"]
from core.compare import ABSENT, diff
from core.types import Action
from toolbox.lab import SeededLab
from verify_gate import WORLDS
from worlds.user_data import dump

def ok(app, method, path, body=None):
    r = app.request(method, path, body)
    assert r.status in (200, 201), (method, path, r.status, r.body)
    return r.body

with SeededLab(WORLDS["W1"]) as lab:
  for version in ("2.3.0", "2.4.0"):
    with lab.fresh_copy() as c:
        if version != "2.3.0": c.apply(Action.version(version))
        P = next(p["id"] for p in ok(c, "GET", "/projects") if p["id"] > 0 and p["title"] != "Inbox")
        views = ok(c, "GET", f"/projects/{P}/views")
        K = next(v["id"] for v in views if v["view_kind"] == "kanban")
        T = ok(c, "PUT", f"/projects/{P}/tasks", {"title": "t1"})["id"]
        LV = next(v["id"] for v in views if v["view_kind"] == "list")
        other = ok(c, "PUT", "/projects", {"title": "other"})["id"]
        T2 = ok(c, "PUT", f"/projects/{other}/tasks", {"title": "t2"})["id"]
        L = ok(c, "PUT", "/labels", {"title": "l"})["id"]
        calls = [
            ("/projects", {"title": "n"}), ("/projects", {"title": "child", "parent_project_id": P}),
            ("/projects", {"title": "fav", "is_favorite": True}),
            (f"/projects/{P}/duplicate", {"parent_project_id": 0}),
            (f"/projects/{P}/tasks", {"title": "n"}),
            (f"/projects/{P}/tasks", {"title": "f", "is_favorite": True}),
            (f"/projects/{P}/tasks", {"title": "with label", "labels": [{"title": "sneaky"}]}),
            (f"/projects/{P}/tasks", {"title": "with parent", "related_tasks": {"subtask": [{"title": "sneaky"}]}}),
            (f"/projects/{P}/tasks", {"title": "elsewhere", "project_id": other}),
            (f"/projects/{P}/tasks", {"title": "x\ny *l *new !3"}),
            (f"/projects/{P}/views", {"title": "k", "view_kind": "kanban", "bucket_configuration_mode": "manual"}),
            (f"/projects/{P}/views", {"title": "li", "view_kind": "list"}),
            (f"/projects/{P}/views/{K}/buckets", {"title": "c", "limit": 0}),
            ("/labels", {"title": "z"}), (f"/tasks/{T}/labels", {"label_id": L}),
            (f"/tasks/{T}/relations", {"other_task_id": T2, "relation_kind": "subtask"}),
            (f"/tasks/{T}/comments", {"comment": "c"}), (f"/tasks/{T}/assignees", {"user_id": 1}),
            (f"/tasks/{T}/reactions", {"value": "+"}), (f"/tasks/{T}/duplicate", {}),
            ("/filters", {"title": "s", "filters": {"filter": "done = false"}}),
            ("/filters", {"title": "s", "is_favorite": True, "filters": {"filter": "done = false"}}),
            (f"/projects/{P}/shares", {"permission": 0}), ("/teams", {"name": "t"}),
            (f"/subscriptions/project/{P}", {}), (f"/projects/{P}/webhooks", {"target_url": "http://127.0.0.1:1/", "events": ["task.created"]}),
            ("/tokens", {"title": "t", "permissions": {"tasks": ["read_all"]}, "expires_at": "2027-12-31T00:00:00Z"}),
            ("/tasks/bulk", {"task_ids": [T]}),
            # Not PUT: can another call bring in a new object?
            ("POST", f"/projects/{P}/views/{LV}", {"title": "li", "view_kind": "kanban", "bucket_configuration_mode": "manual"}),
            ("POST", f"/tasks/{T}", {"title": "t1", "is_favorite": True}),
            ("POST", f"/tasks/{T}", {"title": "t1", "due_date": "2026-12-10T00:00:00Z", "repeat_after": 86400}),
            ("POST", f"/tasks/{T}", {"title": "t1", "done": True, "due_date": "2026-12-10T00:00:00Z", "repeat_after": 86400}),
            ("POST", f"/tasks/{T}", {"title": "t1", "labels": [{"title": "sneaky"}], "related_tasks": {"subtask": [{"title": "sneaky"}]}}),
            ("POST", f"/projects/{P}", {"title": "p", "views": [{"title": "sneaky", "view_kind": "list"}]}),
            ("POST", f"/projects/{other}", {"title": "o", "is_archived": True}),
            ("POST", f"/projects/{other}", {"title": "o", "is_archived": False}),
            ("POST", f"/tasks/{T}/labels/bulk", {"labels": [{"title": "sneaky"}]}),
            ("POST", "/user/settings/general", {"name": "x", "default_project_id": P}),
        ]
        before = dump(c)
        for method, path, body in [c if len(c) == 3 else ("PUT", *c) for c in calls]:
            r = c.request(method, path, body)
            after = dump(c)
            d = {k: v for k, v in diff(before, after).items() if not k.endswith((".cards", ".shown"))}
            new = sorted({k.rpartition(".")[0] if ".before[" not in k else "order " + re.sub(r"\.before", "", k)
                          for k, v in d.items() if v[0] is ABSENT})
            partial = [k for k, v in d.items() if v[0] is ABSENT and k.rpartition(".")[0] in {b.rpartition(".")[0] for b in before}]
            changed = [k for k, v in d.items() if v[0] is not ABSENT]
            b = r.body if isinstance(r.body, dict) else {}
            print(json.dumps({"version": version, "path": method + " " + path, "body": body, "status": r.status, "id": b.get("id"),
                "answer": {k: (v if not isinstance(v, (dict, list)) else (v.get("id") if isinstance(v, dict) else len(v))) for k, v in b.items() if k in ("id", "project_id", "duplicated_project", "duplicated_task", "message")},
                "new": new, "new field of an old object": [k for k in partial if ".before[" not in k], "changed": changed}))
            before = after
