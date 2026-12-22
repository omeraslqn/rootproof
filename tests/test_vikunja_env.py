"""Real tests: they run the actual Vikunja binaries from vendor/.

    python3 -m unittest -v tests/test_vikunja_env.py

Set VIKUNJA_ENV_RECORD_DIR to keep every API request/response as JSONL.
"""

import json
import os
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vikunja_env import VikunjaError, start  # noqa: E402

RECORD_DIR = os.environ.get("VIKUNJA_ENV_RECORD_DIR")
USER, PASSWORD = "tester", "Synthetic-pass-1"
CLOCK = 1767312000  # 2026-01-02T00:00:00Z


def migration_ids(instance):
    with sqlite3.connect(str(instance.data / "app.db")) as db:
        return {row[0] for row in db.execute("select id from migration")}


class VikunjaEnvTest(unittest.TestCase):
    def launch(self, *args, **kwargs):
        instance = start(*args, **kwargs)
        self.addCleanup(self.finish, instance)
        return instance

    def finish(self, instance):
        instance.destroy()
        self.assertFalse(instance.root.exists())
        if RECORD_DIR:
            path = Path(RECORD_DIR) / (self._testMethodName + ".jsonl")
            with path.open("a") as out:
                for record in instance.records:
                    out.write(json.dumps(record) + "\n")

    def ok(self, instance, method, path, body=None):
        response = instance.request(method, path, body)
        self.assertIn(response.status, (200, 201), (method, path, response.body))
        return response.body

    def seeded(self, version):
        """Stopped instance with one project and one task, plus its snapshot."""
        origin = self.launch(version)
        origin.register(USER, PASSWORD)
        project = self.ok(origin, "PUT", "/projects", {"title": "Alpha", "identifier": "ALP"})
        self.ok(origin, "PUT", "/projects/%d/tasks" % project["id"], {"title": "First"})
        origin.stop()
        self.assertEqual(origin.last_exit_code, 0)
        snapshot = origin.snapshot()
        self.addCleanup(snapshot.delete)
        return origin, snapshot, project["id"]

    def titles(self, instance, project):
        return [t["title"] for t in self.ok(instance, "GET", "/projects/%d/tasks" % project)]

    def check_lifecycle(self, version):
        origin, snapshot, project = self.seeded(version)
        copy = self.launch(version, snapshot=snapshot)
        self.assertNotEqual(copy.root, origin.root)
        copy.login(USER, PASSWORD)
        self.ok(copy, "PUT", "/projects/%d/tasks" % project, {"title": "Second"})
        before = self.titles(copy, project)
        self.assertCountEqual(before, ["First", "Second"])
        pid = copy._process.pid
        copy.restart()
        self.assertNotEqual(copy._process.pid, pid)
        self.assertEqual(self.titles(copy, project), before)  # token survives too
        # The change stayed in the copy: a second copy has only the seed data.
        other = self.launch(version, snapshot=snapshot)
        other.login(USER, PASSWORD)
        self.assertEqual(self.titles(other, project), ["First"])

    def test_lifecycle_2_3_0(self):
        self.check_lifecycle("2.3.0")

    def test_lifecycle_2_4_0(self):
        self.check_lifecycle("2.4.0")

    def test_upgrade_copy_to_2_4_0(self):
        origin, snapshot, project = self.seeded("2.3.0")
        old = migration_ids(origin)
        copy = self.launch("2.4.0", snapshot=snapshot)
        copy.login(USER, PASSWORD)
        self.assertEqual(self.titles(copy, project), ["First"])
        copy.stop()
        new = migration_ids(copy)
        self.assertTrue(old < new)
        print("migrations 2.3.0=%d, after 2.4.0=%d, added=%s" % (
            len(old), len(new), sorted(new - old)))
        # The snapshot itself is still a 2.3.0 database and still starts there.
        again = self.launch("2.3.0", snapshot=snapshot)
        again.login(USER, PASSWORD)
        self.assertEqual(self.titles(again, project), ["First"])

    def test_isolation_rules(self):
        instance = self.launch("2.3.0")
        with self.assertRaises(VikunjaError):
            instance.snapshot()  # still running
        with self.assertRaises(VikunjaError):
            start("2.3.0", config={"service.interface": "0.0.0.0:3456"})
        sockets = subprocess.run(
            ["/usr/sbin/lsof", "-nP", "-a", "-p", str(instance._process.pid), "-i", "-Fn"],
            capture_output=True, text=True).stdout
        names = [line[1:] for line in sockets.splitlines() if line.startswith("n")]
        self.assertEqual(names, ["127.0.0.1:%d" % instance.port])
        self.assertFalse(instance.request("GET", "/info").body["webhooks_enabled"])

    def test_snapshot_tampering_is_detected(self):
        _, snapshot, _ = self.seeded("2.3.0")
        with (snapshot.path / "app.db").open("ab") as db:
            db.write(b"x")
        with self.assertRaises(VikunjaError):
            start("2.3.0", snapshot=snapshot)

    def test_shifted_clock(self):
        for version in ("2.3.0", "2.4.0"):
            with self.subTest(version=version):
                instance = self.launch(version, clock_start=CLOCK)
                instance.register(USER, PASSWORD)
                project = self.ok(instance, "PUT", "/projects", {"title": "Alpha"})
                tasks = "/projects/%d/tasks" % project["id"]
                task = self.ok(instance, "PUT", tasks, {
                    "title": "Due", "due_date": "2026-01-02T12:00:00Z"})
                self.assertTrue(task["created"].startswith("2026-01-02T00:00:"), task["created"])
                # "now" in filters follows the shifted clock.
                soon = self.ok(instance, "GET", tasks + "?filter=due_date%20%3E%20now%20%26%26%20due_date%20%3C%20now%2B1d")
                self.assertEqual([t["title"] for t in soon or []], ["Due"])
                instance.restart()
                self.assertEqual(self.titles(instance, project["id"]), ["Due"])

    def check_api(self, version):
        """Walk the endpoints that docs/arastirma/vikunja.md marks as executed."""
        i = self.launch(version, config={"service.timezone": "Europe/Istanbul"})
        i.register(USER, PASSWORD)
        project = self.ok(i, "PUT", "/projects", {"title": "Alpha"})
        base = "/projects/%d" % project["id"]
        views = {v["view_kind"]: v for v in self.ok(i, "GET", base + "/views")}
        board = base + "/views/%d" % views["kanban"]["id"]
        tasks = [self.ok(i, "PUT", base + "/tasks", {"title": "T%d" % n}) for n in range(3)]
        self.assertEqual([t["index"] for t in tasks], [1, 2, 3])
        self.assertEqual(tasks[0]["identifier"], "#1")

        buckets = self.ok(i, "GET", board + "/buckets")
        doing = self.ok(i, "POST", board + "/buckets/%d" % buckets[1]["id"],
                        {"title": buckets[1]["title"], "limit": 1})
        self.assertEqual(doing["limit"], 1)
        extra = self.ok(i, "PUT", board + "/buckets", {"title": "Extra"})
        move = board + "/buckets/%d/tasks" % doing["id"]
        self.ok(i, "POST", move, {"task_id": tasks[0]["id"]})
        full = i.request("POST", move, {"task_id": tasks[1]["id"]})
        self.assertEqual((full.status, full.body["code"]), (412, 10004))
        # Moving a card out does not delete it.
        self.ok(i, "POST", board + "/buckets/%d/tasks" % extra["id"], {"task_id": tasks[0]["id"]})
        self.ok(i, "POST", move, {"task_id": tasks[1]["id"]})
        columns = self.ok(i, "GET", board + "/tasks")
        self.assertEqual({c["title"]: c["count"] for c in columns}[doing["title"]], 1)

        table = views["table"]
        listing = base + "/views/%d/tasks" % table["id"]
        self.ok(i, "POST", "/tasks/%d/position" % tasks[2]["id"],
                {"project_view_id": table["id"], "position": 1.5})
        ordered = self.ok(i, "GET", listing + "?sort_by=position&order_by=asc")
        self.assertEqual((ordered[0]["title"], ordered[0]["position"]), ("T2", 1.5))
        self.ok(i, "GET", listing + "?sort_by=index&order_by=desc")

        # Full view object: update a view filter without losing other fields.
        view = self.ok(i, "GET", board)
        view["filter"] = {"filter": "done = false"}
        self.assertEqual(self.ok(i, "POST", board, view)["filter"]["filter"], "done = false")

        saved = self.ok(i, "PUT", "/filters", {
            "title": "Open", "filters": {"filter": "done = false"}})
        pseudo = -saved["id"] - 1
        self.assertIn(pseudo, [p["id"] for p in self.ok(i, "GET", "/projects")])
        kanban = [v for v in self.ok(i, "GET", "/projects/%d/views" % pseudo)
                  if v["view_kind"] == "kanban"][0]
        fboard = "/projects/%d/views/%d" % (pseudo, kanban["id"])
        fbuckets = self.ok(i, "GET", fboard + "/buckets")
        self.ok(i, "POST", fboard + "/buckets/%d/tasks" % fbuckets[1]["id"],
                {"task_id": tasks[0]["id"]})
        self.ok(i, "GET", fboard + "/tasks")
        self.ok(i, "GET", "/filters/%d" % saved["id"])

        renamed = self.ok(i, "POST", base, {"title": "Alpha", "identifier": "ALP"})
        self.assertEqual(renamed["identifier"], "ALP")
        self.assertEqual(self.ok(i, "GET", "/tasks/%d" % tasks[0]["id"])["identifier"], "ALP-1")
        done = self.ok(i, "POST", "/tasks/%d" % tasks[0]["id"], {"title": "T0", "done": True})
        self.assertTrue(done["done"])
        i.request("GET", base + "/tasks/by-index/1")  # added in 2.4.0; recorded only

        settings = self.ok(i, "GET", "/user")["settings"]
        self.assertEqual(settings["timezone"], "Europe/Istanbul")
        settings["timezone"] = "America/New_York"
        self.ok(i, "POST", "/user/settings/general", settings)
        self.assertEqual(self.ok(i, "GET", "/user")["settings"]["timezone"], "America/New_York")

    def test_api_2_3_0(self):
        self.check_api("2.3.0")

    def test_api_2_4_0(self):
        self.check_api("2.4.0")


if __name__ == "__main__":
    unittest.main()
