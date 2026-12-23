"""Offline tests with the fake toolbox. Every world here is invented; none of
them says how a real case behaves.

    PYTHONPATH=src:tools python3.12 -m unittest arms.test_k1
"""

import json
import re
import unittest
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from arms import k1
from core import (
    Action, ActionKind, ApiCall, ApiResponse, BudgetExceeded, Case, ExperimentResult, GateFeedback,
    Verdict,
)
from arm_support.case_files import load_cases
from arm_support.fake_toolbox import FakeToolbox



def make_case(complaint, page, facts=(), settings=None):
    return Case(
        case_id="x", complaint=complaint, installed_version="1.9.0",
        available_versions=("1.9.0", "1.10.0"), now="2031-05-05T18:00:00Z",
        customer_facts=tuple(facts), open_page=(ApiCall("GET", page),),
        state={}, server_settings=settings or {"service.timezone": "UTC"},
    )


def play(case, respond, **options):
    tools = FakeToolbox(case, respond=respond, **options)
    k1.run(case, tools, None)
    return tools


def has(actions, kind):
    return any(a.kind is kind for a in actions)


def parts(hypothesis):
    return set(hypothesis.remedy.components())


@dataclass(frozen=True)
class Reported(ExperimentResult):
    """The fields the real tools add to a result."""

    measurement_failed: bool = False
    charged: bool = True


class Flaky(FakeToolbox):
    """Loses measurements, which are charged, and gate answers, which are given
    back once; a second lost gate answer ends the run."""

    def __init__(self, *args, lost=(), gate_lost=0, **options):
        super().__init__(*args, **options)
        self.lost, self.gate_lost, self.asked, self.gate_asked = set(lost), gate_lost, 0, 0

    def _experiment(self, *args, **options):
        self.asked += 1
        if self.asked in self.lost:
            self._open()
            self.budget.spend_experiment()
            return Reported("e0", (), None, error="x", measurement_failed=True)
        return super()._experiment(*args, **options)

    def propose_verdict(self, proposal):
        self.gate_asked += 1
        if proposal.verdict.definite and self.gate_asked <= self.gate_lost:
            self._open()
            self.finished = self.gate_asked > 1
            left = self.budget.proposals_left
            return GateFeedback(False, ("MEASUREMENT",), ("Not measured.",), left)
        return super().propose_verdict(proposal)


def with_names(tools, failed=None, **names):
    """The gate's first rejection also carries these fields."""
    real = tools.propose_verdict

    def propose(proposal):
        reply = real(proposal)
        if reply.accepted:
            return reply
        return SimpleNamespace(accepted=False, failed=failed or reply.failed,
                               messages=reply.messages, proposals_left=reply.proposals_left,
                               **names)

    tools.propose_verdict = propose
    return tools


def upgraded(actions):
    return has(actions, ActionKind.VERSION)


def calls(actions):
    return [a.call for a in actions if a.call]


class Board:
    """A board whose column holds tasks the page does not show."""

    def __init__(self, bug_ignored_by=None, limit=2, restart_cures=False, enforced=True):
        self.bug_ignored_by, self.limit = bug_ignored_by, limit
        self.restart_cures, self.enforced = restart_cures, enforced
        self.moved = []

    def __call__(self, call, actions):
        if call.method == "GET":
            self.moved = []  # every page view starts a new check
        limit, hidden = self.limit, {91, 92}
        for c in calls(actions):
            if c.path.endswith("/buckets/31/tasks") or c.path.endswith("/buckets/33/tasks"):
                hidden.discard(c.body["task_id"])
            if c.path.endswith("/buckets/32"):
                limit = c.body["limit"]
        if self.bug_ignored_by and self.bug_ignored_by(actions):
            hidden = set()
        if self.restart_cures and (has(actions, ActionKind.RESTART) or upgraded(actions)):
            hidden = set()
        path = call.path.split("?")[0]
        todo = [{"id": i, "title": f"t{i}", "done": False} for i in range(1, 7)]
        if call.method == "POST" and path.endswith("/buckets/32/tasks"):
            if self.enforced or not upgraded(actions):
                if len(hidden) + len(self.moved) >= limit:
                    return ApiResponse(412, {"code": 10004})
            self.moved.append(call.body["task_id"])
            return ApiResponse(200, {})
        if call.method != "GET":
            return ApiResponse(200, {})
        filtered = "?" in call.path
        inside = [{"id": i, "title": "old", "done": True} for i in sorted(hidden)]
        columns = [
            {"id": 31, "title": "Backlog", "limit": 0, "tasks": todo},
            {"id": 32, "title": "Review", "limit": limit,
             **({} if filtered or not inside else {"tasks": inside})},
            {"id": 33, "title": "Finished", "limit": 0},
        ]
        if path == "/projects/7/views/70/tasks":
            return ApiResponse(200, columns)
        if path == "/projects/7/views/70/buckets":
            return ApiResponse(200, columns)
        if path == "/projects/7/views/70":
            return ApiResponse(200, {"id": 70, "default_bucket_id": 31, "done_bucket_id": 33})
        return ApiResponse(404, {})


