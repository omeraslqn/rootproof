"""Worlds about cards on a board. Expected verdicts are deliberately not kept here."""

import time

from core.types import ApiCall

from .common import (
    WEEK, board_of, call, column_of, columns, finish, instant, new_filter, new_project, new_task,
    place, unknown, world,
)


def _page(refs):
    return (ApiCall("GET", refs["board"] + "/tasks"),)


def _setting(refs, name):
    return "project[%d].view[%d].%s" % (refs["project"], refs["view"], name)


# --- a weekly card and the column it comes back in ---------------------------------

def _seed_weekly(mode):
    """mode: the default column of the board; "none", "first" or "waiting"."""
    def seed(app):
        project = new_project(app, "Household")
        place_of = board_of(app, project)
        board = place_of["board"]
        for title in ("Routine", "Waiting"):
            call(app, "PUT", board + "/buckets", {"title": title})
        cols = columns(app, board)
        weekly = new_task(app, project, "Water the plants", due_date="2026-12-16T12:00:00Z",
                          repeat_after=WEEK)
        once = new_task(app, project, "Fix the tap")
        new_task(app, project, "Buy light bulbs")
        home = cols["To-Do"] if mode == "waiting" else cols["Routine"]
        place(app, board, home, weekly)
        view = call(app, "GET", board)
        if mode == "first":  # as the application creates every board
            assert view["default_bucket_id"] == cols["To-Do"]
        else:
            call(app, "POST", board, {
                **view, "default_bucket_id": cols["Waiting"] if mode == "waiting" else 0})
        return {"project": project, **place_of, "weekly": weekly, "once": once, "home": home,
                "inbox": cols["To-Do"], "done": cols["Done"], "cols": cols}
    return seed


def _check_weekly(app, refs, run):
    board = refs["board"]

    def tick():
        before = column_of(app, board, refs["weekly"])
        task = finish(app, refs["weekly"])
        after = column_of(app, board, refs["weekly"])
        return {"symptom": after != refs["home"], "before": before, "after": after,
                "again": not task["done"] and task["repeat_after"] == WEEK
                and instant(task["due_date"]) == instant("2026-12-23T12:00:00")}

    def arrives():
        return column_of(app, board, new_task(app, refs["project"], unknown("Chore"))) == refs["inbox"]

    def one_off():
        return finish(app, refs["once"])["done"] and column_of(app, board, refs["once"]) == refs["done"]

    weekly = run("weekly", tick, {"symptom": True, "again": False})
    new = run("new_task", arrives, False)
    return (weekly["symptom"], not weekly["symptom"] and new, weekly["again"],
            run("one_off", one_off, False))


def _weekly_facts(refs):
    """New tasks arrive in To-Do. Without a default column (0) they go to the first
    one, which is To-Do."""
    return {_setting(refs, "default_bucket_id"): lambda v: v in (0, refs["inbox"])}


def _weekly_world(case_id, mode, home):
    return world(
        case_id, "When I tick off my weekly task, it ends up in the wrong column.",
        ("My weekly task is Water the plants. It belongs in the %s column." % home,
         "New tasks should arrive in To-Do."),
        _seed_weekly(mode), _check_weekly, _page, _weekly_facts)


# --- finished orders ---------------------------------------------------------------

def _seed_orders(app):
    project = new_project(app, "Orders")
    place_of = board_of(app, project)
    call(app, "PUT", place_of["board"] + "/buckets", {"title": "Shipped"})
    cols = columns(app, place_of["board"])
    cards = [new_task(app, project, "Order %d" % n) for n in (118, 119, 120, 121)]
    place(app, place_of["board"], cols["Shipped"], cards[0])
    other = new_project(app, "Suppliers")
    other_board = board_of(app, other)["board"]
    return {"project": project, **place_of, "cols": cols, "cards": cards, "oboard": other_board,
            "ocols": columns(app, other_board), "ocard": new_task(app, other, "Ask for a quote")}


