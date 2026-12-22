"""Probe: two done cards in a limited bucket, hidden by a filter that is either
stored on the view or only sent as a query parameter. Prints JSONL."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from vikunja_env import start

for version in ("2.3.0", "2.4.0"):
    for stored in (True, False):
        with start(version) as i:
            i.register("tester", "Synthetic-pass-1")
            pid = i.request("PUT", "/projects", {"title": "Alpha"}).body["id"]
            view = [v for v in i.request("GET", "/projects/%d/views" % pid).body
                    if v["view_kind"] == "kanban"][0]
            board = "/projects/%d/views/%d" % (pid, view["id"])
            bucket = i.request("GET", board + "/buckets").body[1]
            original_done_bucket = view["done_bucket_id"]
            view["done_bucket_id"] = 0  # otherwise done cards jump to "Done"
            i.request("POST", board, view)
            ids = [i.request("PUT", "/projects/%d/tasks" % pid, {"title": "T%d" % n}).body["id"]
                   for n in range(3)]
            for task in ids[:2]:
                i.request("POST", board + "/buckets/%d/tasks" % bucket["id"], {"task_id": task})
                i.request("POST", "/tasks/%d" % task, {"title": "T", "done": True})
            bucket["limit"] = 2
            i.request("POST", board + "/buckets/%d" % bucket["id"], bucket)
            query = "?filter=done%20%3D%20false"
            if stored:
                view["filter"] = {"filter": "done = false"}
                i.request("POST", board, view)
                query = ""
            columns = i.request("GET", board + "/tasks" + query).body
            shown = {c["title"]: [t["id"] for t in c.get("tasks") or []] for c in columns}
            move = i.request("POST", board + "/buckets/%d/tasks" % bucket["id"], {"task_id": ids[2]})
            print(json.dumps({
                "version": version, "filter": "stored on view" if stored else "query parameter",
                "default_done_bucket_id": original_done_bucket, "shown": shown,
                "move_status": move.status, "move_code": move.body.get("code"),
                "records": i.records}))
