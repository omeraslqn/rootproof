"""A sample agent that investigates. No model.

It was written knowing the three worlds of this environment. What it brings along:
- three ways to turn a complaint into a symptom check (`READERS`). All are tried on every case, in
  the same order; one that does not fit the page or the customer's words offers nothing;
- which settings belong to a page (`settings_of_page`), again the same code for every case.
It holds no verdict, name or id, and does not find out which task it plays. The verdict
comes from one rule (`investigate`): the newer version alone, each setting alone, then both.
"""

import re

from talk import (act, api, check, condition, experiment, get, hypothesis, newer_version, play,
                  read)

NOTHING = "0001-01-01T00:00:00Z"  # how the application writes an empty date
MOST_SETTINGS = 5


def numbers_in(path):
    """Project and view of the customer's page."""
    found = re.match(r"/?projects/(-?\d+)/views/(\d+)/", path)
    return (int(found[1]), int(found[2])) if found else (None, None)


# --- from the customer's words to checks --------------------------------------------


def something_is_missing(case, page, shown):
    """The page is a list. Tasks that exist, are not on it and are what the customer means:
    named in the complaint, or lacking what the complaint says they lack."""
    if any("project_view_id" in item for item in shown):
        return
    lacking = re.search(r"without an? (\w+)", case["complaint"])
    on_page = {item["title"] for item in shown}
    projects = [p["id"] for p in read("/projects") or [] if p["id"] > 0]
    for task in [t for p in projects for t in read(f"/projects/{p}/tasks") or []]:
        fields = [v for k, v in task.items() if lacking and k.endswith("_" + lacking[1])]
        meant = task["title"] in case["complaint"] or (
            fields and all(v in (None, "", 0, NOTHING) for v in fields))
        if meant and task["title"] not in on_page:
            yield check([get(page)], [condition(0, "body.*.title", "not_contains", task["title"])])


def a_card_goes_astray(case, page, shown):
    """The page has columns, and support noted which card belongs in which column. Tick the
    card off as the customer does: its column then holds one card less."""
    facts = " ".join(case["customer_facts"])
    for place, column in enumerate(shown):
        for card in column.get("tasks") or []:
            if card["title"] in facts and re.search(
                    rf"\b{re.escape(column['title'])} column\b", facts):
                path = f"/tasks/{card['id']}"
                tick = {"method": "POST", "path": path, "body": {**read(path), "done": True}}
                yield check([tick, get(page)], [
                    condition(1, f"body.{place}.count", "eq", column["count"] - 1)])


def a_label_looks_wrong(case, page, shown):
    """Support noted how the labels should look, such as ABC-1. Every row should then carry these
    letters and its own number. One row stands for all: a blank one if there is any, because a
    remedy that repairs only the other rows is not enough."""
    expected = re.search(r"\b([A-Z]+)-\d+\b", " ".join(case["customer_facts"]))
    if not expected:
        return
    wrong = [(row["identifier"] != "", place, f"{expected[1]}-{row['index']}")
             for place, row in enumerate(shown) if "identifier" in row
             and row["identifier"] != f"{expected[1]}-{row['index']}"]
    if wrong:
        _, place, label = min(wrong)
        yield check([get(page)], [condition(0, f"body.{place}.identifier", "ne", label)])


READERS = (something_is_missing, a_card_goes_astray, a_label_looks_wrong)


# --- settings that belong to the page -------------------------------------------------


def settings_of_page(case, page, shown):
    """One change of one setting each, for the project, the view and the saved filter behind
    the page: switch an option of the filter, fill an empty identifier with the letters the
    customer expects, let a column rule of the board point elsewhere."""
    project, view = numbers_in(page)
    facts = " ".join(case["customer_facts"])
    if project < -1:
        path = f"/filters/{-project - 1}"
        saved = read(path)
        for name, value in saved["filters"].items():
            if isinstance(value, bool):
                yield api(path, {**saved, "filters": {**saved["filters"], name: not value}})
    letters = re.search(r"\b([A-Z]+)-\d+\b", facts)
    if project > 0 and letters:
        path = f"/projects/{project}"
        stored = read(path)
        if stored["identifier"] != letters[1]:
            yield api(path, {**stored, "identifier": letters[1]})
    if any("project_view_id" in item for item in shown):
        path = f"/projects/{project}/views/{view}"
        board = read(path)
        named = [c["id"] for c in shown if re.search(rf"\b{re.escape(c['title'])}\b", facts)]
        for rule in ("done_bucket_id", "default_bucket_id"):
            for target in [0, *named]:
                if board[rule] != target:
                    yield api(path, {**board, rule: target})


# --- one rule for every case --------------------------------------------------------------


def investigate(first):
    case = first["case"]
    page = case["open_page"][0]["path"]
    shown = read(page) or []
    newer = newer_version(case)
    settings = list(settings_of_page(case, page, shown))[:MOST_SETTINGS]
    known = [hypothesis("version", "SOFTWARE_BUG", [newer])]
    known += [hypothesis(f"setting{n}", "MISCONFIGURATION", [s]) for n, s in enumerate(settings)]
    names = [h["id"] for h in known[1:]]

    offers = (offer for reader in READERS for offer in reader(case, page, shown))
    for symptom in offers:
        if act("check_symptom", check=symptom, hypotheses=known)["symptom_present"]:
            break
    else:
        return  # nothing to measure with

    def gone(actions, expects):
        result = experiment(actions, expects)
        return result["symptom_present"] is False, len(
            (result.get("reads") or {}).get("data_changes") or [])

    def propose(chosen, rival):
        return act("propose_verdict", chosen_id=chosen, rival_id=rival,
                   verdict=next(h["implies"] for h in known if h["id"] == chosen))["accepted"]

    by_version, _ = gone([newer], {"version": False, **{n: True for n in names}})
    gone([{"kind": "RESTART"}], {"version": True})
    alone = {n: gone([s], {n: False}) for n, s in zip(names, settings)}
    helped = sorted((n for n in names if alone[n][0]), key=lambda n: alone[n][1])
    useless = [n for n in names if not alone[n][0]]
    if by_version:
        for rival in useless + helped:
            if propose("version", rival):
                return
        return
    for name in helped:  # the smallest change first
        if propose(name, "version"):
            return
    if helped:
        return
    for name, setting in zip(names, settings):
        both = hypothesis("both_" + name, "TWO_CAUSES", [setting, newer])
        known.append(both)
        act("try_version_or_restart", step=newer, config_actions=[setting], hypotheses=[both],
            predictions=[{"hypothesis_id": both["id"], "expects_symptom": False}])
        if propose(both["id"], "version"):
            return


if __name__ == "__main__":
    play(investigate)
