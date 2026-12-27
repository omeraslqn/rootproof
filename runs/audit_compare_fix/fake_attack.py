"""fake_attack.py TREE: wrong and harmless changes through the real CodeGate on a fake lab."""
import copy, json, sys
T = sys.argv[1]; sys.path[:0] = [T + "/src", T + "/tests"]
from contextlib import contextmanager
from test_gate import FakeLab, CASE, SETTING, propose, put, needs_a, inside
from core.types import Action
from core.compare import flatten
from gate import CodeGate
from worlds.user_data import is_content
NO = object()
A, Z = "2026-12-27T12:00:00+03:00", "2026-12-27T09:00:00Z"
Y1 = "0001-01-01T00:00:00Z"
class Lab(FakeLab):
    def __init__(self, key, old, new):
        super().__init__(needs_a, side_effect={"x": new}); self.key, self.old = key, old
        object.__setattr__(self.world, "is_content", lambda k: not k.startswith("thing[1]") and is_content(k))
    @contextmanager
    def fresh_copy(self):
        with super().fresh_copy() as c:
            c.state["x"] = self.old; yield c
    def dump(self, c):
        inside(c).dumped = True
        s = c.request("GET", "/dump").body
        obj, name = self.key.rsplit(".", 1)
        out = {f"thing[1].{k}": s[k] for k in "abc"}
        out.update(flatten(obj, {} if s["x"] is NO else {name: s["x"]})); return out
WRONG = [(f"{o}.{f}", a, b, "text") for o, f in (("task[1]", "title"), ("task[1]", "description"),
         ("project[1]", "title"), ("project[1].view[2].column[3]", "title"), ("label[1]", "title"), ("filter[1]", "title"))
         for a, b in ((A, Z), (Y1, "not set"), (Y1, "0001-01-01T05:00:00Z"), ("2026-02-31T12:00:00Z", "2026-02-31T13:00:00Z"),
                      ("2026-02-31T12:00:00Z", "x"), ("<absent>", NO), ("<absent>", "x"), ("x", "<absent>"), ("not set", Y1), ("", None), ("x", ""), ("x", NO))]
WRONG += [("task[1].comments", [{"id": 1, "comment": A}], [{"id": 1, "comment": Z}], "comment text"),
  ("task[1].labels", [{"title": A}], [{"title": Z}], "label in task"),
  ("task[1].updated", "customer", "x", "field called updated, top level, not a time"),
  ("task[1].x", {"updated": "customer"}, {"updated": "x"}, "nested updated, not a time"),
  ("task[1].x", {"updated": A}, {"updated": "2027-01-01T00:00:00Z"}, "nested updated, a time"),
  ("task[1].x", {"updated": A}, {}, "nested updated time removed"),
  ("task[1].x", {"created": A}, {"created": Z}, "nested free field called created, other text same moment"),
  ("user.settings.frontend_settings", {"updated": A}, {"updated": Z}, "frontend_settings updated"),
  ("user.settings.frontend_settings", {"n": {"due_date": A}}, {"n": {"due_date": Z}}, "frontend nested time name"),
  ("user.settings.frontend_settings", {"n": 1}, {"n": True}, "frontend 1/true"),
  ("task[1].x", None, NO, "null to missing"), ("task[1].x", NO, None, "missing to null (new field)"),
  ("task[1].x", 1, "1", "1/'1'"), ("task[1].x", 1, True, "1/true"), ("task[1].x", 0, False, "0/false"),
  ("task[1].x", 0, None, "0/null"), ("task[1].x", [], None, "[]/null"), ("task[1].x", 1, 1.0, "1/1.0"),
  ("task[1].x", [1, 2], [2, 1], "list order"),
  ("task[1].due_date", Z, "2026-12-27T10:00:00Z", "due date moved"),
  ("task[1].due_date", Z, "2026-12-27T09:00:00.000000001Z", "due date nanosecond"),
  ("task[1].due_date", Y1, "0001-01-01T00:00:00+05:00", "year 1 other"), ("task[1].due_date", Z, Y1, "due date cleared"),
  ("task[1].due_date", Z, NO, "due date removed"), ("task[1].due_date", Z, None, "due date null"),
  ("task[1].due_date", "2026-02-31T12:00:00Z", "2026-02-31T13:00:00Z", "invalid due date"),
  ("task[1].due_date", "2026-12-27T09:00:00", "2026-12-27T10:00:00", "due without zone"),
  ("task[1].reminders", [{"reminder": Z}], [{"reminder": "2026-12-28T09:00:00Z"}], "reminder moved"),
  ("task[1].created", Z, "2026-12-28T09:00:00Z", "created moved"),
  ("task[1].subscription", {"id": 1}, None, "subscription (known limit)"), ("task[1].position", 1, 2, "position (known limit)"),
  ("user.settings.week_start", 0, False, "setting 0/false")]
FINE = [("task[1].due_date", A, Z, "zone"), ("task[1].reminders", [{"reminder": A}], [{"reminder": Z}], "zone nested"),
  ("task[1].created_by", {"created": A, "updated": A}, {"created": Z, "updated": Y1}, "user stamps"),
  ("task[1].updated", A, "2027-01-01T00:00:00Z", "updated"), ("task[1].x", {"a": 1, "b": 2}, {"b": 2, "a": 1}, "field order"),
  ("task[1].title", "<absent>", "<absent>", "marker kept"), ("task[1].title", A, A, "time text kept"),
  ("task[1].x", NO, NO, "missing kept"), ("task[1].due_date", "9999-12-31T23:59:59-12:00", "9999-12-31T23:59:59-12:00", "end of time kept"),
  ("task[1].due_date", "9999-12-31T18:00:00-06:00", "9999-12-31T23:00:00-01:00", "end of time other zone")]
show = lambda v: "MISSING" if v is NO else json.dumps(v)
for want, cases in (("reject", WRONG), ("accept", FINE)):
    for key, old, new, note in cases:
        for how in ("side effect", "named") if want == "reject" else ("side effect",):
            lab = Lab(key, old, new); step = put("a")
            if how == "named" :
                if new is NO: continue
                lab.side_effect = {}; step = Action.api("POST", "/a/1", {"a": 1, "x": new})
            facts = lambda refs: {"thing[1].a": bool}
            object.__setattr__(lab.world, "facts", facts)
            try:
                r = CodeGate(lab).evaluate(CASE, propose(SETTING, [step]), None)
                got = "accept" if r.accepted else "reject"; why = [c.code.value for c in r.checks if not c.passed]
            except Exception as e: got, why = "CRASH", [f"{type(e).__name__}: {e}"]
            print("ok   " if got == want else "WRONG", want, got, how, key, show(old), "->", show(new), note, why)
