"""Fresh copies of one seeded world (implements `core.world.Lab`)."""

from __future__ import annotations

import http.client
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from core.types import Action, ActionKind, ApiResponse
from core.world import World
from vikunja_env import VikunjaError, start

SEED_LEAD_S = 3600  # seeding happens "one hour ago", so nothing is created later than now
_FAULTS = (VikunjaError, OSError, http.client.HTTPException)
# One start at a time in this process: a free port is found first and bound
# later, so two simultaneous starts could pick the same one.
_starting = threading.Lock()


class EnvironmentFault(Exception):
    """The environment failed; nothing was measured.

    Not a RuntimeError on purpose: the worlds' probes treat RuntimeError as
    "this no longer works", which would turn a fault into a measurement.
    """


class LabCopy:
    """A running private copy (implements `core.world.Copy`)."""

    def __init__(self, instance: Any, world: World) -> None:
        self._instance, self._world = instance, world

    @property
    def records(self) -> list[dict[str, Any]]:
        """Raw requests and responses, for the run record only."""
        return self._instance.records

    @property
    def private_paths(self) -> tuple[str, ...]:
        return (str(self._instance.root.resolve()), str(self._instance.root))

    def request(self, method: str, path: str, body: Any = None) -> Any:
        if not self._instance.running:
            raise EnvironmentFault("the copy is not running")
        try:
            return self._instance.request(method, path, body)
        except _FAULTS as error:
            raise EnvironmentFault(f"{type(error).__name__}: {error}") from error

    def apply(self, action: Action) -> ApiResponse | None:
        """Apply one action. API actions return the response.

        A server setting with which the server does not start is undone and
        reported as a refused action (status 400), so the copy stays usable. It is
        the action that is wrong, not the environment.
        """
        if action.call is not None:
            reply = self.request(action.call.method, action.call.path, action.call.body)
            return ApiResponse(reply.status, reply.body)
        instance, failed = self._instance, None
        try:
            instance.stop()
            if action.kind is ActionKind.VERSION:
                instance.version = action.value  # migrates this copy's own data
            if action.kind is ActionKind.SERVER_SETTING:
                previous = instance.config.get(action.name)
                instance.config[action.name] = action.value
                try:
                    self._start()
                except VikunjaError:
                    instance.stop()
                    if previous is None:
                        del instance.config[action.name]
                    else:
                        instance.config[action.name] = previous
                    self._start()
                    failed = ApiResponse(
                        400, {"message": "the server does not start with this setting"})
            else:
                self._start()
            self._world.login(instance)
        except _FAULTS as error:
            raise EnvironmentFault(f"{type(error).__name__}: {error}") from error
        return failed

    def _start(self) -> None:
        with _starting:
            self._instance.start()


class SeededLab:
    """Seeds a world once and hands out copies. Use as a context manager, or
    call `close`. Copies may be used from several threads at the same time."""

    def __init__(self, world: World) -> None:
        self.world = world
        clock = world.clock_start
        with _starting:
            origin = start(world.installed_version, config=dict(world.config),
                           clock_start=clock and clock - SEED_LEAD_S)
        with origin:
            self.refs = world.seed(origin)
            origin.stop()
            self._snapshot = origin.snapshot()

    @property
    def fingerprint(self) -> str:
        """Hash of the untouched data as it was seeded."""
        return self._snapshot.fingerprint

    def current_fingerprint(self) -> str:
        """Hash of the untouched data as it is now; must equal `fingerprint`."""
        from vikunja_env.env import tree_hash

        return tree_hash(self._snapshot.path)

    @contextmanager
    def fresh_copy(self) -> Iterator[LabCopy]:
        try:
            with _starting:
                instance = start(self.world.installed_version, snapshot=self._snapshot,
                                 clock_start=self.world.clock_start)
        except _FAULTS as error:
            raise EnvironmentFault(f"{type(error).__name__}: {error}") from error
        with instance:
            try:
                self.world.login(instance)
            except _FAULTS as error:
                raise EnvironmentFault(f"{type(error).__name__}: {error}") from error
            yield LabCopy(instance, self.world)

    def close(self) -> None:
        self._snapshot.delete()

    def __enter__(self) -> SeededLab:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
