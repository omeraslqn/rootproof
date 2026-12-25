"""Worlds about the list of a saved filter. Expected verdicts are deliberately not kept here."""

from core.types import ApiCall

from .common import (
    add_subtask, instant, list_page, listed, lists_exactly, lives_in, new_filter, new_project,
    new_task, set_timezone, subtasks, unknown, world,
)


def _page(refs):
    return (ApiCall("GET", list_page(refs)),)


def _filter_key(refs):
    return "filter[%d].filters" % refs["filter"]


# --- tasks without a date ---------------------------------------------------------------

THIS_YEAR = "due_date < 2027-01-01"
UNDATED = ("Clean the shed", "Sharpen the shears")


def _seed_garden(app):
    project = new_project(app, "Garden")
    new_task(app, project, "Order seeds", due_date="2026-12-20T12:00:00Z")
    new_task(app, project, "Prune the hedge", due_date="2027-02-10T12:00:00Z")
    for title in UNDATED:
        new_task(app, project, title)
    return {"project": project, **new_filter(app, "This year", THIS_YEAR)}


def _check_garden(app, refs, run):
    first = run("first", lambda: listed(app, refs), [])
    new = unknown("Job")
    new_task(app, refs["project"], new)
    new_task(app, refs["project"], unknown("Later"), due_date="2027-02-20T12:00:00Z")
    second = run("second", lambda: listed(app, refs), [])
    return (not set(UNDATED) <= set(first), second == sorted((*UNDATED, "Order seeds", new)),
            "Prune the hedge" not in first, "Order seeds" in first)


# --- an urgent task ---------------------------------------------------------------------

URGENT = "done = false && priority = 5"


def _seed_launch(app):
    project = new_project(app, "Launch")
    parent = new_task(app, project, "Prepare the stand", priority=2)
    child = new_task(app, project, "Print the banner", priority=5)
    new_task(app, project, "Book the van", priority=5)
    new_task(app, project, "Buy coffee", priority=1)
    add_subtask(app, parent, child)
    return {"project": project, "parent": parent, "child": child,
            **new_filter(app, "Do now", URGENT)}


def _check_launch(app, refs, run):
    shown = run("shown", lambda: listed(app, refs), [])
    below = run("subtasks", lambda: subtasks(app, refs["parent"]), [])
    return ("Print the banner" not in shown, shown == ["Book the van", "Print the banner"],
            below == [refs["child"]] and "Buy coffee" not in shown, "Book the van" in shown)


# --- a task for today -------------------------------------------------------------------

TODAY = "done = false && due_date >= now/d && due_date < now/d+1d"
HOME = "Europe/London"


def _seed_cafe(app):
    set_timezone(app, HOME)
    project = new_project(app, "Cafe")
    parent = new_task(app, project, "Close the week")
    child = new_task(app, project, "Count the till", due_date="2026-12-16T12:00:00Z")
    new_task(app, project, "Call the baker", due_date="2026-12-16T11:00:00Z")
    new_task(app, project, "Order milk", due_date="2026-12-17T12:00:00Z")
    new_task(app, project, "Fix the sign")
    add_subtask(app, parent, child)
    return {"project": project, "parent": parent, "child": child,
            **new_filter(app, "Today", TODAY)}


def _check_cafe(app, refs, run):
    first = run("first", lambda: listed(app, refs), [])
    below = run("subtasks", lambda: subtasks(app, refs["parent"]), [])
    late, sub = unknown("Late"), unknown("Early")
    new_task(app, refs["project"], late, due_date="2026-12-16T23:30:00Z")
    new_task(app, refs["project"], unknown("Tomorrow"), due_date="2026-12-17T00:30:00Z")
    new_task(app, refs["project"], unknown("Some day"))
    number = new_task(app, refs["project"], sub, due_date="2026-12-16T00:30:00Z")
    run("linked", lambda: add_subtask(app, refs["parent"], number), None)
    second = run("second", lambda: listed(app, refs), [])
    return ("Count the till" not in first,
            second == sorted(("Call the baker", "Count the till", late, sub)),
            below == [refs["child"]] and not {"Order milk", "Fix the sign", "Close the week"} & set(first),
            "Call the baker" in first and late in second)


WORLDS = [
    world("case-wmgo", "Tasks without a date are missing from This year.",
          ("This year should show what is due before January and everything without a date.",),
          _seed_garden, _check_garden, _page,
          lambda refs: {_filter_key(refs): lists_exactly(THIS_YEAR, undated=True)}),
    world("case-qhtc", "Print the banner is urgent, but Do now does not show it.", (),
          _seed_launch, _check_launch, _page,
          lambda refs: {_filter_key(refs): lists_exactly(URGENT, undated=False)}),
    world("case-dmfo", "Count the till is due today, but my Today filter does not show it.",
          ("I live in London.",), _seed_cafe, _check_cafe, _page,
          lambda refs: {_filter_key(refs): lists_exactly(TODAY, undated=False),
                        "user.settings.timezone": lives_in(HOME)},
          other_clocks=tuple(int(instant(t).timestamp()) for t in (
              "2026-12-16T08:00:00", "2026-12-16T21:00:00"))),
]
