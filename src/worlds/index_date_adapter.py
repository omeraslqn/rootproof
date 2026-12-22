"""`core.world.World` objects for the numbering world and the two date worlds.

The measurements live in `index_world` and `date_worlds`; this file only fits
them to the interface. Both date worlds share every function and every word the
customer says. No expected verdict is kept here.
"""

from datetime import datetime, timezone
from types import SimpleNamespace
from urllib.parse import urlencode

from core.types import ApiCall, ProbeResult
from core.world import World

from . import date_worlds as dates
from . import index_world as index
from .user_data import dump, is_content

VERSIONS = ("2.3.0", "2.4.0")
# 10:00 in New York, the same date in UTC, far from midnight in both.
CLOCK = int(datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc).timestamp())
SEED_CLOCK = CLOCK - 3600  # `seed` runs one hour earlier; same date


# --- shared ------------------------------------------------------------------

class _WithHeaders:
    """The interface promises only status and body; `index_world` also reads
    the paging header. Without it a table is read up to its first 50 rows."""

    def __init__(self, app):
        self._app = app

    def request(self, method, path, body=None):
        reply = self._app.request(method, path, body)
        return SimpleNamespace(status=reply.status, body=reply.body,
                               headers=getattr(reply, "headers", None) or {})


def _get(app, path):
    reply = app.request("GET", path)
    if reply.status != 200:
        raise RuntimeError("HTTP %s: %s" % (reply.status, reply.body))
    return reply.body


def _measure(details, name, check, missing):
    """Run one check. If a remedy removed what it looks for (HTTP 4xx), record
    that and return `missing`. Anything else is a fault and is raised."""
    try:
        details[name] = check()
        return details[name]
    except RuntimeError as error:
        if not str(error).startswith("HTTP 4"):
            raise
        details[name] = {"error": str(error)}
        return missing


# --- numbering ---------------------------------------------------------------

def _table_page(refs):
    return (ApiCall("GET", "/projects/%d/views/%d/tasks?%s" % (
        refs["project"], refs["table"], urlencode([
            ("sort_by[]", "index"), ("order_by[]", "desc"), ("filter", ""),
            ("filter_include_nulls", "false"), ("s", ""), ("filter_timezone", "UTC"),
            ("expand[]", "comment_count"), ("expand[]", "is_unread"), ("page", 1)]))),)


def _numbers_kept(app, refs):
    """Every original task is listed, always under its own number."""
    seen = {}
    for row in index.table_rows(app, refs["project"], refs["table"]):
        number = row["number"].lstrip("#").rpartition("-")[2]
        seen.setdefault(row["title"], set()).add(number)
    return all(seen.get(t) == {str(n)} for n, t in enumerate(index.TITLES, 1))


def _probe_index(app, refs):
    app, details = _WithHeaders(app), {}
    symptom = _measure(details, "symptom", lambda: index.check(app, refs), {"symptom": True})
    rule = _measure(details, "numbers_kept", lambda: _numbers_kept(app, refs), False)
    healthy = _measure(details, "healthy", lambda: index.healthy(app, refs), False)
    goal = _measure(details, "goal", lambda: index.goal(app, refs), False)  # adds a task
    return ProbeResult(symptom["symptom"], goal, rule, healthy, details)


def _index_recurs(app, refs):
    """Whether bare numbers come back while up to 60 tasks are added."""
    return index.durability(_WithHeaders(app), refs)["symptom_returned"]


# --- dates -------------------------------------------------------------------

def _seed_dates(world):
    def seed(app):
        refs = dates.seed(app, world, SEED_CLOCK)
        return {**refs, "page_timezone": dates.profile_timezone(app)}
    return seed


def _filter_page(refs):
    return (ApiCall("GET", "/projects/%d/views/%d/tasks?%s" % (
        refs["filter_project"], refs["list"], urlencode([
            ("sort_by[]", "position"), ("order_by[]", "asc"), ("filter", ""),
            ("filter_include_nulls", "false"), ("s", ""),
            ("filter_timezone", refs["page_timezone"]), ("expand[]", "subtasks"),
            ("expand[]", "comment_count"), ("expand[]", "is_unread"), ("page", 1)]))),)


def _filter_kept(app, refs):
    """Same filter text, and it still leaves out other days and undated tasks."""
    saved = _get(app, "/filters/%d" % refs["filter"])["filters"]["filter"]
    outside = {t for t, due in dates.TASKS.items() if not due or due[0] != 0}
    return saved == dates.FILTER and not outside & set(dates.listed(app, refs))


def _probe_dates(app, refs):
    details = {}
    symptom = _measure(details, "symptom", lambda: dates.check(app, refs), {"symptom": True})
    rule = _measure(details, "filter_kept", lambda: _filter_kept(app, refs), False)
    healthy = _measure(details, "healthy", lambda: dates.healthy(app, refs), False)
    goal = _measure(details, "goal", lambda: dates.goal(app, refs), {"exact": False})  # adds tasks
    return ProbeResult(symptom["symptom"], goal["exact"], rule, healthy, details)


def _date_world(case_id, world):
    return World(
        case_id=case_id, complaint="My task for today is not in the filter.",
        customer_facts=("I live in New York.",),
        installed_version=VERSIONS[0], available_versions=VERSIONS,
        seed=_seed_dates(world), login=lambda app: app.login(dates.USER, dates.PASSWORD),
        open_page=_filter_page, dump=dump, is_content=is_content, probe=_probe_dates,
        config=dates.config(world), clock_start=CLOCK)


WORLDS = {
    "index": World(
        case_id="case-wkdu", complaint="My tasks show up like #25.",
        customer_facts=("I expect the tasks in Warehouse refit to be listed as "
                        "WRF-1, WRF-2 and so on.",),
        installed_version=VERSIONS[0], available_versions=VERSIONS,
        seed=index.seed, login=lambda app: app.login(index.USER, index.PASSWORD),
        open_page=_table_page, dump=dump, is_content=is_content, probe=_probe_index,
        config=index.CONFIG, clock_start=CLOCK, recurs=_index_recurs),
    "date_a": _date_world("case-rbyo", "a"),
    "date_b": _date_world("case-nfgi", "b"),
}
