"""One installation built from a `Setup`. Everything but the seeding, that is the
complaint, the measurements, the facts and the clock, comes from the frozen column-limit
worlds. The same tasks are made in the same order for both causes.

bug      The customer works on the board of a saved filter. There, version 2.3.0 compares
         the limit with the number of columns of the board, not with the tasks in the
         column (measured: runs/trap/set1/threshold.txt).
setting  The customer opens a project board with a filter that hides finished tasks. The
         board has no done column, so the finished tasks still fill the column, unseen.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any
from urllib.parse import quote

from core.world import World
from worlds import limit_worlds as limits

from .setup import Setup

CASE_ID = "case-trap"  # the same for both causes
# Five columns with the usual three: below that the fault does not show at the limits 4 and 5.
MORE_COLUMNS = ("Waiting", "Review")


def make_world(setup: Setup) -> World:
    return replace(limits.WORLDS["a"], case_id=CASE_ID, seed=lambda app: _seed(app, setup))


def sealed(world: World) -> World:
    """The same world without its seeding function, the only part that knows the choice."""
    return replace(world, seed=_already_built)


def _already_built(app: Any) -> Any:
    raise RuntimeError("the installation is already built")


def _all_columns(app: Any, board: str) -> dict[str, Any]:
    for title in MORE_COLUMNS:
        limits.call(app, "PUT", board + "/buckets", {"title": title})
    return limits._columns(app, board)


def _seed(app: Any, setup: Setup) -> dict[str, Any]:
    call = limits.call
    app.register(limits.USER, limits.PASSWORD)
    healthy = limits._seed_healthy(app)
    project = call(app, "PUT", "/projects", {"title": "Website"})["id"]
    view = limits._kanban(app, project)
    board = limits._board(project, view["id"])
    columns = _all_columns(app, board)
    call(app, "POST", board, {**view, "done_bucket_id": 0})  # finished tasks stay in place
    tasks = [limits._task(app, project, title, priority=4) for title in setup.tasks]
    finished, cards = tasks[:setup.limit], tasks[setup.limit:]
    call(app, "PUT", f"/tasks/{cards[0]}/comments", {"comment": "First text is in the shared folder."})
    place = columns["Doing" if setup.cause == "setting" else "Done"]["id"]
    for card in finished:
        limits._place(app, board, place, card)
        task = call(app, "GET", f"/tasks/{card}")
        call(app, "POST", f"/tasks/{card}", {**task, "done": True})
    query = "?filter=" + quote("done = false")
    if setup.cause == "bug":
        saved = call(app, "PUT", "/filters", {
            "title": "Top priorities", "filters": {"filter": "priority >= 3"}})["id"]
        project, query = -saved - 1, ""
        view = limits._kanban(app, project)
        board = limits._board(project, view["id"])
        columns = _all_columns(app, board)
        for card in finished:
            limits._place(app, board, columns["Done"]["id"], card)
    limits._set_limit(app, board, columns["Doing"]["id"], setup.limit)
    refs = {"project": project, "view": view["id"], "board": board, "query": query,
            "column": columns["Doing"]["id"], "other_column": columns["Done"]["id"],
            "limit": setup.limit, "cards": cards, "healthy": healthy}
    return {**refs, "rule": limits.rule_settings(app, refs)}
