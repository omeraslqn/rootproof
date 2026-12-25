"""Worlds about one repeating task. Expected verdicts are deliberately not kept here."""

from core.types import ApiCall

from .common import (
    WEEK, call, finish, instant, lives_in, new_project, new_task, set_timezone, world,
)

HOME = "America/New_York"


# --- a monthly task ------------------------------------------------------------------

def _seed_monthly(app):
    set_timezone(app, HOME)
    project = new_project(app, "Accounts")
    due = instant("2027-01-31T09:00:00", HOME).isoformat()
    return {"project": project, "due": due,
            "monthly": new_task(app, project, "Pay the rent", due_date=due, repeat_mode=1),
            "daily": new_task(app, project, "Check the mail", due_date=due, repeat_after=86400)}


def _check_monthly(app, refs, run):
    def ticked(task, wanted):
        """Tick it off; is it open again, due at this time in New York?"""
        after = finish(app, task)
        got = instant(after["due_date"])
        return {"ok": got == instant(wanted, HOME), "due": got.isoformat(),
                "repeats": not after["done"] and after["repeat_mode"] == 1}

    def another():
        """A month end that is no problem for anybody must stay right: a server
        time zone can fit one date by chance and spoil others."""
        due = instant("2027-04-30T14:00:00", HOME).isoformat()
        task = new_task(app, refs["project"], "Monthly check", due_date=due, repeat_mode=1)
        return ticked(task, "2027-05-30T14:00:00")["ok"]

    def next_day():
        after = finish(app, refs["daily"])
        passed = instant(after["due_date"]) - instant(refs["due"])
        return passed.total_seconds() == 86400 and not after["done"]

    rent = run("rent", lambda: ticked(refs["monthly"], "2027-02-28T09:00:00"),
               {"ok": False, "repeats": False})
    daily = run("daily", next_day, False)
    return not rent["ok"], rent["ok"], rent["repeats"], run("another", another, False) and daily


# --- a weekly checklist -----------------------------------------------------------------

def _boxes(ticked):
    item = ('<li data-checked="%s" data-type="taskItem"><label><input type="checkbox"%s><span></span>'
            '</label><div><p>%s</p></div></li>')
    return '<p>Every week:</p><ul data-type="taskList">%s</ul>' % "".join(
        item % (str(ticked).lower(), ' checked="checked"' if ticked else "", text)
        for text in ("Till", "Windows", "Alarm"))


def _seed_checklist(app):
    project = new_project(app, "Shop")
    return {"project": project,
            "weekly": new_task(app, project, "Closing round", description=_boxes(True),
                               due_date="2026-12-16T12:00:00Z", repeat_after=WEEK),
            "once": new_task(app, project, "Stock check", description=_boxes(True))}


def _check_checklist(app, refs, run):
    def tick():
        task = finish(app, refs["weekly"])
        text = task["description"]
        return {"symptom": 'data-checked="true"' in text or 'checked="checked"' in text,
                "fresh": text == _boxes(False), "description": text,
                "again": not task["done"] and task["repeat_after"] == WEEK
                and instant(task["due_date"]) == instant("2026-12-23T12:00:00")}

    def one_off():
        task = finish(app, refs["once"])
        return task["done"] and task["description"] == _boxes(True)

    weekly = run("weekly", tick, {"symptom": True, "fresh": False, "again": False})
    return weekly["symptom"], weekly["fresh"], weekly["again"], run("one_off", one_off, False)


def _page(name):
    return lambda refs: (ApiCall("GET", "/tasks/%d" % refs[name]),)


WORLDS = [
    # Nothing is known about where the server is, so there is no fact about its zone.
    world("case-jfwk", "My month-end task skipped February.",
          ("I live in New York.", "The task is Pay the rent, due on the last day of the month."),
          _seed_monthly, _check_monthly, _page("monthly"),
          lambda refs: {"user.settings.timezone": lives_in(HOME)},
          clock=int(instant("2027-01-31T15:00:00").timestamp())),
    # No setting has to do with what this customer says, so no fact is stated.
    world("case-tzwb", "My weekly checklist comes back with all the boxes already ticked.",
          ("The task is Closing round. I tick the task off every week.",),
          _seed_checklist, _check_checklist, _page("weekly"), lambda refs: {}),
]
