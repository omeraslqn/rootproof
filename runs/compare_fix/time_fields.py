"""Which fields of a full dump hold a time on a real copy, and whether the same data
reads the same when the server runs in another time zone. Two copies, one at a time."""
import re, sys
from dataclasses import replace
sys.path[:0] = ["src", "scripts"]
from core.compare import TIME_FIELDS, diff
from core.types import Action
from toolbox.lab import SeededLab
from verify_gate import WORLDS, TZ
from worlds.user_data import dump

TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d.*")
world, raw = WORLDS["W4"], {}

def walk(name, value):
    if isinstance(value, dict):
        for k, v in value.items():
            walk(k, v)
    elif isinstance(value, list):
        for v in value:
            walk(name, v)
    elif isinstance(value, str) and TIME.fullmatch(value):
        raw.setdefault(name, value)

def ok(reply):
    assert reply.status in (200, 201), (reply.status, reply.body)
    return reply.body

def seed(app):
    refs = world.seed(app)
    t = ok(app.request("PUT", "/projects/%d/tasks" % refs["project"], {
        "title": "x", "due_date": "2026-12-20T10:00:00+03:00", "start_date": "2026-12-18T10:00:00Z",
        "end_date": "2026-12-19T10:00:00Z", "reminders": [{"reminder": "2026-12-19T08:00:00Z"}],
        "repeat_after": 86400}))
    label = ok(app.request("PUT", "/labels", {"title": "l"}))
    ok(app.request("PUT", "/tasks/%d/labels" % t["id"], {"label_id": label["id"]}))
    ok(app.request("PUT", "/tasks/%d/comments" % t["id"], {"comment": "c"}))
    ok(app.request("PUT", "/tasks/%d/assignees" % t["id"], {"user_id": 1}))
    return refs

class Spy:
    def __init__(self, app): self.app = app
    def request(self, *a):
        reply = self.app.request(*a); walk("", reply.body); return reply

with SeededLab(replace(world, seed=seed)) as lab:
    found = []
    for zone in (None, "Asia/Karachi"):
        with lab.fresh_copy() as copy:
            if zone:
                copy.apply(Action.server_setting(TZ, zone))
            found.append(dump(Spy(copy)))
    print("fields with a time in the answers:", raw)
    print("not in TIME_FIELDS:", sorted(set(raw) - TIME_FIELDS), "never seen:", sorted(TIME_FIELDS - set(raw)))
    print("changed by the other server zone:", {k: v for k, v in diff(*found).items()})
    print("reminder in the dump:", [v for k, v in found[0].items() if k.endswith(".reminders") and v])
