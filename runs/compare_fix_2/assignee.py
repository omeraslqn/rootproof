"""B2 on a real copy: can one call break something that a second call puts back?
A task is edited with a body that leaves out its assignee; then the assignee is added again."""
import sys
sys.path[:0] = ["src", "scripts"]
from core.compare import content_changes, diff
from toolbox.lab import SeededLab
from verify_gate import WORLDS
from worlds.user_data import dump, is_content
with SeededLab(WORLDS["W3"]) as lab, lab.fresh_copy() as c:
    task = c.request("GET", "/projects/%d/tasks" % lab.refs["project"]).body[0]
    path, me = "/tasks/%d" % task["id"], c.request("GET", "/user").body["id"]
    print("assign", c.request("PUT", path + "/assignees", {"user_id": me}).status)
    start = dump(c)
    body = {k: v for k, v in task.items() if k != "assignees"} | {"priority": 5}
    print("edit", c.request("POST", path, body).status, "content changed:", content_changes(start, dump(c), is_content).keys())
    print("assign again", c.request("PUT", path + "/assignees", {"user_id": me}).status, "left:", diff(start, dump(c)))
