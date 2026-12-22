"""Worlds: a saved "due today" filter for a customer who lives in New York.

Both worlds share data, filter and complaint; they differ only in the server
and profile time zones. Plain functions over a running `vikunja_env.Instance`.
API level only, no browser.
"""

from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from . import user_data

USER, PASSWORD = "tester", "Synthetic-pass-1"
HOME = "America/New_York"  # where the customer lives, in both worlds
FILTER = "due_date >= now/d && due_date < now/d+1d"
WORLDS = {
    "a": {"server": HOME, "profile": HOME},
    "b": {"server": "UTC", "profile": "UTC"},
}
MISSING = "Call the venue"
# title -> (days from today, local time); None = no due date
TASKS = {
    "Send the invoice": (0, time(9)),
    "Pick up the badges": (0, time(12)),
    MISSING: (0, time(20)),
    "Print the agenda": (-1, time(12)),
    "Order lunch": (1, time(12)),
    "Book the train": (3, time(15)),
    "Tidy the shared folder": None,
}
# Added only by `goal`, close to both ends of the customer's day.
EDGE_TASKS = {
    "Lock the storage room": (0, time(23, 30)),
    "Start the backup": (0, time(0, 30)),
    "Return the projector": (-1, time(20)),
    "Open the front desk": (1, time(0, 30)),
}


def _ok(response):
    if not 200 <= response.status < 300:
        raise RuntimeError("HTTP %s: %s" % (response.status, response.body))
    return response.body


def config(world):
    return {"service.timezone": WORLDS[world]["server"]}


def valid_at(unix_seconds):
    """The worlds only make sense while New York and UTC share a date."""
    moment = datetime.fromtimestamp(unix_seconds, timezone.utc)
    return moment.date() == moment.astimezone(ZoneInfo(HOME)).date()


def _create(app, facts, tasks):
    today = datetime.fromisoformat(facts["today"]).date()
    for title, due in tasks.items():
        body = {"title": title}
        if due:
            local = datetime.combine(today + timedelta(days=due[0]), due[1], ZoneInfo(HOME))
            body["due_date"] = local.isoformat()
        _ok(app.request("PUT", "/projects/%d/tasks" % facts["project"], body))


def seed(app, world, now):
    """`now` is the server's clock in unix seconds."""
    app.register(USER, PASSWORD)
    if profile_timezone(app) != WORLDS[world]["profile"]:
        set_profile_timezone(app, WORLDS[world]["profile"])
    facts = {"today": datetime.fromtimestamp(now, ZoneInfo(HOME)).date().isoformat()}
    facts["project"] = _ok(app.request("PUT", "/projects", {"title": "Spring event"}))["id"]
    _create(app, facts, TASKS)
    saved = _ok(app.request("PUT", "/filters", {
        "title": "Due today", "filters": {"filter": FILTER}}))
    facts["filter"] = saved["id"]
    facts["filter_project"] = -saved["id"] - 1
    views = _ok(app.request("GET", "/projects/%d/views" % facts["filter_project"]))
    facts["list"] = next(v["id"] for v in views if v["view_kind"] == "list")
    return facts


def listed(app, facts):
    """Titles in the saved filter's list, queried like the web client does."""
    query = urlencode([
        ("sort_by[]", "position"), ("order_by[]", "asc"), ("filter", ""),
        ("filter_include_nulls", "false"), ("s", ""),
        ("filter_timezone", profile_timezone(app)), ("expand[]", "subtasks"), ("page", 1)])
    return sorted(t["title"] for t in _ok(app.request(
        "GET", "/projects/%d/views/%d/tasks?%s" % (facts["filter_project"], facts["list"], query))))


def check(app, facts):
    """Symptom: the task due today at 20:00 New York time is not listed."""
    titles = listed(app, facts)
    return {"symptom": MISSING not in titles, "listed": titles}


def healthy(app, facts):
    """Midday tasks of today are in; other days and undated tasks are out."""
    titles = set(listed(app, facts)) - {MISSING}
    return titles == {t for t, due in TASKS.items() if due and due[0] == 0} - {MISSING}


def goal(app, facts):
    """The list is exactly the customer's local day, also near midnight.
    Changes data: run it last."""
    _create(app, facts, EDGE_TASKS)
    expected = {t for t, due in {**TASKS, **EDGE_TASKS}.items() if due and due[0] == 0}
    titles = set(listed(app, facts))
    return {"exact": titles == expected, "missing": sorted(expected - titles),
            "extra": sorted(titles - expected)}


def state(app, facts):
    """All customer data and settings, to compare before and after a remedy."""
    return user_data.dump(app)


def profile_timezone(app):
    return _ok(app.request("GET", "/user"))["settings"]["timezone"]


# --- candidate actions -------------------------------------------------------

def set_profile_timezone(app, name):
    settings = _ok(app.request("GET", "/user"))["settings"]
    _ok(app.request("POST", "/user/settings/general", {**settings, "timezone": name}))


def set_server_timezone(app, name):
    app.stop()
    app.config["service.timezone"] = name
    app.start()
