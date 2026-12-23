"""World: how tasks are numbered in a project's table view.

Plain functions over a running `vikunja_env.Instance`. `facts` is the dict
returned by `seed`; it holds ids and what the customer expects to see.
API level only: `rendered` repeats the web client's rule for the "#" column,
no browser is involved.
"""

from collections import Counter
from urllib.parse import urlencode

from . import user_data

USER, PASSWORD = "tester", "Synthetic-pass-1"
CONFIG = {"service.timezone": "UTC"}
PREFIX = "WRF"  # what the customer wants to see in front of the numbers

TITLES = [
    "Measure the loading bay", "Order shelving", "Label the aisles",
    "Move the packing desk", "Replace the dock lights", "Check fire exits",
    "Book the forklift service", "Paint floor lines", "Count spare pallets",
    "Update the floor plan", "Fix the side door", "Order safety signs",
    "Test the barcode scanner", "Clear the back room", "Install charging point",
    "Review the cleaning rota", "Renew the waste contract", "Sort returned goods",
    "Repair the conveyor", "Order packing tape", "Train the new starter",
    "Audit the first aid kits", "Archive old delivery notes",
    "Plan the stock take", "Set up the visitor desk",
]
OTHER_TITLES = ["Welcome call", "Collect documents", "Create the account",
                "Schedule the training", "Send the handbook", "First review"]


def _ok(response):
    if not 200 <= response.status < 300:
        raise RuntimeError("HTTP %s: %s" % (response.status, response.body))
    return response.body


def _view(app, project, kind):
    views = _ok(app.request("GET", "/projects/%d/views" % project))
    return next(v["id"] for v in views if v["view_kind"] == kind)


def seed(app):
    """One project without an identifier (25 tasks) and one with (6 tasks)."""
    app.register(USER, PASSWORD)
    main = _ok(app.request("PUT", "/projects", {"title": "Warehouse refit"}))["id"]
    other = _ok(app.request("PUT", "/projects", {
        "title": "Client onboarding", "identifier": "CLI"}))["id"]
    for project, titles in ((main, TITLES), (other, OTHER_TITLES)):
        for title in titles:
            _ok(app.request("PUT", "/projects/%d/tasks" % project, {"title": title}))
    return {"project": main, "table": _view(app, main, "table"),
            "other_project": other, "other_table": _view(app, other, "table"),
            "prefix": PREFIX}


def rendered(task):
    """Text of the "#" column, as the web client computes it."""
    index, identifier = task["index"], task["identifier"]
    return "#%d" % index if identifier in ("", "-%d" % index) else identifier


def table_rows(app, project, view):
    """All rows of the table, using the web client's default query."""
    rows, page, pages = [], 1, 1
    while page <= pages:
        query = urlencode([
            ("sort_by[]", "index"), ("order_by[]", "desc"), ("filter", ""),
            ("filter_include_nulls", "false"), ("s", ""), ("filter_timezone", "UTC"),
            ("expand[]", "comment_count"), ("expand[]", "is_unread"), ("page", page)])
        reply = app.request("GET", "/projects/%d/views/%d/tasks?%s" % (project, view, query))
        found = _ok(reply)
        rows += found
        headers = {k.lower(): v for k, v in reply.headers.items()}
        if len(found) >= 50 and "x-pagination-total-pages" not in headers:
            raise RuntimeError("the table may have more pages, but no page count was sent")
        pages = int(headers.get("x-pagination-total-pages", 1))
        page += 1
    return [{"id": t["id"], "number": rendered(t), "title": t["title"]} for t in rows]


def check(app, facts):
    """Symptom: at least one table row shows a bare "#<n>" instead of a
    prefixed number. Repeated rows are reported but are not the symptom."""
    rows = table_rows(app, facts["project"], facts["table"])
    bare = [r["number"] for r in rows if r["number"].startswith("#")]
    repeated = sorted(i for i, n in Counter(r["id"] for r in rows).items() if n > 1)
    return {"symptom": bool(bare), "rows": len(rows), "bare": bare,
            "repeated_task_ids": repeated}


def position_order(app, facts):
    """Task ids of the table view in stored position order."""
    return [t["id"] for t in _ok(app.request(
        "GET", "/projects/%d/views/%d/tasks?sort_by[]=position&order_by[]=asc&per_page=50"
        % (facts["project"], facts["table"])))]


def healthy(app, facts):
    """The other project lists each of its tasks once, prefixed, newest first."""
    rows = table_rows(app, facts["other_project"], facts["other_table"])
    return [(r["number"], r["title"]) for r in rows] == [
        ("CLI-%d" % (i + 1), t) for i, t in reversed(list(enumerate(OTHER_TITLES)))]


def goal(app, facts):
    """A task added now, and every other task, is listed exactly once with the
    prefix. Changes data: run it last."""
    new = _ok(app.request("PUT", "/projects/%d/tasks" % facts["project"],
                          {"title": "Confirm the opening date"}))
    rows = table_rows(app, facts["project"], facts["table"])
    expected = ["%s-%d" % (facts["prefix"], n) for n in range(new["index"], 0, -1)]
    return [r["number"] for r in rows] == expected


def durability(app, facts, limit=60):
    """Keep adding tasks until the symptom returns or `limit` tasks were added
    since the world was seeded. Changes data. A bare row is looked for after every task."""
    added = 0
    while added < limit:
        new = _ok(app.request("PUT", "/projects/%d/tasks" % facts["project"],
                              {"title": "Shelf check"}))
        added = new["index"] - len(TITLES)
        if check(app, facts)["symptom"]:
            return {"new_tasks": added, "symptom_returned": True}
    return {"new_tasks": added, "symptom_returned": False}


def state(app, facts):
    """All customer data and settings, to compare before and after a remedy."""
    return user_data.dump(app)


# --- candidate actions -------------------------------------------------------

def set_identifier(app, facts):
    path = "/projects/%d" % facts["project"]
    project = _ok(app.request("GET", path))
    _ok(app.request("POST", path, {**project, "identifier": facts["prefix"]}))


def _set_position(app, facts, position):
    # The task that is listed twice, or the newest one if none is.
    rows = table_rows(app, facts["project"], facts["table"])
    counts = Counter(r["id"] for r in rows)
    task = next((r["id"] for r in rows if counts[r["id"]] > 1), rows[0]["id"])
    _ok(app.request("POST", "/tasks/%d/position" % task, {
        "project_view_id": facts["table"], "position": position}))


def move_task(app, facts):
    """Give the task a new place in the table view, as dragging it does."""
    _set_position(app, facts, 1000.0)


def recalculate_positions(app, facts):
    """Position 0 makes the server renumber every position of the view."""
    _set_position(app, facts, 0)