BOARD = make_case("Review is empty but the limit is exceeded", "/projects/7/views/70/tasks?filter=x")


class LimitTest(unittest.TestCase):
    def test_hidden_finished_tasks_are_moved(self):
        tools = play(BOARD, Board())
        chosen = tools.accepted.chosen
        self.assertIs(tools.accepted.verdict, Verdict.MISCONFIGURATION)
        self.assertEqual({a.call.body["task_id"] for a in chosen.remedy.actions}, {91, 92})
        self.assertIs(tools.accepted.rival.implies, Verdict.SOFTWARE_BUG)

    def test_newer_version_cures(self):
        tools = play(BOARD, Board(bug_ignored_by=upgraded), changes=lambda a: [
            {"field": "task[91].bucket_id", "before": 32, "after": 33}])
        self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)
        self.assertIs(tools.accepted.rival.implies, Verdict.MISCONFIGURATION)
        self.assertTrue(any(has(e[1], ActionKind.RESTART) for e in tools.log
                            if e[0] == "try_version_or_restart"))

    def test_curing_rival_is_preferred(self):
        world = Board(bug_ignored_by=upgraded)
        tools = play(BOARD, world, changes=lambda a: [{"field": "x", "before": 1, "after": 2}])
        self.assertEqual(parts(tools.accepted.rival),
                         {"api:/projects/{id}/views/{id}/buckets/{id}/tasks"})

    def test_second_proposal_brings_another_rival(self):
        world = Board(bug_ignored_by=upgraded)
        tools = play(BOARD, world, rejections=[("RIVAL",)],
                     changes=lambda a: [{"field": "x", "before": 1, "after": 2}])
        rivals = [e[1].rival_id for e in tools.log if e[0] == "propose_verdict"]
        self.assertEqual(len(set(rivals)), 2)

    def test_unneeded_action_is_dropped(self):
        """Found by trying when no name is given, or by the named field."""
        for names in ((), ("task[91].bucket_id",)):
            with self.subTest(names):
                tools = with_names(FakeToolbox(BOARD, respond=Board(), rejections=[("MINIMAL",)]),
                                   unneeded_fields=names)
                k1.run(BOARD, tools, None)
                self.assertIs(tools.accepted.verdict, Verdict.MISCONFIGURATION)
                moved = [a.call.body["task_id"] for a in tools.accepted.chosen.remedy.actions]
                self.assertEqual(moved, [92])
                self.assertLessEqual(tools.budget.experiments, 10)

    def test_every_action_needed(self):
        tools = play(BOARD, Board(limit=1), rejections=[("MINIMAL",)])
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)
        self.assertLessEqual(tools.budget.experiments, 10)

    def test_needed_action_called_unneeded_is_not_proposed_again(self):
        world = Board(limit=1)  # one task left behind still fills the column
        tools = with_names(FakeToolbox(BOARD, respond=world, rejections=[("MINIMAL",)]),
                           unneeded_fields=("task[92].bucket_id",))
        k1.run(BOARD, tools, None)
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)

    def test_restart_cure_is_not_a_verdict(self):
        tools = play(BOARD, Board(restart_cures=True))
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)

    def test_unenforced_limit_is_no_cure(self):
        tools = play(BOARD, Board(enforced=False))
        self.assertIsNot(tools.accepted.verdict, Verdict.SOFTWARE_BUG)

    def test_raising_the_limit_is_never_the_remedy(self):
        world = Board()

        def respond(call, actions):
            if any(c.path.endswith(("/31/tasks", "/33/tasks")) for c in calls(actions)):
                actions = ()
            return world(call, actions)

        tools = play(BOARD, respond)
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)

    def test_no_symptom_no_verdict(self):
        tools = play(BOARD, Board(bug_ignored_by=lambda actions: True))
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)


