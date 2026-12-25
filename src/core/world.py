"""How a test world is described. Arms never import this module.

A world is a bundle of plain functions over a running, logged-in application
object. That object only needs `request(method, path, body=None)` returning
something with `status` and `body`, which the environment layer's instances
already provide. `refs` is whatever dict of ids `seed` returned; ids stay valid
in every copy.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from typing import Any, Protocol

from .logic import HypothesisLedger
from .types import Action, ApiCall, ApiResponse, Case, GateResult, ProbeResult, Proposal

Refs = Mapping[str, Any]
Facts = Mapping[str, Callable[[Any], bool]]


class Response(Protocol):
    status: int
    body: Any


class App(Protocol):
    def request(self, method: str, path: str, body: Any = None) -> Response: ...


@dataclass(frozen=True)
class World:
    """One test world. It states observations to make, never a verdict.

    seed: fill an empty instance of `installed_version`, return `refs`.
    login: authenticate a freshly started copy as the customer.
    open_page: the read calls of the customer's open page (see `Case.open_page`).
    dump: all user data and settings as flat {key: value}. Read-only. Build it
        with `core.compare.flatten`, which keeps every returned field except a
        short list with reasons. Do not pick fields by hand. Keys look
        like "kind[id].kind[id].field" (or "user.settings.field"). Listings that
        merely follow from other data end in ".cards" or ".shown".
    is_content: whether a dump key is customer content, which no remedy may
        change even if it says so. Exclude only settings and placement. All
        other keys may change only where the remedy names the field.
    probe: measure one copy. It may change the copy, so it runs last. It must
        work on every version, and report False rather than raise when a remedy
        removed something it looks for.
    config: server settings for `seed` and every copy.
    clock_start: unix time at which every copy starts, or None for real time.
        `seed` runs on an earlier clock so nothing is created "later".
    other_clocks: optional. More unix times, on the same day for the customer,
        at which a cured copy must also pass `probe`. Only the remedy is
        measured then: the complaint itself may depend on the hour.
    recurs: optional. Continue normal use on a cured copy and return whether
        the symptom came back. None means durability is reported as untested.
    facts: what is true about this customer, as {key: does this value agree with
        it?}. For the gate only; never show it to an arm. A key is a dump key
        or "server.<setting name>". For a ".cards" key the function gets one
        entry, for a ".shown" key the whole list. State what the customer needs
        or is, never what is wrong or what to do. A changed setting without a
        fact cannot be called a misconfiguration. See docs/devir/kapi.md.
    """

    case_id: str
    complaint: str
    installed_version: str
    available_versions: tuple[str, ...]
    seed: Callable[[Any], Refs]
    login: Callable[[Any], None]
    open_page: Callable[[Refs], tuple[ApiCall, ...]]
    dump: Callable[[App], Mapping[str, Any]]
    is_content: Callable[[str], bool]
    probe: Callable[[App, Refs], ProbeResult]
    customer_facts: tuple[str, ...] = ()
    config: Mapping[str, str] = field(default_factory=dict)
    clock_start: int | None = None
    other_clocks: tuple[int, ...] = ()
    recurs: Callable[[App, Refs], bool] | None = None
    facts: Callable[[Refs], Facts] = lambda refs: {}


class Copy(App, Protocol):
    """A running private copy of a world."""

    def apply(self, action: Action) -> ApiResponse | None:
        """Apply any action. Returns the response for API actions."""
        ...


class Lab(Protocol):
    """Fresh copies of one seeded world. Copies start at `world.clock_start`,
    read anew for every copy: the gate shifts the clock by replacing `world` on
    a shallow copy of the lab, and checks the server's own Date header."""

    world: World
    refs: Refs

    def fresh_copy(self) -> AbstractContextManager[Copy]:
        """A new logged-in copy of the untouched world, deleted on exit."""
        ...


class Gate(Protocol):
    def evaluate(
        self, case: Case, proposal: Proposal, ledger: HypothesisLedger | None
    ) -> GateResult:
        """`ledger` is None only for an arm that has no experiments to run."""
        ...
