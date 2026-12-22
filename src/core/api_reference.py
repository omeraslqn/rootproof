"""Neutral API notes, given word for word to every arm."""

API_REFERENCE = """\
Paths are relative to the API root. PUT creates, POST updates, DELETE deletes.
Before an update, GET the object and send it back complete with your change:
fields you leave out may be reset.
Percent-encode query values.

Projects        GET, PUT /projects; GET, POST /projects/{p}  (title, identifier)
Views           GET /projects/{p}/views; GET, POST /projects/{p}/views/{v}
Buckets         GET, PUT /projects/{p}/views/{v}/buckets
                POST /projects/{p}/views/{v}/buckets/{b}  (title, limit, position)
Put in bucket   POST /projects/{p}/views/{v}/buckets/{b}/tasks  (task_id)
Tasks in view   GET /projects/{p}/views/{v}/tasks  (a board returns its buckets)
Tasks           GET, PUT /projects/{p}/tasks; GET, POST /tasks/{t}
                list queries accept filter, sort_by, order_by
Task position   POST /tasks/{t}/position  (project_view_id, position)
Saved filters   PUT /filters; GET, POST /filters/{f}  (title, filters)
                saved filter f is also shown as project number -(f) - 1
User            GET /user; POST /user/settings/general  (whole settings object)
Server          GET /info
"""