def _check_orders(app, refs, run):
    def drag(board, column, card):
        place(app, board, column, card)
        return {"done": call(app, "GET", "/tasks/%d" % card)["done"],
                "there": column_of(app, board, card) == column}

    cols, cards = refs["cols"], refs["cards"]
    gone = {"done": None, "there": False}
    shipped = run("shipped", lambda: drag(refs["board"], cols["Shipped"], cards[1]), gone)
    doing = run("doing", lambda: drag(refs["board"], cols["Doing"], cards[2]), gone)
    other = run("other_board", lambda: drag(refs["oboard"], refs["ocols"]["Done"], refs["ocard"]), gone)
    return (not shipped["done"], bool(shipped["done"]) and shipped["there"],
            doing["done"] is False and doing["there"], bool(other["done"]) and other["there"])


def _orders_facts(refs):
    """A card in Shipped is finished work."""
    return {_setting(refs, "done_bucket_id"): lambda v: v == refs["cols"]["Shipped"]}


# --- a board over several projects ---------------------------------------------------

def _seed_overview(app):
    project = new_project(app, "Website")
    own = board_of(app, project)["board"]
    cards = [new_task(app, project, t, priority=3) for t in ("Write the intro", "Pick a photo")]
    saved = new_filter(app, "All work", "priority >= 3")
    place_of = board_of(app, saved["owner"])
    board = place_of["board"]
    cols = columns(app, board)
    call(app, "POST", board, {**call(app, "GET", board), "done_bucket_id": cols["Done"],
                              "default_bucket_id": cols["To-Do"]})
    place(app, board, cols["Doing"], cards[0])
    return {"project": project, "own": own, "ocols": columns(app, own), "ids": cards,
            "filter": saved["filter"], "owner": saved["owner"], **place_of, "cols": cols}


def _check_overview(app, refs, run):
    board, cols = refs["board"], refs["cols"]
    card = new_task(app, refs["project"], unknown("Card"), priority=3)

    def settled(wanted):
        """The server moves cards in the background: wait up to 3 s for this column."""
        for _ in range(30):
            title = column_of(app, board, card, "title")
            if title == wanted:
                break
            time.sleep(0.1)
        return title

    def tick():
        first = settled("To-Do")
        place(app, board, cols["Doing"], card)
        middle = settled("Doing")
        done = finish(app, card)["done"]
        end = settled("Done")
        return {"symptom": end != "Done", "first": first, "middle": middle, "end": end,
                "goal": end == "Done" and done and (first, middle) == ("To-Do", "Doing")}

    def dragged():
        own = column_of(app, refs["own"], card) == refs["ocols"]["Done"]
        place(app, board, cols["Done"], refs["ids"][1])
        return own and call(app, "GET", "/tasks/%d" % refs["ids"][1])["done"]

    ticked = run("ticked", tick, {"symptom": True, "goal": False})
    kept = run("card_kept", lambda: column_of(app, board, refs["ids"][0], "title") == "Doing", False)
    return ticked["symptom"], ticked["goal"], kept, run("dragged", dragged, False)


def _overview_facts(refs):
    """On that board too, finished cards belong in Done and new cards in To-Do."""
    view = "project[%d].view[%d]." % (refs["owner"], refs["view"])
    return {view + "done_bucket_id": lambda v: v == refs["cols"]["Done"],
            view + "default_bucket_id": lambda v: v in (0, refs["cols"]["To-Do"])}


WORLDS = [
    _weekly_world("case-hudp", "none", "Routine"),
    _weekly_world("case-lmek", "first", "Routine"),
    _weekly_world("case-ysoa", "waiting", "To-Do"),
    world("case-cgia", "I drag cards to Shipped, but they still count as open.",
          ("In my Orders project a card in Shipped is finished work.",),
          _seed_orders, _check_orders, _page, _orders_facts),
    world("case-abzg", "I tick a task off in Website, but on my All work board it stays in Doing.",
          ("Finished cards should move to Done on that board too. New cards should arrive in To-Do.",),
          _seed_overview, _check_overview, _page, _overview_facts),
]
