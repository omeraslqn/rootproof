"""The three tasks and their variants. The right verdicts are here: agents never get this file.

A variant is the original world of `src/worlds` with other names, ids, dates and positions.
The world's own measurements run through a thin wrapper that translates names, so
nothing under `src/` changes. Seed 0 is the original world.
"""

from __future__ import annotations

import random
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from core.world import World
from worlds import index_world
from worlds.heldout import WORLDS as HELDOUT
from worlds.heldout.lists import UNDATED
from worlds.index_date_adapter import WORLDS as INDEX_DATE

LEVELS = ("easy", "medium", "hard")
MAX_SHIFT = 60
VERBS = ("Clean Check Paint Move Count Sort Repair Order Label Pack Test Replace Weigh Polish Book "
         "Measure Collect Return Store Photograph").split()
THINGS = ("kettle ladder lamp basket carpet mirror radio bicycle drawer blanket toolbox bench curtain "
          "printer cabinet fence piano freezer scooter tent").split()
PLACES = ("Harbour Mill Station Orchard Cottage Library Theatre Bakery Studio Workshop Island Chapel "
          "Meadow Tower Market Garage Gallery Stable Quarry Lodge").split()
KINDS = "plans jobs matters list works duties affairs business tasks upkeep".split()
COLUMNS = ("Regular Steady Rounds Habits Cycle Rota Circuit Standing Usual Repeats Fixed Ongoing "
           "Recurring Series Rhythm Pattern Roster Loop Sequence Schedule Parked Paused Blocked "
           "Shelved").split()
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass(frozen=True)
class Task:
    """`projects`, `tasks`, `columns`: the names in the original world that a seed replaces."""

    world: World
    verdict: str
    projects: tuple[str, ...]
    tasks: tuple[str, ...]
    columns: tuple[str, ...] = ()


TASKS = {
    "easy": Task(HELDOUT["case-wmgo"], "MISCONFIGURATION", ("Garden",),
                 ("Order seeds", "Prune the hedge", *UNDATED)),
    "medium": Task(HELDOUT["case-hudp"], "SOFTWARE_BUG", ("Household",),
                   ("Water the plants", "Fix the tap", "Buy light bulbs"), ("Routine", "Waiting")),
    "hard": Task(INDEX_DATE["index"], "TWO_CAUSES", ("Warehouse refit", "Client onboarding"),
                 (*index_world.TITLES, *index_world.OTHER_TITLES)),
}


@dataclass(frozen=True)
class Plan:
    """What a seed decides. `shift`: how many projects, tasks and saved filters came before."""

    names: Mapping[str, str]
    shift: tuple[int, int, int] = (0, 0, 0)
    number: int = 25  # quoted in the complaint of the hard task
    spare: tuple[str, ...] = ()  # titles of unrelated entries; none for the original world


def make_plan(level: str, seed: int) -> Plan:
    if seed == 0:
        return Plan({})
    task, rng = TASKS[level], random.Random(f"{level}:{seed}")
    old = {*task.projects, *task.tasks, *task.columns}
    titles = [t for v in VERBS for thing in THINGS if (t := f"{v} the {thing}") not in old]
    rng.shuffle(titles)
    names = dict(zip(task.tasks, titles))
    names.update(zip(task.projects, rng.sample([f"{p} {k}" for p in PLACES for k in KINDS],
                                               len(task.projects))))
    names.update(zip(task.columns, rng.sample(COLUMNS, len(task.columns))))
    if level == "easy":
        names["2026-12-20T12:00:00Z"] = f"2026-12-{rng.randint(17, 30)}T12:00:00Z"
        names["2027-02-10T12:00:00Z"] = f"2027-{rng.randint(1, 4):02}-{rng.randint(2, 28):02}T12:00:00Z"
    if level == "hard":
        ours = theirs = "".join(rng.choices(LETTERS, k=3))
        while theirs == ours:
            theirs = "".join(rng.choices(LETTERS, k=3))
        names |= {index_world.PREFIX: ours, "CLI": theirs}
    shift = tuple(rng.randint(1, MAX_SHIFT) for _ in range(3))
    return Plan(names, shift, rng.randint(10, 24), tuple(titles[len(task.tasks):][:40]))


