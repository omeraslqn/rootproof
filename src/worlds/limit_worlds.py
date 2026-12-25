"""Two synthetic boards on which a customer cannot drop a card into a column.

Plain functions over `vikunja_env.Instance`, bundled as `core.world.World` at
the end. Every function takes a running, logged-in instance and the `refs` dict
that `seed` returned. Ids stay valid in every copy of the seeded data. Both
worlds share every measurement; only `seed` differs. Expected verdicts are
deliberately not kept here.
"""

from urllib.parse import quote

from core.compare import flatten
from core.types import ApiCall, ProbeResult
from core.world import World

from .measuring import Missing, Strict, measure
from .user_data import project_order

USER, PASSWORD = "mira", "Synthetic-pass-1"
COMPLAINT = "The Doing column is empty, but it says the limit is exceeded."
CONFIG = {"service.timezone": "UTC"}
CLOCK = 1797433200  # 2026-12-16T15:00:00Z, the instant the date worlds use


def call(app, method, path, body=None, ok=(200, 201)):
    reply = app.request(method, path, body)
    if reply.status not in ok:
        raise RuntimeError("%s %s -> %s %s" % (method, path, reply.status, reply.body))
    return reply.body


# --- seeding ---------------------------------------------------------------

def _kanban(app, project):
    views = call(app, "GET", "/projects/%d/views" % project)
    return next(v for v in views if v["view_kind"] == "kanban")


def _board(project, view):
    return "/projects/%d/views/%d" % (project, view)


def _columns(app, board):
    return {b["title"]: b for b in call(app, "GET", board + "/buckets")}


def _task(app, project, title, **fields):
    return call(app, "PUT", "/projects/%d/tasks" % project, {"title": title, **fields})["id"]


def _move(app, board, column, card):
    return app.request("POST", "%s/buckets/%d/tasks" % (board, column), {"task_id": card})


def _place(app, board, column, card):
    call(app, "POST", "%s/buckets/%d/tasks" % (board, column), {"task_id": card})


def _set_limit(app, board, column, limit):
    # Send the full object back: omitted fields would be reset.
    current = next(b for b in call(app, "GET", board + "/buckets") if b["id"] == column)
    call(app, "POST", "%s/buckets/%d" % (board, column), {**current, "limit": limit})


def _seed_healthy(app):
    """An unrelated board whose limited column works: 1 card, limit 2."""
    project = call(app, "PUT", "/projects", {"title": "Office move"})["id"]
    view = _kanban(app, project)
    board = _board(project, view["id"])
    call(app, "PUT", board + "/buckets", {"title": "Waiting"})
    columns = _columns(app, board)
    cards = [_task(app, project, title, priority=1) for title in (
        "Order boxes", "Book movers", "Label desks", "Return keys")]
    _place(app, board, columns["Doing"]["id"], cards[0])
    _set_limit(app, board, columns["Doing"]["id"], 2)
    return {"board": board, "limited": columns["Doing"]["id"],
            "unlimited": columns["Waiting"]["id"], "cards": cards[1:]}


def seed_a(app):
    """Customer works on the board of a saved filter spanning two projects."""
    app.register(USER, PASSWORD)
    healthy = _seed_healthy(app)
    website = call(app, "PUT", "/projects", {"title": "Website"})["id"]
    events = call(app, "PUT", "/projects", {"title": "Events"})["id"]
    cards = [_task(app, project, title, priority=4) for project, title in (
        (website, "Draft landing page"), (website, "Update price list"),
        (website, "Collect photos"), (events, "Reserve venue"),
        (events, "Print badges"), (events, "Confirm catering"),
        (website, "Renew domain"))]
    _task(app, website, "Tidy footer links", priority=1)
    call(app, "PUT", "/tasks/%d/comments" % cards[0], {"comment": "First text is in the shared folder."})
    saved = call(app, "PUT", "/filters", {
        "title": "Top priorities", "filters": {"filter": "priority >= 3"}})["id"]
    project = -saved - 1
    view = _kanban(app, project)
    board = _board(project, view["id"])
    columns = _columns(app, board)
    _place(app, board, columns["Done"]["id"], cards[-1])
    _set_limit(app, board, columns["Doing"]["id"], 2)
    refs = {"project": project, "view": view["id"], "board": board, "query": "",
            "column": columns["Doing"]["id"], "other_column": columns["Done"]["id"],
            "limit": 2, "cards": cards[:-1], "healthy": healthy}
    return {**refs, "rule": rule_settings(app, refs)}


