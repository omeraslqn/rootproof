"""Tell "the symptom is absent" from "this could not be measured".

A check has three outcomes: yes, no, or no measurement. `probe` and `recurs`
return the first two and raise `MeasurementError` for the third, so a server
fault can never be read as a result.
"""

from types import SimpleNamespace

# Vikunja's own codes for "this project / view / task / column / saved filter
# does not exist". A 404 without one of them is not an answer about the data.
_GONE = {3001, 3014, 4002, 10001, 11001}
_COLUMN_FULL = 10004
_LISTS = {"projects", "views", "tasks", "buckets", "labels", "comments"}


class MeasurementError(Exception):
    """A check could not be evaluated: nothing was learned about the symptom.

    Not a RuntimeError on purpose, so that code which reads a RuntimeError as
    "this no longer works" cannot take it for a result.
    """


class Missing(Exception):
    """The application says that the thing a check looks for does not exist.
    Something a remedy removed; this is a result, not a fault."""


class Strict:
    """An app that only lets answers through which a check can interpret:
    success with a body of the right shape, or a move refused by a full column."""

    def __init__(self, app):
        self._app = app

    def request(self, method, path, body=None):
        reply = self._app.request(method, path, body)
        status, got = reply.status, reply.body
        parts = path.split("?")[0].strip("/").split("/")
        move = method == "POST" and parts[-1] == "tasks" and "buckets" in parts
        code = got.get("code") if isinstance(got, dict) else None
        if status == 404 and code in _GONE:
            raise Missing("%s %s -> 404, code %s" % (method, path, code))
        if status in (200, 201):
            fine = _well_formed(got, method == "GET" and parts[-1] in _LISTS, move)
        else:
            fine = move and status == 412 and code == _COLUMN_FULL
        if not fine:
            raise MeasurementError("%s %s -> HTTP %s: %.200r" % (method, path, status, got))
        return SimpleNamespace(status=status, body=got,
                               headers=getattr(reply, "headers", None) or {})


def _well_formed(body, is_list, move):
    if is_list:
        return isinstance(body, list) and all(isinstance(i, dict) and "id" in i for i in body)
    return isinstance(body, dict) and ("task_id" if move else "id") in body


def measure(details, name, check, missing):
    """Run one check and note its result in `details`. If a remedy removed what
    it looks for, note that and return `missing`. Any other trouble, whatever
    its type (timeout, unexpected field), is a `MeasurementError`."""
    try:
        details[name] = check()
        return details[name]
    except Missing as gone:
        details[name] = {"missing": str(gone)}
        return missing
    except Exception as error:
        raise MeasurementError(
            "%s: %s: %s" % (name, type(error).__name__, error)) from error