class Names:
    """Translates whole values, never parts of one, except numbers such as ABC-12."""

    def __init__(self, new: Mapping[str, str]) -> None:
        self._new, self._old = dict(new), {v: k for k, v in new.items()}
        if len(self._old) != len(self._new):
            raise ValueError("two names became one")

    def _walk(self, table: Mapping[str, str], value: Any) -> Any:
        if isinstance(value, str):
            if value in table:
                return table[value]
            number = re.fullmatch(r"([A-Z]{3})(-\d+)", value)
            return table[number[1]] + number[2] if number and number[1] in table else value
        if isinstance(value, dict):
            return {k: self._walk(table, v) for k, v in value.items()}
        return [self._walk(table, v) for v in value] if isinstance(value, list) else value

    def new(self, value: Any) -> Any:
        return self._walk(self._new, value)

    def old(self, value: Any) -> Any:
        return self._walk(self._old, value)

    def sentence(self, text: str) -> str:
        if not self._new:
            return text
        known = "|".join(map(re.escape, sorted(self._new, key=len, reverse=True)))
        return re.sub(known, lambda found: self._new[found[0]], text)


class _Renamed:
    """A running copy as the original world expects it."""

    def __init__(self, app: Any, names: Names) -> None:
        self._app, self._names = app, names

    def request(self, method: str, path: str, body: Any = None) -> Any:
        reply = self._app.request(method, path, self._names.new(body))
        return replace(reply, body=self._names.old(reply.body))


class _Seeding(_Renamed):
    """Used once, while the installation is filled."""

    def __init__(self, app: Any, names: Names, level: str, seed: int, plan: Plan) -> None:
        super().__init__(app, names)
        self._level, self._plan = level, plan
        # Its own generator, so that a second attempt at seeding builds the same installation.
        self._rng, self._spare = random.Random(f"{level}:{seed}:extra"), iter(plan.spare)

    def register(self, *account: str) -> None:
        """Things made and deleted before anything else move all later ids."""
        self._app.register(*account)
        projects, tasks, filters = self._plan.shift
        made = [self._put("/projects", {"title": "x"}) for _ in range(projects)]
        for _ in range(tasks):
            self._put(f"/projects/{made[0]}/tasks", {"title": "x"})
        saved = [self._put("/filters", {"title": "x", "filters": {"filter": "done = false"}})
                 for _ in range(filters)]
        for path in [f"/filters/{n}" for n in saved] + [f"/projects/{n}" for n in made]:
            self._sent("DELETE", path)

    def request(self, method: str, path: str, body: Any = None) -> Any:
        """In the smaller worlds unrelated entries stand between the original ones."""
        if self._plan.spare and self._level != "hard" and method == "PUT" \
                and path.endswith(("/tasks", "/buckets")):
            for _ in range(self._rng.randint(0, 2)):
                self.unrelated(path)
        return super().request(method, path, body)

    def unrelated(self, path: str) -> None:
        body = {"title": next(self._spare)}
        if self._level == "easy":  # outside what this customer asks for
            body["due_date"] = f"2027-{self._rng.randint(5, 9):02}-11T12:00:00Z"
        self._put(path, body)

    def after(self, refs: Mapping[str, Any]) -> None:
        """The hard world counts its first tasks, so there the others come last."""
        if self._level == "hard" and self._plan.spare:
            for _ in range(self._rng.randint(0, 15)):
                self.unrelated(f"/projects/{refs['project']}/tasks")

    def _sent(self, method: str, path: str, body: Any = None) -> Any:
        reply = self._app.request(method, path, body)
        if reply.status not in (200, 201):
            raise RuntimeError(f"seeding: HTTP {reply.status}")
        return reply.body

    def _put(self, path: str, body: Any) -> int:
        return self._sent("PUT", path, body)["id"]


def variant(level: str, seed: int) -> World:
    world, plan = TASKS[level].world, make_plan(level, seed)
    names = Names(plan.names)

    def seeded(app: Any) -> Any:
        seeding = _Seeding(app, names, level, seed, plan)
        refs = world.seed(seeding)
        seeding.after(refs)
        return refs

    def facts(refs: Any) -> Any:
        return {key: (lambda value, agrees=agrees: agrees(names.old(value)))
                for key, agrees in world.facts(refs).items()}

    return replace(
        world, case_id="case-task", seed=seeded, facts=facts,
        complaint=names.sentence(world.complaint.replace("#25", f"#{plan.number}")),
        customer_facts=tuple(map(names.sentence, world.customer_facts)),
        probe=lambda app, refs: world.probe(_Renamed(app, names), refs),
        recurs=world.recurs and (lambda app, refs: world.recurs(_Renamed(app, names), refs)))