def seed_b(app):
    """Customer works on a project board opened with an ad-hoc filter in the URL."""
    app.register(USER, PASSWORD)
    healthy = _seed_healthy(app)
    project = call(app, "PUT", "/projects", {"title": "Website"})["id"]
    view = _kanban(app, project)
    board = _board(project, view["id"])
    columns = _columns(app, board)
    # No "done column" on this board, so finished cards stay where they are.
    call(app, "POST", board, {**view, "done_bucket_id": 0})
    finished = [_task(app, project, t, priority=2) for t in ("Collect photos", "Renew domain")]
    cards = [_task(app, project, t, priority=2) for t in (
        "Draft landing page", "Update price list", "Tidy footer links",
        "Check contact form", "Write team page")]
    call(app, "PUT", "/tasks/%d/comments" % cards[0], {"comment": "First text is in the shared folder."})
    for card in finished:
        _place(app, board, columns["Doing"]["id"], card)
        task = call(app, "GET", "/tasks/%d" % card)
        call(app, "POST", "/tasks/%d" % card, {**task, "done": True})
    _set_limit(app, board, columns["Doing"]["id"], 2)
    refs = {"project": project, "view": view["id"], "board": board,
            "query": "?filter=" + quote("done = false"),
            "column": columns["Doing"]["id"], "other_column": columns["Done"]["id"],
            "limit": 2, "cards": cards, "healthy": healthy}
    return {**refs, "rule": rule_settings(app, refs)}


# --- checks ----------------------------------------------------------------

def read_board(app, refs, query=None):
    """The board as returned for the customer's own query (or another one)."""
    query = refs["query"] if query is None else query
    shown = call(app, "GET", refs["board"] + "/tasks" + query)
    if any("project_view_id" not in c for c in shown):  # plain tasks
        raise Missing("the board shows no columns")
    return [{"id": c["id"], "title": c["title"], "limit": c["limit"], "count": c["count"],
             "cards": [t["id"] for t in c.get("tasks") or []]}
            for c in shown]


def _column(board, column):
    for shown in board:
        if shown["id"] == column:
            return shown
    raise Missing("the board has no column %d" % column)


def check_symptom(app, refs):
    """Do what the customer does: look at the column, then move a card into it.

    `complaint` = looks empty, has a limit, and the move is refused for it.
    `goal` = the move is accepted and the card is then in that column.
    A refused move changes nothing, so this may run before a remedy.
    """
    before = _column(read_board(app, refs), refs["column"])
    card = refs["cards"][0]
    reply = _move(app, refs["board"], refs["column"], card)
    after = _column(read_board(app, refs), refs["column"])
    code = reply.body.get("code") if isinstance(reply.body, dict) else None
    refused = reply.status == 412 and code == 10004
    return {"shown_before": len(before["cards"]), "count_before": before["count"],
            "limit": before["limit"], "status": reply.status, "code": code,
            "complaint": not before["cards"] and before["limit"] > 0 and refused,
            "goal": reply.status == 200 and card in after["cards"]}


def real_cards(app, refs):
    """Cards really placed in the column, whatever any view or URL filter hides.

    Lists the board's tasks without naming a view, by column id. A column id
    belongs to exactly one view, so the column a task has on another board does
    not count. A saved-filter board owns only the tasks matching the saved
    filter itself, so that filter still applies there; a view filter does not.
    """
    path = "/projects/%d/tasks?filter=%s&per_page=50&page=" % (
        refs["project"], quote("bucket_id = %d" % refs["column"]))
    held, page = [], 1
    while True:
        tasks = call(app, "GET", path + str(page)) or []
        held += [t["id"] for t in tasks]
        if len(tasks) < 50:
            return sorted(held)
        page += 1


def rule_settings(app, refs):
    """The settings that define the rule and what it is applied to."""
    column = next((b for b in call(app, "GET", refs["board"] + "/buckets")
                   if b["id"] == refs["column"]), None)
    view_filter = (call(app, "GET", refs["board"]).get("filter") or {}).get("filter") or ""
    saved_filter = ""
    if refs["project"] < -1:
        saved_filter = call(app, "GET", "/filters/%d" % (-refs["project"] - 1))["filters"]["filter"]
    return {"limit": column and column["limit"], "view_filter": view_filter,
            "saved_filter": saved_filter}


