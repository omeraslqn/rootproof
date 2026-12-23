"""A server fault while measuring must never look like a result.

Every answer a real copy gave to `probe` and `recurs` is recorded once. Then
the same measurement is replayed with exactly one answer replaced by a fault,
for every position and every kind of fault.
"""

from types import SimpleNamespace

import pytest

from core.types import ProbeResult
from vikunja_env import VikunjaError, start
from worlds import index_date_adapter, limit_worlds
from worlds.measuring import MeasurementError

WORLDS = {**{"limit_" + k: w for k, w in limit_worlds.WORLDS.items()},
          **index_date_adapter.WORLDS}


def answer(status, body):
    return lambda: SimpleNamespace(status=status, body=body, headers={})


def raises(error):
    def fail():
        raise error
    return fail


FAULTS = {
    "500": answer(500, {"message": "Internal Server Error"}),
    "502 text": answer(502, "Bad gateway"),
    "timeout": raises(TimeoutError("timed out")),
    "server gone": raises(VikunjaError("no answer")),
    "400": answer(400, {"code": 4019, "message": "invalid"}),
    "401": answer(401, {"code": 11, "message": "expired token"}),
    "403": answer(403, {"message": "Forbidden"}),
    "404 of no object": answer(404, {"message": "Not Found"}),
    "412 for another reason": answer(412, {"code": 2002, "message": "Invalid Data"}),
    "429": answer(429, {"message": "Too many requests"}),
    "empty body": answer(200, None),
    "text body": answer(200, "<html></html>"),
    "empty object": answer(200, {}),
    "list of junk": answer(200, [{}]),
}


class Recorder:
    def __init__(self, app):
        self.app, self.replies = app, []

    def request(self, method, path, body=None):
        self.replies.append(((method, path), self.app.request(method, path, body)))
        return self.replies[-1][1]


class Replay:
    """Gives the recorded answers in order, with a fault at one position."""

    def __init__(self, replies, position=None, fault=None):
        self.replies, self.position, self.fault, self.next = replies, position, fault, 0

    def request(self, method, path, body=None):
        now, self.next = self.next, self.next + 1
        if now == self.position:
            return self.fault()
        expected, reply = self.replies[now]
        assert expected == (method, path)
        return reply


@pytest.fixture(scope="module", params=WORLDS)
def recorded(request):
    """(measurement, refs, result, answers) on the old and the new version."""
    world, found = WORLDS[request.param], []
    with start("2.3.0", config=dict(world.config), clock_start=world.clock_start - 3600) as app:
        refs = world.seed(app)
        app.stop()
        snapshot = app.snapshot()
    for version in world.available_versions:
        for check in filter(None, (world.probe, world.recurs)):
            with start(version, snapshot=snapshot, clock_start=world.clock_start) as app:
                world.login(app)
                watched = Recorder(app)
                found.append((check, refs, check(watched, refs), watched.replies))
    snapshot.delete()
    return found


def test_replay_gives_the_real_result(recorded):
    for check, refs, result, replies in recorded:
        assert check(Replay(replies), refs) == result


@pytest.mark.parametrize("fault", FAULTS)
def test_one_fault_anywhere_is_a_failed_measurement(recorded, fault):
    for check, refs, _, replies in recorded:
        assert replies
        for position, (call, _) in enumerate(replies):
            with pytest.raises(MeasurementError):
                pytest.fail("%s became %r" % (
                    call, check(Replay(replies, position, FAULTS[fault]), refs)))


def test_a_removed_object_is_still_a_result():
    gone = {"index": "project", "date_a": "filter", "date_b": "filter",
            "limit_a": "view", "limit_b": "view"}
    for name, world in WORLDS.items():
        with start("2.3.0", config=dict(world.config), clock_start=world.clock_start) as app:
            refs = world.seed(app)
            path = {"project": lambda: "/projects/%d" % refs["project"],
                    "filter": lambda: "/filters/%d" % refs["filter"],
                    "view": lambda: refs["board"]}[gone[name]]()
            assert app.request("DELETE", path).status == 200
            result = world.probe(app, refs)
            assert isinstance(result, ProbeResult)
            assert not result.goal_achieved and not result.rule_intact, name


def test_the_signal_is_not_a_runtime_error():
    assert not issubclass(MeasurementError, (RuntimeError, LookupError, TypeError, ValueError))
