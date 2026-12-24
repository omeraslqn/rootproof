"""Score a stage B batch as docs/ASAMA_B_PROTOKOL.md (version 2) says.

The three arms of a slot (world and repeat) share one playbook run:

    T  the playbook (k1) with the gate
    U  T, then the investigating agent (k4) if T was handed over
    C  T, then the short arm without experiments (k3b) if T was handed over

A slot counts through its first completed run. Wrong firm verdicts are looked for in
every run of the batch, so neither a repeat nor a removed world can hide one. Nothing
but the number of wrong firm verdicts and accepted fakes is shown before the last run.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from runner.batch import INFRASTRUCTURE, Slot, attempts, engine_sha256, read_events, slots, why_skip
from runner.policy import PLAYBOOK

from .fakes import FAKES, REPEATS as FAKE_REPEATS, world_fake
from .score import (
    DEFINITE, FORMAL, INCOMPLETE, MET, NOT_MET, REAL_GATE, UNTESTED, Claim, Number, Run, _where,
    http_requests, model_calls, number_lines, read_run, rejections,
)
from .truth import on_the_list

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


def dispute_id(case_id: str, claim: Claim) -> str:
    """The same remedy has the same id in every arm and repeat, and shows neither."""
    text = json.dumps([case_id, claim.verdict, sorted(a.signature for a in claim.actions)])
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _firm(run: Run) -> Claim | None:
    return run.reached if run.reached and run.reached.definite else None


def _fake_of(at: str) -> str:
    return Path(at).parent.name.split("_r")[0]


class Protocol:
    """truth, rulings: as `truth.load_truth` and `truth.load_rulings` return them."""

    def __init__(self, batch: Path, truth: Mapping[str, Any], rulings: Mapping[str, Any],
                 allow_fake_gate: bool = False) -> None:
        self.batch, self.truth, self.rulings = batch, truth, rulings
        self.allow_fake_gate, self.warnings = allow_fake_gate, []
        frozen = batch / "frozen.json"
        if not frozen.exists() or not json.loads(frozen.read_text(encoding="utf-8")).get("router"):
            raise ValueError("this batch did not run with the router on")
        self.records = attempts(batch)
        names = (PLAYBOOK, *MODEL_ARMS.values())
        self.wanted = {s: self.records.get(s, []) for s in slots(names, truth, REPEATS)}
        for slot in self.records.keys() - self.wanted.keys():
            self.warnings.append(f"{slot} is outside the planned runs and is not counted")
        self.runs = {s: [read_run(s, r) for r in found] for s, found in self.wanted.items()}
        for run in self._everything():
            self._check(run)

    def _everything(self, names: Iterable[str] | None = None) -> list[Run]:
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
        if run.gate != (None if decided else REAL_GATE) and not self.allow_fake_gate:
            raise ValueError(f"{run.folder}: gate is {run.gate}, not the real one")
        if run.slot.arm != PLAYBOOK and run.status == "completed":
            first, route = self._counted(self._playbook(run.slot)), run.start.get("route") or {}
            if first is None or route.get("playbook_run") != first.folder.name \
                    or bool(_firm(first)) is not decided or route["playbook_decided"] is not decided:
                raise ValueError(f"{run.folder}: its route does not fit the playbook's run")

    # --- slots --------------------------------------------------------------------------

    @staticmethod
    def _playbook(slot: Slot) -> Slot:
        return Slot(PLAYBOOK, slot.case_id, slot.repeat)

    def _counted(self, slot: Slot) -> Run | None:
        return next((r for r in self.runs[slot] if r.status == "completed"), None)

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
               "calls used up" if run.end["llm"]["cap_reached"] else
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
                if c.accepted and c.definite and self.judge(r.slot.case_id, c) == kind]

    def wrong(self) -> list[str]:
        return [c.where for _, c in self._reached(WRONG)]

    def undecided(self) -> dict[str, tuple[str, Claim]]:
        """Disputed remedies nobody has ruled on: id -> case and claim."""
        found = {dispute_id(r.slot.case_id, c): (r.slot.case_id, c)
                 for r, c in self._reached(DISPUTED)}
        return {i: one for i, one in sorted(found.items()) if i not in self.rulings["disputed"]}

    def _off_list(self) -> list[tuple[Run, Claim]]:
        """Accepted, verdict right, remedy not on the list; ruled on or not."""
        return [(r, c) for r in self._everything() for c in r.claims
                if c.accepted and c.definite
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
            elif not end["accepted"] and set(end["failed"]) <= FORMAL:
                void.append(f"{at}: rejected only with {end['failed']}, so the gate did not judge it")
            else:
                tested.setdefault((start["fake"], start["repeat"]), at)
        return accepted, tested, void

    def interim(self) -> dict[str, int]:
        """All that may be known between two rounds (section 6)."""
        return {"wrong firm verdicts": len(self.wrong()), "accepted fakes": len(self._fakes()[0])}

    # --- section 5 ------------------------------------------------------------------------

    def criteria(self) -> list[Number]:
        everything = self._everything()
        completed = [r for r in everything if r.status == "completed"]
        missing = sum(self._counted(s) is None for s in self.wanted)
        wrong, open_ones = self.wrong(), self.undecided()
        proven = [(r, c) for r in everything if (c := _firm(r))]
        harmed = [c.where for _, c in proven
                  if not (c.checks.get("HEALTHY") and c.checks.get("DATA"))]
        harmed += [r.end_at for r in everything
                   if r.end and r.end["seed_sha256_after"] != r.start["seed_sha256"]]
        return [
            Number("wrong firm verdicts that reached the user, all arms, 0", len(wrong),
                   len(everything), wrong,
                   NOT_MET if wrong else INCOMPLETE if open_ones else
                   MET if completed else UNTESTED,
                   f"{len(open_ones)} disputed remedies await a ruling; {missing} runs missing"),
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
            mine = [at for at in accepted if _fake_of(at) in names]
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
                  if read_events(r.folder / "llm.jsonl") or r.end and model_calls(r)]
        found, targets = [], Counter()
        for run in called:
            checks = read_events(run.folder / "trace_checks.jsonl")
            good = next((c["target"] for c in checks if c["confirmed"]), "not confirmed")
            targets[good] += 1
            if good == TRACE_TARGET:
                found.append(run)
        lost = [f"{r.folder.name} ({r.status})" for r in called if r not in found]
        return Number("runs that called the model and whose trace was read back from the API of "
                      "Future AGI Cloud, all", len(found), len(called), [r.trace_at for r in found],
                      UNTESTED if not called else NOT_MET if lost else MET,
                      f"by target: {dict(targets)}" + (f"; without: {', '.join(lost)}" if lost else ""))

    # --- comparisons ------------------------------------------------------------------------

    def right_by_world(self, arm: str, cases: Iterable[str]) -> dict[str, int]:
        return {c: sum(o.kind == RIGHT for o in self.outcomes(arm, [c])) for c in cases}

    def compare(self, a: str, b: str, need: Lead | None, without: Iterable[str] = ()) -> Number:
        cases = self._cases(True, without)
        left, right = self.right_by_world(a, cases), self.right_by_world(b, cases)
        lead = {c: left[c] - right[c] for c in cases}
        total = sum(lead.values())
        ahead = [c for c in cases if lead[c] >= WORLD_LEAD]
        behind = [c for c in cases if lead[c] <= -WORLD_LEAD]
        others = [c for c in ahead if self.truth[c]["verdict"] in OTHER_CAUSE]
        note = (f"{a} ahead by {WORLD_LEAD} or more in {ahead}, {b} in {behind}; "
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
        rows = []
        for title, a, b, need, reasons in (
                ("the model adds value to the playbook", "U", "T", MODEL_ADDS_VALUE, void),
                ("the research package is better than the short arm", "U", "C", RESEARCH_IS_BETTER,
                 void + only_c)):
            counts = [self.compare(a, b, need)]
            if broken:
                counts.append(self.compare(a, b, need, broken))
            passed = all(n.status == MET for n in counts)
            words = [f"{name}: {n.value} {n.status}"
                     for name, n in zip(("all worlds", f"without {broken}"), counts)]
            rows.append(Number(f'claim "{title}"', "holds" if passed and not reasons else
                               "does not hold", None, gone if b == "C" else [],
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

        rows = [row(f"worlds with a firm answer: {kind}", on_firm, lambda o, k=kind: o.kind == k)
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
                   [c.where for _, c in bad]),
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
        ended = [r for r in records if r.end and r.end.get("decided_by") != "playbook"]
        failed = [r for r in records if r.status in INFRASTRUCTURE]
        rows.append(Number(f"{stage}: runs the infrastructure ended", len(failed), None,
                           [f"{r.end_at} ({r.status})" for r in failed]))
        for name, get in (
                ("model calls", model_calls),
                ("HTTP requests to the model, repeated attempts included", http_requests),
                ("model tokens", lambda r: r.end["llm"].get("total") or 0),
                ("experiments", lambda r: r.end["counts"]["experiments"]),
                ("seconds", lambda r: r.end["seconds"])):
            rows.append(Number(f"{stage}: {name}, all runs with an end record",
                               round(sum(map(get, ended)), 1), None, [r.end_at for r in ended]))
        for n in rejections(ended):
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

    def _table(self, without: list[str]) -> dict[str, Any]:
        def rows(firm: bool) -> dict[str, Any]:
            return {c: {"verdict": self.truth[c]["verdict"],
                        "inside_playbook": self.truth[c]["inside_playbook"],
                        **{a: self.right_by_world(a, [c])[c] for a in ARMS}}
                    for c in self._cases(firm, without)}

        return {"firm": rows(True), "not_proven": rows(False), "always": self.always_guess(without),
                "differences": [vars(self.compare(*pair, None, without))
                                for pair in (("U", "T"), ("U", "C"), ("C", "T"))]}

    def report(self, closed: bool = False) -> dict[str, Any]:
        """closed: no further run will be made, so what is open now is missing."""
        waiting = self.open_slots()
        if waiting and not closed:
            raise NotFinished(f"{len(waiting)} runs are still to be made; until then only "
                              "`interim` may be used")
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
        if waiting:
            notes.append(f"{len(waiting)} runs were never finished and count as missing.")
        if not any(w["verdict"] == "TWO_CAUSES" for w in self.truth.values()):
            notes.append("No new world has two causes, so that verdict was not tested here.")
        notes += [f"{c} was declared broken: {one['reason']}" for c, one in broken.items()]
        unknown = self.rulings["disputed"].keys() - disputed.keys()
        return {"batch": str(self.batch), "notes": notes,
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
