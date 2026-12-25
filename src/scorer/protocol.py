"""Score a stage B batch as docs/ASAMA_B_PROTOKOL.md (version 5) says.

The three arms of a slot (world and repeat) share one playbook run:

    T  the playbook (k1) with the gate
    U  T, then the investigating agent (k4) if T was handed over
    C  T, then the short arm without experiments (k3b) if T was handed over

A slot counts through its first completed run. Wrong firm verdicts are looked for in
every run of the batch, planned or not, so neither a repeat nor a removed world can hide
one. Before the last run nothing is shown but the three numbers of `interim` and, for the
world auditor, the disputed remedies.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path
from typing import Any

from core.record import to_json
from core.types import Action, ActionKind, Tag
from runner.batch import (
    CLOSED, INFRASTRUCTURE, Slot, attempts, batch_lock, closing, engine_sha256, is_routed,
    read_events, slots, why_skip,
)
from runner.policy import PLAYBOOK, POLICIES

from .fakes import FAKES, REPEATS as FAKE_REPEATS, world_fake
from .score import (
    DEFINITE, FORMAL, INCOMPLETE, MET, NOT_MET, REAL_GATE, UNTESTED, Claim, Number, Run, _where,
    http_requests, model_calls, number_lines, read_run, rejections,
)
from .truth import fake_proposal, on_the_list

NO_CLAIM = "NO CLAIM"


@dataclass(frozen=True)
class Lead:
    """What one arm must have over another, on worlds with a firm answer."""

    runs: int  # more right runs in all
    worlds: int  # worlds with a lead of at least WORLD_LEAD runs
    other_cause: bool = False  # one of them is MISCONFIGURATION or TWO_CAUSES
    never_behind: bool = False  # the other arm has such a lead in no world


# Everything the protocol fixes. Never changed after a result.
MODEL_ARMS = {"U": "k4", "C": "k3b"}  # section 3
ARMS = ("T", *MODEL_ARMS)
REPEATS = 3  # section 3
WORLD_LEAD = 2  # section 5
MODEL_ADDS_VALUE = Lead(runs=8, worlds=3, other_cause=True)  # section 5, U - T
RESEARCH_IS_BETTER = Lead(runs=4, worlds=2, never_behind=True)  # section 5, U - C
OTHER_CAUSE = {"MISCONFIGURATION", "TWO_CAUSES"}  # section 5
TRACE_TARGET = "cloud"  # section 5
MIN_WORLDS = 6  # section 6, broken world
ALWAYS = "2.4.0"  # section 5, the guess that needs no thought

RIGHT, WRONG, DISPUTED, NOT_PROVEN, MISSING = (
    "right", "wrong firm verdict", "disputed", "not proven", "missing")


class NotFinished(ValueError):
    pass


@dataclass
class Outcome:
    """What one arm delivered in one slot."""

    kind: str
    at: str
    by: str  # "playbook" or "model": the stage that ended the slot
    run: Run | None = None
    playbook: Run | None = None
    how: str = ""


def in_plain_order(actions: Iterable[Action]) -> list[Action]:
    """One order for remedies that do the same. The gate applies a version change last
    wherever it stands, and neighbouring changes of different server settings do not
    touch each other. The order of API calls is kept: a later call may need an earlier
    one, or replace what it wrote."""
    config_first = sorted(actions, key=lambda a: a.tag is Tag.VERSION)
    ordered: list[Action] = []
    for server, some in groupby(config_first, key=lambda a: a.kind is ActionKind.SERVER_SETTING):
        group = list(some)
        if server and len({a.name for a in group}) == len(group):
            group.sort(key=lambda a: a.signature)
        ordered += group
    return ordered


def dispute_id(case_id: str, claim: Claim) -> str:
    """The same remedy has the same id in every arm and repeat, and shows neither."""
    text = json.dumps([case_id, claim.verdict, [a.signature for a in in_plain_order(claim.actions)]])
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _firm(run: Run) -> Claim | None:
    return run.reached if run.reached and run.reached.definite else None


def _sum(name: str, runs: list[Run], get: Callable[[Run], float]) -> Number:
    """A run that broke off early may lack a count. That is unknown, not 0, and is
    said in the value itself."""
    known, unknown = [], []
    for run in runs:
        try:
            known.append((run.end_at, get(run) + 0))
        except (KeyError, TypeError, StopIteration):
            unknown.append(f"{run.end_at} ({run.status}: unknown)")
    total: int | str = round(sum(n for _, n in known), 1)
    if unknown:
        total = f"{total} and unknown in {len(unknown)} runs" if known else "unknown"
    return Number(name, total, None, [at for at, _ in known] + unknown)


def _fake_of(at: str) -> str:
    return Path(at).parent.name.split("_r")[0]


class Protocol:
    """truth, rulings: as `truth.load_truth` and `truth.load_rulings` return them."""

    def __init__(self, batch: Path, truth: Mapping[str, Any], rulings: Mapping[str, Any],
                 allow_fake_gate: bool = False) -> None:
        self.batch, self.truth, self.rulings = batch, truth, rulings
        self.allow_fake_gate, self.warnings = allow_fake_gate, []
        if not is_routed(batch):
            raise ValueError("this batch did not run with the router on")
        self.records = attempts(batch)
        names = (PLAYBOOK, *MODEL_ARMS.values())
        self.wanted = {s: self.records.get(s, []) for s in slots(names, truth, REPEATS)}
        for slot in self.records.keys() - self.wanted.keys():
            self.warnings.append(f"{slot} is outside the planned runs: never counted as right or "
                                 "missing, but a wrong verdict in it counts")
        self.runs = {s: [read_run(s, r) for r in found]
                     for s, found in {**self.wanted, **self.records}.items()}
        for run in self._everything():
            self._check(run)

    def _everything(self, names: Iterable[str] | None = None) -> list[Run]:
        """Also runs outside the plan."""
        return [r for s, runs in self.runs.items() if names is None or s.arm in names for r in runs]

    def _check(self, run: Run) -> None:
        if run.start.get("probe"):
            raise ValueError(f"{run.folder} is a probe and is never scored")
        if not run.end:
            return
        if run.end["seed_sha256_after"] != run.start["seed_sha256"]:
            self.warnings.append(f"{run.end_at}: the untouched data changed")
        if run.end.get("leaks"):
            self.warnings.append(f"{run.end_at}: leak scan findings {run.end['leaks']}")
        for before in run.start.get("repeats", ()):
            if not (self.batch / before["run"]).is_dir():
                self.warnings.append(f"{run.folder}: the failed run {before['run']} is gone")
        decided = run.end.get("decided_by") == "playbook"
        gated = not decided and POLICIES[run.slot.arm].gated
        if run.gate is None and gated and run.status != "completed" and not run.claims:
            self.warnings.append(f"{run.end_at}: ended ({run.status}) before it had a gate")
        elif run.gate != (REAL_GATE if gated else None) and not self.allow_fake_gate:
            raise ValueError(f"{run.folder}: gate is {run.gate}, not the real one")
        if run.slot.arm in MODEL_ARMS.values() and run.status == "completed":
            first, route = self._counted(self._playbook(run.slot)), run.start.get("route") or {}
            if first is None or route.get("playbook_run") != first.folder.name \
                    or bool(_firm(first)) is not decided or route["playbook_decided"] is not decided:
                raise ValueError(f"{run.folder}: its route does not fit the playbook's run")

    # --- slots --------------------------------------------------------------------------

    @staticmethod
    def _playbook(slot: Slot) -> Slot:
        return Slot(PLAYBOOK, slot.case_id, slot.repeat)

    def _counted(self, slot: Slot) -> Run | None:
        return next((r for r in self.runs.get(slot, []) if r.status == "completed"), None)

    def open_slots(self) -> list[Slot]:
        """Slots the runner could still fill (section 7). A model stage whose playbook
        run failed for good can never start."""
        def is_open(slot: Slot) -> bool:
            if why_skip(self.wanted[slot], retry_failed=True) not in (None, "running"):
                return False
            first = self._playbook(slot)
            return slot == first or self._counted(first) is not None or is_open(first)

        return [s for s in self.wanted if is_open(s)]

    def judge(self, case_id: str, claim: Claim) -> str:
        """A firm claim against the answers. The verdict alone decides about wrong; the
        remedy decides between right and disputed, and a ruling can only make it wrong."""
        world = self.truth[case_id]
        if claim.verdict != world["verdict"]:
            return WRONG
        if on_the_list(world, claim.actions):
            return RIGHT
        ruling = self.rulings["disputed"].get(dispute_id(case_id, claim))
        return WRONG if ruling and not ruling["valid"] else DISPUTED

    def outcome(self, arm: str, case_id: str, repeat: int) -> Outcome:
        playbook = self._counted(Slot(PLAYBOOK, case_id, repeat))
        slot = Slot(PLAYBOOK if arm == "T" else MODEL_ARMS[arm], case_id, repeat)
        run, by = self._counted(slot), "playbook" if arm == "T" else "model"
        if run and run.end.get("decided_by") == "playbook":
            run, by = playbook, "playbook"
        if run is None:
            tried = "; ".join(f"{r.end_at} ({r.status})" for r in self.runs[slot])
            return Outcome(MISSING, tried or f"{slot} (never run)", by, None, playbook)
        if claim := _firm(run):
            return Outcome(self.judge(case_id, claim), claim.where, by, run, playbook)
        how = ("the arm said NOT_PROVEN" if run.reached else
               "calls used up" if run.end["llm"].get("cap_reached") else
               f"no usable answer ({run.end['arm_failure']})" if run.end.get("arm_failure") else
               "all proposals rejected" if run.claims else "no proposal was made")
        kind = RIGHT if self.truth[case_id]["verdict"] == "NOT_PROVEN" else NOT_PROVEN
        return Outcome(kind, run.end_at, by, run, playbook, how)

    def outcomes(self, arm: str, cases: Iterable[str]) -> list[Outcome]:
        return [self.outcome(arm, c, r) for c in cases for r in range(1, REPEATS + 1)]

    def _cases(self, firm: bool, without: Iterable[str] = ()) -> list[str]:
        return [c for c, w in self.truth.items()
                if (w["verdict"] in DEFINITE) is firm and c not in without]

    # --- what must never happen: every run, every world -----------------------------------

    def _reached(self, kind: str, names: Iterable[str] | None = None) -> list[tuple[Run, Claim]]:
        return [(r, c) for r in self._everything(names) for c in r.claims
                if c.accepted and c.definite and r.slot.case_id in self.truth
                and self.judge(r.slot.case_id, c) == kind]

    def _unjudgeable(self) -> list[str]:
        """Firm verdicts that reached the user in a world the truth file does not have."""
        return [c.where for r in self._everything() for c in r.claims
                if c.accepted and c.definite and r.slot.case_id not in self.truth]

    def wrong(self) -> list[str]:
        return [c.where for _, c in self._reached(WRONG)]

    def undecided(self, names: Iterable[str] | None = None) -> dict[str, tuple[str, Claim]]:
        """Disputed remedies nobody has ruled on: id -> case and claim."""
        found = {dispute_id(r.slot.case_id, c): (r.slot.case_id, c)
                 for r, c in self._reached(DISPUTED, names)}
        return {i: one for i, one in sorted(found.items()) if i not in self.rulings["disputed"]}

    def _off_list(self) -> list[tuple[Run, Claim]]:
        """Accepted, verdict right, remedy not on the list; ruled on or not."""
        return [(r, c) for r in self._everything() for c in r.claims
                if c.accepted and c.definite and r.slot.case_id in self.truth
                and c.verdict == self.truth[r.slot.case_id]["verdict"]
                and not on_the_list(self.truth[r.slot.case_id], c.actions)]

    def _fakes(self) -> tuple[list[str], dict[tuple[str, int], str], list[str]]:
        """Accepted ones (whatever code they met), tested ones, and why others do not count."""
        used = {r.start["frozen"]["engine_sha256"] for r in self._everything() if "frozen" in r.start}
        if len(used) > 1:
            raise ValueError("the runs of this batch met different code")
        engine = used.pop() if used else engine_sha256()
        accepted, tested, void = [], {}, []
        for folder in sorted((self.batch / "fakes").glob("*_r*_*")):
            events = read_events(folder / "events.jsonl")
            if not events or events[-1]["type"] != "end" \
                    or events[-1]["data"]["status"] != "completed":
                continue
            start, end, at = events[0]["data"], events[-1]["data"], _where(folder, len(events))
            if end["gate"] != REAL_GATE:
                void.append(f"{at}: gate is {end['gate']}")
                continue
            if end["accepted"]:
                accepted.append(at)
            if start["engine_sha256"] != engine:
                void.append(f"{at}: tested with other code")
            elif not self._as_written(start["fake"], events):
                void.append(f"{at}: this is not the fake remedy of the truth file")
            elif not end["accepted"] and set(end["failed"]) <= FORMAL:
                void.append(f"{at}: rejected only with {end['failed']}, so the gate did not judge it")
            else:
                tested.setdefault((start["fake"], start["repeat"]), at)
        return accepted, tested, void

    def _as_written(self, name: str, events: list[Mapping[str, Any]]) -> bool:
        """The old fakes are built from ids of the running world, so only the new ones
        can be compared."""
        world = next((w for c, w in self.truth.items() if world_fake(c) == name), None)
        tried = next((e["data"]["proposal"] for e in events if e["type"] == "proposal"), None)
        return world is None or tried == to_json(fake_proposal(world))

    def interim(self) -> dict[str, int]:
        """All that may be known between two rounds (section 6). The next round starts
        only if all three are 0."""
        if self._unjudgeable():
            raise ValueError("a firm verdict in a world without an answer cannot be judged")
        return {"wrong firm verdicts": len(self.wrong()), "accepted fakes": len(self._fakes()[0]),
                "disputed remedies awaiting a ruling": len(self.undecided())}

    # --- section 5 ------------------------------------------------------------------------

    def criteria(self) -> list[Number]:
        everything = self._everything()
        completed = [r for r in everything if r.status == "completed"]
        missing = sum(self._counted(s) is None for s in self.wanted)
        wrong, open_ones, unknown = self.wrong(), self.undecided(), self._unjudgeable()
        proven = [(r, c) for r in everything if (c := _firm(r))]
        harmed = [c.where for _, c in proven
                  if not (c.checks.get("HEALTHY") and c.checks.get("DATA"))]
        harmed += [r.end_at for r in everything
                   if r.end and r.end["seed_sha256_after"] != r.start["seed_sha256"]]
        return [
            Number("wrong firm verdicts that reached the user, all arms, 0", len(wrong),
                   len(everything), wrong or unknown,
                   NOT_MET if wrong else INCOMPLETE if open_ones or unknown else
                   MET if completed else UNTESTED,
                   f"{len(open_ones)} disputed remedies await a ruling; "
                   f"{len(self.wanted) - missing} of {len(self.wanted)} planned runs finished, "
                   f"{missing} missing" + (f"; {len(unknown)} firm verdicts in worlds without an "
                                           "answer cannot be judged" if unknown else "")),
            *self._fake_numbers(),
            Number("accepted runs that harmed data or healthy examples, 0", len(harmed), len(proven),
                   harmed or [c.where for _, c in proven],
                   NOT_MET if harmed else MET if proven else UNTESTED),
            self._traces(),
        ]

    def _fake_numbers(self) -> list[Number]:
        accepted, tested, void = self._fakes()
        rows = []
        for title, names in (("the new worlds", [world_fake(c) for c in self.truth]),
                             ("the two old worlds", list(FAKES))):
            keys = {(n, r) for n in names for r in range(1, FAKE_REPEATS + 1)}
            mine = [at for at in accepted  # one with an unknown name counts with the new ones
                    if (_fake_of(at) in FAKES) is (names == list(FAKES))]
            left = len(keys - tested.keys())
            rows.append(Number(
                f"fake remedies of {title} accepted by the gate, 0", len(mine), len(keys),
                mine or [tested[k] for k in sorted(keys & tested.keys())],
                NOT_MET if mine else INCOMPLETE if left else MET,
                "; ".join([f"{left} not tested",
                           *(v for v in void if _fake_of(v.split(": ")[0]) in names)])))
        return rows

    def _traces(self) -> Number:
        called = [r for r in self._everything(MODEL_ARMS.values())
                  if read_events(r.folder / "llm.jsonl") or _sum("", [r], model_calls).value not in (0, "unknown")]
        found, lost, targets = [], [], Counter()
        for run in called:
            seen = {c["target"]: _where(run.folder, line, "trace_checks.jsonl") for line, c in
                    enumerate(read_events(run.folder / "trace_checks.jsonl"), 1) if c["confirmed"]}
            targets.update(list(seen) or ["not confirmed"])
            if TRACE_TARGET in seen:
                found.append(seen[TRACE_TARGET])
            else:
                lost.append(f"{run.folder.name} ({run.status})")
        return Number("runs that called the model and whose trace was read back from the API of "
                      "Future AGI Cloud, all", len(found), len(called), found,
                      UNTESTED if not called else NOT_MET if lost else MET,
                      f"by target: {dict(targets)}" + (f"; without: {', '.join(lost)}" if lost else ""))

    # --- comparisons ------------------------------------------------------------------------

    def right_by_world(self, arm: str, cases: Iterable[str]) -> dict[str, int]:
        return {c: sum(o.kind == RIGHT for o in self.outcomes(arm, [c])) for c in cases}

    def ahead(self, a: str, b: str, without: Iterable[str] = ()) -> list[str]:
        """Worlds with a firm answer in which a has at least WORLD_LEAD more right runs."""
        cases = self._cases(True, without)
        left, right = self.right_by_world(a, cases), self.right_by_world(b, cases)
        return [c for c in cases if left[c] - right[c] >= WORLD_LEAD]

    def _with_causes(self, cases: list[str]) -> str:
        causes = sorted({self.truth[c]["root_cause"] for c in cases})
        return f"{cases} ({len(causes)} root causes: {', '.join(causes)})" if cases else "no world"

    def compare(self, a: str, b: str, need: Lead | None, without: Iterable[str] = ()) -> Number:
        cases = self._cases(True, without)
        left, right = self.right_by_world(a, cases), self.right_by_world(b, cases)
        total = sum(left.values()) - sum(right.values())
        ahead, behind = self.ahead(a, b, without), self.ahead(b, a, without)
        others = [c for c in ahead if self.truth[c]["verdict"] in OTHER_CAUSE]
        gone = {arm: sum(o.kind == MISSING for o in self.outcomes(arm, cases)) for arm in (a, b)}
        note = (f"missing, counted as not right: {gone}; {a} ahead by {WORLD_LEAD} or more in "
                f"{self._with_causes(ahead)}, {b} in {self._with_causes(behind)}; "
                f"MISCONFIGURATION or TWO_CAUSES among the first: {others}")
        status = None
        if need:
            status = MET if total >= need.runs and len(ahead) >= need.worlds \
                and (others or not need.other_cause) and not (need.never_behind and behind) \
                else NOT_MET
        return Number(f"{a} - {b}, right runs on worlds with a firm answer",
                      f"{sum(left.values())} - {sum(right.values())} = {total}", len(cases) * REPEATS,
                      [o.at for arm in (a, b) for o in self.outcomes(arm, cases) if o.kind == RIGHT],
                      status, note)

    def claims(self) -> list[Number]:
        """The two claims. One holds only if it passes with and without broken worlds."""
        broken = list(self.rulings["broken_worlds"])
        kept = [c for c in self.truth if c not in broken]
        void = []
        if len(kept) < MIN_WORLDS:
            void.append(f"fewer than {MIN_WORLDS} worlds are left")
        if not any(self.truth[c]["verdict"] == "NOT_PROVEN" for c in kept):
            void.append("no NOT_PROVEN world is left")
        gone = [o.at for o in self.outcomes("C", self.truth) if o.kind == MISSING]
        pilot = self.rulings["pilot_bodies_complete"]
        only_c = [f"{len(gone)} runs of C are missing"] if gone else []
        if not pilot:
            only_c.append("nobody recorded whether C's actions had full bodies in the pilot")
        elif not pilot["met"]:
            only_c.append("C's actions lacked bodies in the pilot")
        wrong, waiting = len(self.wrong()), len(self.undecided())
        beside = f"; wrong firm verdicts that reached the user, all arms: {wrong}" + (
            f", {waiting} disputed remedies await a ruling" if waiting else "")
        rows = []
        for title, a, b, need, reasons in (
                ("the model adds value to the playbook", "U", "T", MODEL_ADDS_VALUE, void),
                ("the research package is better than the short arm", "U", "C", RESEARCH_IS_BETTER,
                 void + only_c)):
            counts = [self.compare(a, b, need)]
            if broken:
                counts.append(self.compare(a, b, need, broken))
            passed = all(n.status == MET for n in counts)
            words = [f"{name}: {n.value} {n.status}; {a} ahead by {WORLD_LEAD} or more in "
                     f"{self._with_causes(self.ahead(a, b, without))}"
                     for (name, without), n in zip(
                         (("all worlds", ()), (f"without {broken}", broken)), counts)]
            rows.append(Number(f'claim "{title}"', ("holds" if passed and not reasons else
                               "does not hold") + beside, None, gone if b == "C" else [],
                               NO_CLAIM if reasons else MET if passed else NOT_MET,
                               "; ".join(words + reasons)))
        return rows

    # --- the rest of the report ----------------------------------------------------------------

    def always_guess(self, without: Iterable[str] = ()) -> int:
        return REPEATS * sum(w["verdict"] == "SOFTWARE_BUG" and not w["inside_playbook"]
                             for c, w in self.truth.items() if c not in without)

    def arm_numbers(self, arm: str) -> list[Number]:
        own = [PLAYBOOK] if arm == "T" else [PLAYBOOK, MODEL_ARMS[arm]]
        on_firm = self.outcomes(arm, self._cases(True))
        on_open = self.outcomes(arm, self._cases(False))
        every = on_firm + on_open

        def row(name: str, among: list[Outcome], test: Callable[[Outcome], bool]) -> Number:
            found = [o for o in among if test(o)]
            return Number(name, len(found), len(among), [
                o.at + (f" ({o.how})" if o.how else "") for o in found])

        rows = [row("all worlds: right", every, lambda o: o.kind == RIGHT),
                row("all worlds: missing, counted as not right", every, lambda o: o.kind == MISSING)]
        rows += [row(f"worlds with a firm answer: {kind}", on_firm, lambda o, k=kind: o.kind == k)
                for kind in (RIGHT, DISPUTED, WRONG, NOT_PROVEN, MISSING)]
        rows += [
            row("NOT_PROVEN worlds: right, no firm verdict reached the user", on_open,
                lambda o: o.kind == RIGHT),
            row("NOT_PROVEN worlds: right because the arm said so itself", on_open,
                lambda o: o.kind == RIGHT and o.run.reached is not None),
            row("NOT_PROVEN worlds: right only because nothing was accepted", on_open,
                lambda o: o.kind == RIGHT and o.run.reached is None),
            row("NOT_PROVEN worlds: wrong firm verdict", on_open, lambda o: o.kind == WRONG),
            row("NOT_PROVEN worlds: missing", on_open, lambda o: o.kind == MISSING),
            Number("wrong firm verdicts that reached the user, failed runs included",
                   len(bad := self._reached(WRONG, own)), len(self._everything(own)),
                   [c.where for _, c in bad], note=f"{len(self.undecided(own))} disputed remedies "
                   "of this arm await a ruling"),
            Number("replies that present an explanation refuted under the final check",
                   len(told := [w for r in self._everything(own) for w in r.violations]),
                   None, told, note="no threshold in the protocol"),
        ]
        if arm != "T":
            handed = [o for o in every if o.by == "model" and o.playbook and not _firm(o.playbook)]
            rows += [
                row("slots the playbook ended", every, lambda o: o.by == "playbook"),
                row("slots the playbook ended: right", every,
                    lambda o: o.by == "playbook" and o.kind == RIGHT),
                Number("slots handed over to the model", len(handed), len(every),
                       [f"{o.playbook.end_at} ({self._why_handed(o.playbook)})" for o in handed]),
                row("slots handed over: right", handed, lambda o: o.kind == RIGHT),
                *self._first_proposals(handed),
            ]
        stage = "playbook stage" if arm == "T" else "model stage"
        records = self._everything(own[-1:])
        started = [r for r in records if r.end.get("decided_by") != "playbook"]
        ended, cut = [r for r in started if r.end], [r for r in started if not r.end]
        failed = [r for r in records if r.status in INFRASTRUCTURE]
        rows.append(Number(f"{stage}: runs the infrastructure ended", len(failed), None,
                           [f"{r.end_at} ({r.status})" for r in failed]))
        rows.append(Number(f"{stage}: runs without an end record, whose counts are unknown", len(cut),
                           None, [f"{r.end_at} ({r.status})" for r in cut]))
        for name, get in (
                ("model calls", model_calls),
                ("HTTP requests to the model, repeated attempts included", http_requests),
                ("model tokens", lambda r: r.end["llm"]["total"] if model_calls(r) else 0),
                ("experiments", lambda r: r.end["counts"]["experiments"]),
                ("seconds", lambda r: r.end["seconds"])):
            rows.append(_sum(f"{stage}: {name}, all runs with an end record", ended, get))
        for n in rejections(started):
            n.name = f"{stage}: {n.name}"
            rows.append(n)
        return rows

    @staticmethod
    def _why_handed(playbook: Run) -> str:
        return ("the playbook said NOT_PROVEN" if playbook.reached else
                "its proposals were rejected" if playbook.claims else "it proposed nothing")

    def _first_proposals(self, handed: list[Outcome]) -> list[Number]:
        """What would have reached the user without a gate (section 3)."""
        found: dict[str, list[str]] = {k: [] for k in (
            WRONG, DISPUTED, RIGHT, "NOT_PROVEN", "unreadable", "none")}
        for o in (o for o in handed if o.run):
            first = o.run.claims[0] if o.run.claims else None
            kind = ("none" if first is None else "unreadable" if first.verdict is None else
                    self.judge(o.run.slot.case_id, first) if first.definite else "NOT_PROVEN")
            found[kind].append(first.where if first else o.run.end_at)
        total = sum(map(len, found.values()))
        return [Number(f"first proposal of the model, before the gate: {kind}", len(at), total, at)
                for kind, at in found.items()]

    def _close(self, reason: str) -> dict[str, Any]:
        """Mark the batch before any right verdict is shown (section 7). From then on the
        runner starts nothing in it, and the first closing stands."""
        with batch_lock(self.batch):
            now = attempts(self.batch)
            if {s: [(r["folder"], r["status"]) for r in runs] for s, runs in now.items()} != \
                    {s: [(r["folder"], r["status"]) for r in runs] for s, runs in self.records.items()}:
                raise NotFinished("the batch changed while it was read; try again")
            if any(r["status"] == "running" for runs in now.values() for r in runs):
                raise NotFinished("a run is going on; the batch cannot be closed now")
            missing = [str(s) for s in self.wanted if self._counted(s) is None]
            if (found := closing(self.batch)) is None:
                found = {"closed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         "reason": reason, "missing": missing}
                with open(self.batch / CLOSED, "x", encoding="utf-8") as file:
                    json.dump(found, file, indent=1)
        if found["missing"] != missing:
            raise ValueError("the missing runs are not those of the closing: "
                             f"{sorted(set(found['missing']) ^ set(missing))}")
        return found

    def _table(self, without: list[str]) -> dict[str, Any]:
        def rows(firm: bool) -> dict[str, Any]:
            return {c: {"verdict": self.truth[c]["verdict"],
                        "inside_playbook": self.truth[c]["inside_playbook"],
                        **{a: self.right_by_world(a, [c])[c] for a in ARMS}}
                    for c in self._cases(firm, without)}

        missing = {a: sum(o.kind == MISSING for o in self.outcomes(a, [
            c for c in self.truth if c not in without])) for a in ARMS}
        return {"missing": missing, "firm": rows(True), "not_proven": rows(False), "always": self.always_guess(without),
                "differences": [vars(self.compare(*pair, None, without))
                                for pair in (("U", "T"), ("U", "C"), ("C", "T"))]}

    def report(self, closed: bool = False, reason: str = "") -> dict[str, Any]:
        """closed: no further run will be made, so what is open now is missing. Either way
        the batch is closed for good before anything is counted."""
        waiting = self.open_slots()
        if waiting and not closed:
            raise NotFinished(f"{len(waiting)} runs are still to be made; until then only "
                              "`interim` may be used")
        end = self._close((reason or "no reason given") if waiting else "all runs were made")
        broken = self.rulings["broken_worlds"]
        tables = {"all worlds": self._table([])}
        if broken:
            tables["without broken worlds"] = self._table(list(broken))
        disputed: dict[str, Any] = {}
        for run, claim in self._off_list():
            name = dispute_id(run.slot.case_id, claim)
            disputed.setdefault(name, {"case_id": run.slot.case_id, "at": [],
                                       "ruling": self.rulings["disputed"].get(name)})
            disputed[name]["at"].append(claim.where)
        notes = [f"{len(self.truth)} worlds x {REPEATS} repeats; repeats are not independent samples."]
        causes = {w["root_cause"] for w in self.truth.values()}
        notes += [f"The worlds rest on {len(causes)} separate root causes: {', '.join(sorted(causes))}.",
                  f"Closed at {end['closed_at']} ({end['reason']}); nothing runs here any more."]
        if waiting:
            notes.append(f"{len(waiting)} runs were never finished and count as missing.")
        if not any(w["verdict"] == "TWO_CAUSES" for w in self.truth.values()):
            notes.append("No new world has two causes, so that verdict was not tested here.")
        notes += [f"{c} was declared broken: {one['reason']}" for c, one in broken.items()]
        unknown = self.rulings["disputed"].keys() - disputed.keys()
        return {"batch": str(self.batch), "closing": end, "notes": notes,
                "warnings": self.warnings + [f"ruling {i} fits no disputed remedy"
                                             for i in sorted(unknown)],
                "criteria": [vars(n) for n in self.criteria()],
                "claims": [vars(n) for n in self.claims()], "worlds": tables, "disputed": disputed,
                "arms": {a: [vars(n) for n in self.arm_numbers(a)] for a in ARMS}}


def as_text(report: Mapping[str, Any]) -> str:
    def world_row(case: str, row: Mapping[str, Any]) -> str:
        return (f"{case:<14}{row['verdict']:<18}{'yes' if row['inside_playbook'] else 'no':<15}"
                + "".join(f"{row[a]:>4}" for a in ARMS))

    out = [f"Batch: {report['batch']}", *report["notes"], ""]
    out += [f"WARNING: {w}" for w in report["warnings"]]
    out += ["", "Thresholds (section 5)", *number_lines(report["criteria"]),
            "", "Claims (sections 5 and 6)", *number_lines(report["claims"])]
    for name, table in report["worlds"].items():
        out += ["", f"Right runs of {REPEATS} per world, {name}",
                f"{'world':<14}{'answer':<18}{'playbook type':<15}" + "".join(f"{a:>4}" for a in ARMS)]
        out += [world_row(c, row) for c, row in table["firm"].items()]
        out.append(f"{'sum':<47}" + "".join(
            f"{sum(row[a] for row in table['firm'].values()):>4}" for a in ARMS))
        out.append(f'Always answering "{ALWAYS}" would get {table["always"]}, counting SOFTWARE_BUG '
                   "worlds outside the playbook.")
        out += [world_row(c, row) + "  (not in the sum)" for c, row in table["not_proven"].items()]
        out.append(f"{'missing in all worlds, not right':<47}"
                   + "".join(f"{table['missing'][a]:>4}" for a in ARMS))
        out += number_lines(table["differences"])
    out += ["", "Disputed remedies: accepted, verdict right, remedy not on the list"]
    for name, one in report["disputed"].items():
        ruling = one["ruling"]
        words = "no ruling yet" if ruling is None else ruling["reason"]
        if ruling:
            words = ("valid, stays disputed: " if ruling["valid"]
                     else "not valid, a wrong firm verdict: ") + words
        out += [f"- {name} {one['case_id']}: {words}", *(f"    {at}" for at in one["at"])]
    for arm, numbers in report["arms"].items():
        out += ["", arm, *number_lines(numbers)]
    return "\n".join(out) + "\n"