def list_world(blank_until_upgrade):
    def respond(call, actions):
        prefix = ""
        for c in calls(actions):
            if c.path == "/projects/4":
                prefix = c.body["identifier"]
        path = call.path.split("?")[0]
        if path == "/projects/4":
            return ApiResponse(200, {"id": 4, "title": "Shop", "identifier": "", "position": 9})
        if path == "/projects/4/views/40/tasks":
            name = (lambda n: f"{prefix}-{n}") if prefix else (lambda n: f"#{n}")
            tasks = [{"id": n + 50, "index": n, "project_id": 4, "identifier": name(n),
                      "position": n * 10} for n in (8, 7, 6)]
            if blank_until_upgrade and not upgraded(actions):
                tasks.append({**tasks[0], "identifier": "", "position": 0})
            return ApiResponse(200, tasks)
        return ApiResponse(200 if call.method == "POST" else 404, {})
    return respond


LISTING = make_case("Tasks look like #8", "/projects/4/views/40/tasks?page=1",
                    ["They should read SHP-1, SHP-2."])


class IdentifierTest(unittest.TestCase):
    def test_missing_project_identifier(self):
        tools = play(LISTING, list_world(False))
        body = tools.accepted.chosen.remedy.actions[0].call.body
        self.assertIs(tools.accepted.verdict, Verdict.MISCONFIGURATION)
        self.assertEqual((body["identifier"], body["position"], body["title"]), ("SHP", 9, "Shop"))

    def test_blank_row_needs_the_version_too(self):
        tools = play(LISTING, list_world(True))
        self.assertIs(tools.accepted.verdict, Verdict.TWO_CAUSES)
        self.assertEqual(len(tools.accepted.chosen.remedy.components()), 2)

    def test_unneeded_field_is_restored(self):
        action = Action.api("POST", "/projects/4", {"identifier": "SHP", "title": "New"})
        changes = [{"field": "project[4].identifier", "before": "", "after": "SHP"},
                   {"field": "project[4].title", "before": "Shop", "after": "New"}]
        slim = k1.without_fields(action, "unneeded: project.title", changes)
        self.assertEqual(slim.call.body, {"identifier": "SHP", "title": "Shop"})
        self.assertIsNone(k1.without_fields(action, "project.title, project.identifier", changes))
        self.assertIs(k1.without_fields(action, "nothing", changes), action)

    def test_state_paths_without_slash_and_direct_bodies(self):
        case = replace(LISTING, state={"projects/4/views/40/tasks": []})
        self.assertIs(play(case, list_world(False)).accepted.verdict, Verdict.MISCONFIGURATION)

    def test_changed_field_named_by_the_gate_is_kept(self):
        def changes(actions):
            body = calls(actions)[0].body or {}
            old = {"field": "project[4].count", "before": 5, "after": 0}
            return [] if "count" in body else [old]

        tools = with_names(FakeToolbox(LISTING, respond=list_world(False), changes=changes,
                                       rejections=[("DATA",)]), changed_fields=("project.count",))
        k1.run(LISTING, tools, None)
        self.assertEqual(tools.accepted.chosen.remedy.actions[0].call.body["count"], 5)

    def test_side_effect_is_repaired(self):
        def changes(actions):
            body = calls(actions)[0].body or {}
            if "identifier" in body and "colour" not in body:
                return [{"field": "project[4].colour", "before": "red", "after": ""}]
            return []

        tools = play(LISTING, list_world(False), changes=changes)
        body = tools.accepted.chosen.remedy.actions[0].call.body
        self.assertEqual(body["colour"], "red")

    def test_data_rejection_is_repaired(self):
        def changes(actions):
            body = calls(actions)[0].body or {}
            old = {"field": "project[4].count", "before": 5, "after": 0}
            return [] if "count" in body else [old]

        case = LISTING
        tools = FakeToolbox(case, respond=list_world(False), changes=changes,
                            rejections=[("DATA",)])
        real = tools.propose_verdict

        def propose(proposal):
            reply = real(proposal)
            return type(reply)(reply.accepted, reply.failed,
                               tuple(m + " Changed: project.count" for m in reply.messages),
                               reply.proposals_left)

        tools.propose_verdict = propose
        k1.run(case, tools, None)
        self.assertEqual(tools.accepted.chosen.remedy.actions[0].call.body["count"], 5)

    def test_rejection_without_alternative_ends_as_not_proven(self):
        tools = play(LISTING, list_world(True), rejections=[("VERDICT",)])
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)