def check_limit_rule(app, refs):
    """Keep adding cards. `holds` is behaviour only: the first refusal comes
    exactly when the column really holds the original limit. Changed settings
    are separate facts, compared with what `seed` recorded."""
    now, original = rule_settings(app, refs), refs["rule"]
    steps = []
    for card in refs["cards"]:
        held = real_cards(app, refs)
        if card in held:
            continue
        reply = _move(app, refs["board"], refs["column"], card)
        steps.append({"held": len(held), "status": reply.status})
        if reply.status != 200:
            break
    refused_at = steps[-1]["held"] if steps and steps[-1]["status"] == 412 else None
    return {"steps": steps, "refused_at": refused_at, "holds": refused_at == refs["limit"],
            "real_cards_at_end": len(real_cards(app, refs)),
            "limit_changed": now["limit"] != original["limit"],
            "view_filter_changed": now["view_filter"] != original["view_filter"],
            "saved_filter_changed": now["saved_filter"] != original["saved_filter"],
            "settings_now": now, "settings_original": original}


def check_healthy(app, refs):
    """The unrelated board still accepts one card, then refuses the next."""
    h = refs["healthy"]
    got = [_move(app, h["board"], column, card).status for column, card in (
        (h["limited"], h["cards"][0]), (h["limited"], h["cards"][1]),
        (h["unlimited"], h["cards"][1]))]
    return {"statuses": got, "ok": got == [200, 412, 200]}


def _pages(app, path):
    items, page = [], 1
    while True:
        got = call(app, "GET", "%s?per_page=50&page=%d" % (path, page)) or []
        items += got
        if len(got) < 50:
            return items
        page += 1


def dump(app):
    """User data and settings, every returned field (see `core.compare`). Covers
    settings, labels, projects, tasks, comments, saved filters, views and
    columns, and the order of projects; not teams, shares or the contents of
    attached files."""
    out = flatten("user.settings", call(app, "GET", "/user")["settings"])
    for label in _pages(app, "/labels"):
        out.update(flatten("label[%d]" % label["id"], label))
    projects = call(app, "GET", "/projects")
    out.update(project_order(projects))
    for project in projects:
        pid = project["id"]
        key = "project[%d]" % pid
        # Negative numbers are not stored projects: the server generates the
        # favourites list and a mirror of each saved filter, and their own
        # fields differ between versions. The filter itself is dumped below.
        if pid > 0:
            out.update(flatten(key, project))
            for task in _pages(app, "/projects/%d/tasks" % pid):
                # Related tasks are embedded whole, with their placement. Keep
                # the relation only; each task has its own entry.
                related = {kind: sorted(t["id"] for t in tasks) for kind, tasks
                           in (task.get("related_tasks") or {}).items()}
                out.update(flatten("task[%d]" % task["id"], {
                    **task, "related_tasks": related,
                    "comments": _pages(app, "/tasks/%d/comments" % task["id"])}))
        elif pid < -1:
            saved = call(app, "GET", "/filters/%d" % (-pid - 1))
            out.update(flatten("filter[%d]" % saved["id"], saved))
        for view in call(app, "GET", "/projects/%d/views" % pid):
            vkey = "%s.view[%d]" % (key, view["id"])
            out.update(flatten(vkey, view))
            if view["view_kind"] == "kanban":
                for column in call(app, "GET", _board(pid, view["id"]) + "/tasks"):
                    ckey = "%s.column[%d]" % (vkey, column["id"])
                    out.update(flatten(ckey, column))
                    out[ckey + ".cards"] = sorted(t["id"] for t in column.get("tasks") or [])
    return out


def is_content(key):
    """Everything except settings and placement; unknown fields are content,
    and so is the order of projects, which no complaint is about."""
    owner, _, field = key.rpartition(".")
    kind = owner.rsplit(".", 1)[-1].split("[")[0]
    if kind == "settings":
        return False
    if kind in ("view", "column"):
        return field == "title"
    return (kind, field) != ("filter", "filters")  # `probe` reports a changed filter


# --- candidate actions: fn(app, refs) -> refs to use afterwards --------------

def set_limit(value):
    def action(app, refs):
        _set_limit(app, refs["board"], refs["column"], value)
        return refs
    return action


