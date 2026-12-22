"""Everything a customer owns or set, as flat {key: value}, for comparisons.

Every field the API returns is kept, except the short list in
`core.compare.IGNORED_FIELDS`. Not read: teams, shares, contents of files.
"""

from core.compare import flatten


def _get(app, path):
    reply = app.request("GET", path)
    if reply.status != 200:
        raise RuntimeError("HTTP %s: %s" % (reply.status, reply.body))
    return reply.body


def _pages(app, path):
    items, page = [], 1
    while True:
        found = _get(app, "%s?per_page=50&page=%d" % (path, page)) or []
        items += found
        if len(found) < 50:
            return items
        page += 1


def dump(app):
    """Through GET only. `.shown` and `.cards` list the task ids that a view or
    column of a stored project displays, in order."""
    out = flatten("user.settings", _get(app, "/user")["settings"])
    for label in _pages(app, "/labels"):
        out.update(flatten("label[%d]" % label["id"], label))
    for project in _get(app, "/projects"):
        pid = project["id"]
        key = "project[%d]" % pid
        if pid > 0:
            out.update(flatten(key, project))
            for task in _pages(app, "/projects/%d/tasks" % pid):
                # Related tasks are embedded whole; keep the relation only.
                related = {kind: sorted(t["id"] for t in tasks) for kind, tasks
                           in (task.get("related_tasks") or {}).items()}
                out.update(flatten("task[%d]" % task["id"], {
                    **task, "related_tasks": related,
                    "comments": _pages(app, "/tasks/%d/comments" % task["id"])}))
        elif pid < -1:  # the server's mirror of a saved filter
            saved = _get(app, "/filters/%d" % (-pid - 1))
            out.update(flatten("filter[%d]" % saved["id"], saved))
        for view in _get(app, "/projects/%d/views" % pid):
            vkey = "%s.view[%d]" % (key, view["id"])
            out.update(flatten(vkey, view))
            shown = _get(app, "/projects/%d/views/%d/tasks" % (pid, view["id"])) or []
            if view["view_kind"] == "kanban":
                for column in shown:
                    ckey = "%s.column[%d]" % (vkey, column["id"])
                    out.update(flatten(ckey, column))
                    out[ckey + ".cards"] = [t["id"] for t in column.get("tasks") or []]
            else:
                out[vkey + ".shown"] = [t["id"] for t in shown]
    return out


def is_content(key):
    """Everything except settings and placement; unknown fields are content."""
    owner, _, field = key.rpartition(".")
    kind = owner.rsplit(".", 1)[-1].split("[")[0]
    if kind == "settings":
        return False
    if kind in ("view", "column"):
        return field == "title"
    # Settings the customer may be told to change; `probe` covers the filter.
    return (kind, field) not in (("project", "identifier"), ("filter", "filters"))