def due_world(user_zone, server_zone, honours):
    """`honours(actions)` names the zone source the server rounds days with."""
    def respond(call, actions):
        user, server = user_zone, server_zone
        text = "due_date >= now/d && due_date < now/d+1d"
        for action in actions:
            if action.call and action.call.path == "/user/settings/general":
                user = action.call.body["timezone"]
            if action.call and action.call.path == "/filters/3":
                text = action.call.body["filters"]["filter"]
            if action.kind is ActionKind.SERVER_SETTING:
                server = action.value
        path, _, query = call.path.partition("?")
        # 01:30 UTC on the next day is still "today" in Chicago.
        due = {11: "2031-05-05T15:00:00Z", 12: "2031-05-06T01:30:00Z", 13: "2031-05-06T20:00:00Z"}
        tasks = [{"id": i, "done": False, "due_date": d} for i, d in due.items()]
        if path == "/user":
            return ApiResponse(200, {"settings": {"timezone": user, "language": "en"}})
        if path == "/tasks":
            return ApiResponse(200, tasks if query.endswith("page=1") else [])
        if path == "/filters/3":
            return ApiResponse(200, {"id": 3, "title": "T", "filters": {"filter": text}})
        if path == "/projects/-4/views/44/tasks":
            asked = re.search(r"filter_timezone=([^&]*)", query)[1].replace("%2F", "/")
            source = honours(actions)
            name = {"page": asked, "server": server}.get(source, "UTC")
            now = datetime(2031, 5, 5, 18, tzinfo=timezone.utc).astimezone(ZoneInfo(name))
            low = now.replace(hour=0)
            high = low + timedelta(days=1)
            if fixed := re.findall(r"\d{4}-\S+Z", text):
                low, high = (datetime.fromisoformat(f) for f in fixed)
            return ApiResponse(200, [t for t in tasks
                                     if low <= datetime.fromisoformat(t["due_date"]) < high])
        return ApiResponse(200 if call.method == "POST" else 404, {})
    return respond


def due_case(zone):
    return make_case("A task due today is missing",
                     f"/projects/-4/views/44/tasks?filter_timezone={zone.replace('/', '%2F')}&page=1",
                     ["I live in Chicago."], {"service.timezone": zone})


def changed(actions):
    return [{"field": "filter[3].filters.filter", "before": "a", "after": "b"}]


class DueTest(unittest.TestCase):
    def test_defect_with_correct_zones(self):
        zone = "America/Chicago"
        world = due_world(zone, zone, lambda a: "page" if upgraded(a) else "utc")
        tools = play(due_case(zone), world, changes=changed)
        self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)
        self.assertIs(tools.accepted.rival.implies, Verdict.MISCONFIGURATION)

    def test_wrong_user_zone_and_defect(self):
        world = due_world("UTC", "UTC", lambda a: "page" if upgraded(a) else "utc")
        tools = play(due_case("UTC"), world)
        self.assertIs(tools.accepted.verdict, Verdict.TWO_CAUSES)
        self.assertLessEqual(tools.budget.experiments, 10)

    def test_wrong_user_zone_only(self):
        tools = play(due_case("UTC"), due_world("UTC", "UTC", lambda a: "page"))
        self.assertIs(tools.accepted.verdict, Verdict.MISCONFIGURATION)
        self.assertEqual(parts(tools.accepted.chosen), {"api:/user/settings/general"})

    def test_wrong_server_zone_only(self):
        tools = play(due_case("UTC"), due_world("UTC", "UTC", lambda a: "server"))
        self.assertIs(tools.accepted.verdict, Verdict.MISCONFIGURATION)
        self.assertEqual(parts(tools.accepted.chosen), {"server:service.timezone"})

    def test_rejection_moves_on_within_budget(self):
        world = due_world("UTC", "UTC", lambda a: "page" if upgraded(a) else "server")
        tools = play(due_case("UTC"), world, rejections=[("VERDICT",)])
        self.assertIsNotNone(tools.accepted)
        self.assertLessEqual(tools.budget.experiments, 10)

    def test_remedy_for_one_time_of_day_is_replaced(self):
        world = due_world("UTC", "UTC", lambda a: "page" if upgraded(a) else "server")
        tools = with_names(FakeToolbox(due_case("UTC"), respond=world,
                                       rejections=[("VERDICT",)]), failed=("OTHER_TIMES",))
        k1.run(tools.case, tools, None)
        first, second = [e[1] for e in tools.log if e[0] == "propose_verdict"]
        self.assertNotEqual(first.chosen, second.chosen)
        self.assertTrue(second.verdict.definite)

    def test_places(self):
        for text, expected in (("I live in New York.", "America/New_York"),
                               ("we are in Munich", "Europe/Berlin"),
                               ("Zone: Asia/Tokyo", "Asia/Tokyo"), ("no place", None)):
            self.assertEqual(k1.stated_zone(make_case("x", "/a", [text])), expected)


