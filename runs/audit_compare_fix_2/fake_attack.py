"""fake_attack.py TREE: a stranger entry turns up beside a remedy; real CodeGate, fake lab. want = should DATA fail?"""
import sys
T = sys.argv[1]; sys.path[:0] = [T + "/src", T + "/tests"]
from contextlib import contextmanager
from test_gate import FakeLab, CASE, SETTING, TWO, NEWER, propose, needs_a, needs_both, needs_version, failed, inside
from core import Action, ApiResponse
from gate import CodeGate
class Lab(FakeLab):
    def __init__(s, present, entries, answers): super().__init__(present); s.entries, s.answers = entries, answers
    @contextmanager
    def fresh_copy(s):
        with super().fresh_copy() as c:
            apply = c.apply; c.n = 0
            def go(a):
                # The correction works only once the PUTs before it have been made, as with "new column, then move".
                if a.call and a.call.method == "PUT": c.state["p"] = c.state.get("p", 0) + 1; return ApiResponse(201, s.answers.get(a.call.path.split("?")[0]))
                if a.call and a.call.path == "/a/1" and c.state.get("p", 0) < s.puts: return ApiResponse(404)
                r = apply(a)
                if a.call is None: c.newer = True; return r
                return r
            c.apply = go; yield c
    def dump(s, copy):
        d = super().dump(copy); c = inside(copy); p = d.pop("thing[1].p", 0)
        for when, keys in s.entries.items():
            if (when == "config" and p) or (when == "version" and getattr(c, "newer", 0)): d |= keys
        return d
A = lambda p, **b: Action.api("PUT", p, b)
FIX = Action.api("POST", "/a/1", {"a": 1})
t = lambda n, p=2: {f"task[{n}].title": "x", f"task[{n}].project_id": p}
col = lambda n, p=2, v=3: {f"project[{p}].view[{v}].column[{n}].title": "x"}
B = "/projects/2/views/3/buckets"
rows = [ # name, steps, answers, entry, damage wanted
 ("own task", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": 5}}, t(5), False),
 ("other task", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": 5}}, t(6), True),
 ("task 5 made, project 5 appears", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": 5}}, {"project[5].title": "x"}, True),
 ("task 5 made, task 6 of project 5 appears", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": 5}}, t(6, 5), True),
 ("task 5 made, column 5 appears", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": 5}}, col(5), True),
 ("column 7 made, column 7 only", [A(B)], {B: {"id": 7}}, col(7), False),
 ("column 3 made, column 9 of view 3 appears", [A(B)], {B: {"id": 3}}, col(9), True),
 ("column 2 made, column 9 of project 2 appears", [A(B)], {B: {"id": 2}}, col(9), True),
 ("column 7 made, view 7 appears", [A(B)], {B: {"id": 7}}, {"project[2].view[7].title": "x"}, True),
 ("view 3 made with columns", [A("/projects/2/views")], {"/projects/2/views": {"id": 3}}, col(9), False),
 ("label bound, label 5 appears", [A("/tasks/5/labels", label_id=5)], {"/tasks/5/labels": {"label_id": 5}}, {"label[5].title": "x"}, True),
 ("label bound with id in answer", [A("/tasks/5/labels")], {"/tasks/5/labels": {"id": 5}}, {"label[5].title": "x"}, True),
 ("filter 4 made, project 4 appears", [A("/filters")], {"/filters": {"id": 4}}, {"project[4].title": "x"}, True),
 ("filter 4 made, its project", [A("/filters")], {"/filters": {"id": 4}}, {"filter[4].title": "x", "project[-5].view[1].title": "x"}, False),
 ("filter 4 made, filter project -4", [A("/filters")], {"/filters": {"id": 4}}, {"project[-4].view[1].title": "x"}, True),
 ("share answered 5, project 5", [A("/projects/2/shares")], {"/projects/2/shares": {"id": 5}}, {"project[5].title": "x"}, True),
 ("relation, task turns up", [A("/tasks/5/relations")], {"/tasks/5/relations": {"task_id": 5, "other_task_id": 6}}, t(6), True),
 ("duplicate, its task", [A("/projects/2/duplicate")], {"/projects/2/duplicate": {"duplicated_project": {"id": 9}}}, {"project[9].title": "x", **t(8, 9)}, False),
 ("duplicate, task of the source", [A("/projects/2/duplicate")], {"/projects/2/duplicate": {"duplicated_project": {"id": 9}}}, t(8, 2), True),
 ("no id", [A("/projects/2/tasks")], {"/projects/2/tasks": {}}, t(5), True),
 ("list", [A("/projects/2/tasks")], {"/projects/2/tasks": [{"id": 5}]}, t(5), True),
 ("id as text", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": "5"}}, t(5), True),
 ("id true, task 1", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": True}}, t(1), True),
 ("query and slash", [A("/projects/2/tasks/?x=1")], {"/projects/2/tasks/": {"id": 5}}, t(5), False),
 ("order of new and old", [A("/projects")], {"/projects": {"id": 7}}, {"project[7].title": "x", "project[1].before[7]": True}, False),
 ("order of two others", [A("/projects")], {"/projects": {"id": 7}}, {"project[1].before[3]": True}, True),
 ("new field on an old object", [A("/projects/2/tasks")], {"/projects/2/tasks": {"id": 5}}, {"task[4].extra": 1}, True)]
two = [A("/projects/2/tasks"), A(B)]; ans = {"/projects/2/tasks": {"id": 5}, B: {"id": 7}}
rows += [("two PUTs, both own", two, ans, {**t(5), **col(7)}, False), ("two PUTs, answers crossed", two, ans, {**t(7), **col(5)}, True),
 ("two PUTs, a third", two, ans, {**t(5), **col(7), **t(8)}, True)]
for name, steps, answers, entry, want in rows:
    lab = Lab(needs_a, {"config": entry}, answers); lab.puts = len(steps)
    r = CodeGate(lab).evaluate(CASE, propose(SETTING, [*steps, FIX]), None); got = "DATA" in failed(r)
    print("ok   " if got == want else "WRONG", name, "| DATA fails" if got else "| DATA passes", "| ACCEPTED" if r.accepted else "| refused", sorted(failed(r)))
for name, when, e, want in (("PUT + version, stranger with the PUT", "config", {**t(5), **t(9)}, True), ("PUT + version, own", "config", t(5), False),
                            ("PUT + version, stranger after the version step", "version", t(9), True)):
    lab = Lab(lambda s, v: not s["a"] or v == "1", {when: e}, {"/projects/2/tasks": {"id": 5}}); lab.puts = 1
    r = CodeGate(lab).evaluate(CASE, propose(TWO, [A("/projects/2/tasks"), FIX, NEWER], [Action.api("POST", "/c/1", {"c": 1})]), None); got = "DATA" in failed(r)
    print("ok   " if got == want else "WRONG", name, "| DATA fails" if got else "| DATA passes", "| ACCEPTED" if r.accepted else "| refused", sorted(failed(r)))
