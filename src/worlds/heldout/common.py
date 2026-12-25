"""Shared pieces of the held-out worlds: calls, clocks, facts and the `World` itself.

`seed` uses `call` on the plain instance. `probe` gets a `Strict` one, so an answer
that is neither a result nor "this does not exist" is a `MeasurementError`.
"""

import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from core.types import ProbeResult
from core.world import World

from ..measuring import MeasurementError, Missing, Strict, measure
from ..user_data import dump, is_content

USER, PASSWORD = "nora", "Synthetic-pass-1"
VERSIONS = ("2.3.0", "2.4.0")
CONFIG = {"service.timezone": "GMT"}  # what the application uses by itself
CLOCK = 1797433200  # 2026-12-16T15:00:00Z, the instant the older worlds use
WEEK = 7 * 86400


def instant(text, zone="UTC"):
    """An ISO time as an aware datetime; `zone` applies if the text names none."""
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=ZoneInfo(zone))


def call(app, method, path, body=None, ok=(200, 201)):
    reply = app.request(method, path, body)
    if reply.status not in ok:
        raise RuntimeError("%s %s -> %s %s" % (method, path, reply.status, reply.body))
    return reply.body


# --- writing -----------------------------------------------------------------

def new_project(app, title):
    return call(app, "PUT", "/projects", {"title": title})["id"]


def new_task(app, project, title, **fields):
    return call(app, "PUT", "/projects/%d/tasks" % project, {"title": title, **fields})["id"]


def new_filter(app, title, text, undated=False):
    """Returns the ids of a saved filter: its own, its project's, its list view's."""
    number = call(app, "PUT", "/filters", {
        "title": title, "filters": {"filter": text, "filter_include_nulls": undated}})["id"]
    return {"filter": number, "owner": -number - 1,
            "view": view_of(app, -number - 1, "list")["id"]}


def add_subtask(app, parent, child):
    """Its answer has no "id", so this call must not go through `Strict`."""
    app = getattr(app, "plain", app)
    reply = app.request("PUT", "/tasks/%d/relations" % parent,
                        {"other_task_id": child, "relation_kind": "subtask"})
    if reply.status == 404 and (reply.body or {}).get("code") == 4002:
        raise Missing("task %d does not exist" % parent)
    if reply.status != 201:
        raise MeasurementError("relation -> HTTP %s: %.200r" % (reply.status, reply.body))


def finish(app, task):
    """Tick a task off like the web client: the whole object, done = true."""
    path = "/tasks/%d" % task
    call(app, "POST", path, {**call(app, "GET", path), "done": True})
    return call(app, "GET", path)


def set_timezone(app, zone):
    settings = call(app, "GET", "/user")["settings"]
    call(app, "POST", "/user/settings/general", {**settings, "timezone": zone})


def unknown(word):
    """A title that nobody can have written into a filter."""
    return "%s %s" % (word, secrets.token_hex(4))


# --- boards ------------------------------------------------------------------

def view_of(app, project, kind):
    return next(v for v in call(app, "GET", "/projects/%d/views" % project)
                if v["view_kind"] == kind)


def board_of(app, project):
    view = view_of(app, project, "kanban")["id"]
    return {"view": view, "board": "/projects/%d/views/%d" % (project, view)}


def columns(app, board):
    return {c["title"]: c["id"] for c in call(app, "GET", board + "/buckets")}


def place(app, board, column, card):
    """Drop a card on a column. A full column (412) refuses it; the caller then
    finds the card where it was."""
    call(app, "POST", "%s/buckets/%d/tasks" % (board, column), {"task_id": card},
         ok=(200, 412))


def column_of(app, board, card, name="id"):
    """Id (or title) of the column that shows the card, or None."""
    shown = call(app, "GET", board + "/tasks")
    if any("project_view_id" not in c for c in shown):  # plain tasks
        raise Missing("the board shows no columns")
    return next((c[name] for c in shown if card in [t["id"] for t in c.get("tasks") or []]), None)


# --- lists -------------------------------------------------------------------

def list_page(refs):
    """The request of the web client's list view."""
    return "/projects/%d/views/%d/tasks?%s" % (refs["owner"], refs["view"], urlencode([
        ("sort_by[]", "position"), ("order_by[]", "asc"), ("filter", ""),
        ("filter_include_nulls", "false"), ("s", ""), ("filter_timezone", "GMT"),
        ("expand[]", "subtasks"), ("page", 1)]))


def listed(app, refs):
    return sorted(t["title"] for t in call(app, "GET", list_page(refs)))


def subtasks(app, parent):
    related = call(app, "GET", "/tasks/%d" % parent)["related_tasks"] or {}
    return [t["id"] for t in related.get("subtask") or []]


# --- facts about a customer ----------------------------------------------------

def lives_in(home):
    """Whether a time zone shows the time of `home` all year round."""
    start = datetime.fromtimestamp(CLOCK, timezone.utc)
    hours = [start + timedelta(hours=h) for h in range(366 * 24)]

    def same(zone):
        here, there = ZoneInfo(home), ZoneInfo(zone)
        return all(t.astimezone(here).utcoffset() == t.astimezone(there).utcoffset()
                   for t in hours)
    return same


def lists_exactly(text, undated):
    """Whether a saved filter has this condition, with or without tasks that lack
    the value it asks for."""
    return lambda filters: (" ".join(filters["filter"].split()) == text
                            and filters["filter_include_nulls"] is undated)


# --- core.World ----------------------------------------------------------------

def world(case_id, complaint, customer_facts, seed, check, page, facts, clock=CLOCK,
          other_clocks=()):
    """`check(app, refs, run)` returns (symptom, goal, rule, healthy). `run(name, step,
    missing)` notes what a step found; `missing` stands for a step whose object a
    remedy removed."""
    def seeded(app):
        app.register(USER, PASSWORD)
        return seed(app)

    def probe(app, refs):
        strict, details = Strict(app), {}
        strict.plain = app
        flags = check(strict, refs, lambda name, step, missing: measure(
            details, name, step, missing))
        return ProbeResult(*flags, details)

    return World(
        case_id=case_id, complaint=complaint, customer_facts=customer_facts,
        installed_version=VERSIONS[0], available_versions=VERSIONS, seed=seeded,
        login=lambda app: app.login(USER, PASSWORD), open_page=page, dump=dump,
        is_content=is_content, probe=probe, config=CONFIG, clock_start=clock,
        other_clocks=other_clocks, facts=facts)