class ContractTest(unittest.TestCase):
    def test_single_lost_measurements_change_nothing(self):
        for lost in range(1, 7):
            with self.subTest(lost=lost):
                tools = Flaky(LISTING, respond=list_world(True), lost=[lost])
                k1.run(LISTING, tools, None)
                self.assertIs(tools.accepted.verdict, Verdict.TWO_CAUSES)

    def test_lasting_failures_end_without_verdict(self):
        for first in range(1, 5):
            with self.subTest(first=first):
                tools = Flaky(LISTING, respond=list_world(False), lost=range(first, 999))
                k1.run(LISTING, tools, None)
                self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)
                self.assertLess(tools.asked, 20)

    def test_unmeasured_version_is_no_evidence(self):
        tools = Flaky(LISTING, respond=list_world(True), lost=[2, 3, 4])
        k1.run(LISTING, tools, None)
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)

    def test_charged_failures_stay_within_the_budget(self):
        tools = Flaky(LISTING, respond=list_world(True), lost=[1, 3])
        k1.run(LISTING, tools, None)
        self.assertIs(tools.accepted.verdict, Verdict.TWO_CAUSES)
        self.assertEqual(tools.budget.experiments, 6 + 2)  # six needed, two charged

    def test_gate_without_measurement(self):
        tools = Flaky(LISTING, respond=list_world(False), gate_lost=1)
        k1.run(LISTING, tools, None)
        self.assertIs(tools.accepted.verdict, Verdict.MISCONFIGURATION)
        tools = Flaky(LISTING, respond=list_world(False), gate_lost=99)
        k1.run(LISTING, tools, None)
        self.assertIsNone(tools.accepted)
        self.assertLessEqual(tools.gate_asked, 3)

    def test_derived_values_are_neither_side_effects_nor_sent(self):
        def changes(actions):
            return [{"field": "project[4].shown", "before": ["#8"], "after": ["SHP-8"]},
                    {"field": "view[40].cards", "before": 4, "after": 3}]

        for rejections in ((), [("DATA",)]):
            tools = play(LISTING, list_world(False), changes=changes, rejections=rejections)
            for entry in tools.log:
                if entry[0] == "try_actions":
                    self.assertFalse({"shown", "cards"} & set(calls(entry[1])[0].body))
            expected = Verdict.NOT_PROVEN if rejections else Verdict.MISCONFIGURATION
            self.assertIs(tools.accepted.verdict, expected)

    def test_neutral_ids(self):
        tools = play(LISTING, list_world(True))
        for hypothesis in tools.ledger.hypotheses:
            self.assertRegex(hypothesis, r"^h[0-9]+$")

    def test_unknown_complaint(self):
        tools = play(make_case("The logo is ugly", "/projects"), lambda c, a: ApiResponse(404, {}))
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)
        self.assertEqual(tools.budget.experiments, 0)

    def test_inert_copies_of_the_given_cases(self):
        """On copies where nothing has any effect the arm stays within its
        budget, never repeats a broken request and never claims a verdict."""
        for case in load_cases():
            with self.subTest(case.case_id):
                def respond(call, actions, case=case):
                    if call.method != "GET":
                        full = call.path.endswith("/tasks") and "/buckets/" in call.path
                        return ApiResponse(412 if full else 200, {})
                    path = call.path.split("?")[0]
                    body = k1.unwrap(case.state.get(path))
                    if "done%20%3D%20false" in call.path:
                        body = [{**b, "tasks": [t for t in b.get("tasks") or []
                                                if not t["done"]]} for b in body]
                    return ApiResponse(404 if body is None else 200, body)

                tools = play(case, respond)
                self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)
                self.assertGreater(tools.budget.experiments, 2)
                self.assertLessEqual(tools.budget.experiments, 10)

    def test_empty_budget_is_no_crash(self):
        class Empty(FakeToolbox):
            def check_symptom(self, *args, **kwargs):
                raise BudgetExceeded("none")

        k1.run(BOARD, Empty(BOARD, respond=Board()), None)

    def test_no_literal_from_a_case(self):
        source = Path(k1.__file__).read_text(encoding="utf-8")
        for case in load_cases():
            texts = {case.case_id, case.complaint, *case.customer_facts}
            for body in case.state.values():
                text = json.dumps(k1.unwrap(body))
                texts |= {t for t in re.findall(r'"title": "([^"]+ [^"]+)"', text)}
            for text in texts:
                self.assertNotIn(text, source)


if __name__ == "__main__":
    unittest.main()