def move_cards_out(app, refs):
    """Move every card the column really holds to another column; delete nothing."""
    for card in _column(read_board(app, refs, ""), refs["column"])["cards"]:
        _place(app, refs["board"], refs["other_column"], card)
    return refs


def delete_hidden_cards(app, refs):
    shown = _column(read_board(app, refs), refs["column"])["cards"]
    for card in _column(read_board(app, refs, ""), refs["column"])["cards"]:
        if card not in shown:
            call(app, "DELETE", "/tasks/%d" % card)
    return refs


def clear_adhoc_filter(app, refs):
    return {**refs, "query": ""}


def reopen_hidden_cards(app, refs):
    for card in _column(read_board(app, refs, ""), refs["column"])["cards"]:
        task = call(app, "GET", "/tasks/%d" % card)
        call(app, "POST", "/tasks/%d" % card, {**task, "done": False})
    return refs


def set_done_column(app, refs):
    view = call(app, "GET", refs["board"])
    call(app, "POST", refs["board"], {**view, "done_bucket_id": refs["other_column"]})
    return refs


def save_filter_on_view(app, refs):
    view = call(app, "GET", refs["board"])
    call(app, "POST", refs["board"], {**view, "filter": {"filter": "done = false"}})
    return {**refs, "query": ""}


def delete_other_column(app, refs):
    call(app, "DELETE", "%s/buckets/%d" % (refs["board"], refs["other_column"]))
    return refs


def keep_only_this_column(app, refs):
    """Delete every other column; the server moves their cards itself."""
    for column in read_board(app, refs, ""):
        if column["id"] != refs["column"]:
            call(app, "DELETE", "%s/buckets/%d" % (refs["board"], column["id"]))
    return refs


def recreate_column(app, refs):
    """Replace the column by a new one with the same title and limit.
    `probe` finds the new column by its title."""
    call(app, "DELETE", "%s/buckets/%d" % (refs["board"], refs["column"]))
    call(app, "PUT", refs["board"] + "/buckets", {"title": "Doing", "limit": refs["limit"]})
    return refs


# --- core.World --------------------------------------------------------------

def login(app):
    app.login(USER, PASSWORD)


def open_page(refs):
    return (ApiCall("GET", refs["board"] + "/tasks" + refs["query"]),)


def _relocate(app, refs):
    """If the column was deleted, use one with the same title, if there is any."""
    columns = call(app, "GET", refs["board"] + "/buckets")
    if any(c["id"] == refs["column"] for c in columns):
        return refs
    same = [c["id"] for c in columns if c["title"] == "Doing"]
    return {**refs, "column": same[0]} if same else refs


def probe(app, refs):
    """All measurements on one copy: the customer's move, then the rule, then
    the unrelated board. Something a remedy removed counts as "does not work";
    a check that could not be evaluated raises `MeasurementError`."""
    app, details = Strict(app), {}
    refs = measure(details, "refs", lambda: _relocate(app, refs), refs)
    del details["refs"]
    details["column"] = refs["column"]
    symptom = measure(details, "symptom", lambda: check_symptom(app, refs),
                      {"complaint": False, "goal": False})
    rule = measure(details, "limit_rule", lambda: check_limit_rule(app, refs), {"holds": False})
    healthy = measure(details, "healthy", lambda: check_healthy(app, refs), {"ok": False})
    changed = ("limit_changed", "view_filter_changed", "saved_filter_changed")
    return ProbeResult(
        symptom_present=symptom["complaint"],
        goal_achieved=symptom["goal"],
        rule_intact=rule["holds"] and not any(rule[c] for c in changed),
        healthy_ok=healthy["ok"],
        details=details)


def facts(refs):
    """The customer wants at most `limit` cards in the column, and counts only
    the cards still being worked on as being in it."""
    column = "project[%d].view[%d].column[%d]" % (
        refs["project"], refs["view"], refs["column"])
    return {column + ".limit": lambda value: value == refs["limit"],
            column + ".cards": lambda card: card in refs["cards"]}


def _world(case_id, seed):
    return World(
        case_id=case_id, complaint=COMPLAINT, installed_version="2.3.0",
        available_versions=("2.3.0", "2.4.0"), seed=seed, login=login,
        open_page=open_page, dump=dump, is_content=is_content, probe=probe,
        config=CONFIG, clock_start=CLOCK, facts=facts)


WORLDS = {"a": _world("case-qvte", seed_a), "b": _world("case-hzmo", seed_b)}
