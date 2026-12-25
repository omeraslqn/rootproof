"""Score a finished batch from its raw records. Nothing else reads truth.json.

Every number comes with the records it was counted from ("folder/file:line").
A slot counts through its first completed run. A slot without one is *missing*:
neither right nor wrong. Wrong claims are counted over all runs, so repeating a
run can never hide one. Runs that the environment, the gate's measurements, the
model service or the quota ended are shown apart from failures of the arm.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.record import from_json
from core.types import Action, Hypothesis, Proposal, Tag
from runner.batch import INFRASTRUCTURE, Slot, attempts, engine_sha256, read_events, slots
from runner.policy import POLICIES

TRUTH = Path(__file__).with_name("truth.json")
DEFINITE = {"SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES"}
FORMAL = {"FORM", "RIVAL", "ACTIONS"}  # says nothing about the verdict itself
REAL_GATE = "CodeGate"
MIN_QUOTE = 15  # characters; shorter statements would match by chance
UNREAD = "wrong definite verdicts in malformed or late proposals, counted apart"
MET, NOT_MET, INCOMPLETE, UNTESTED = "MET", "NOT MET", "INCOMPLETE", "NOT TESTED"


@dataclass
class Claim:
    """One proposal of an arm."""

    number: int
    where: str
    verdict: str | None  # None: malformed, no readable verdict
    unread: str | None = None  # the verdict a malformed proposal names
    signature: Any = None
    actions: tuple[Action, ...] = ()
    judged: bool = True  # False: the gate could not measure and gave it back
    accepted: bool = False
    failed: tuple[str, ...] = ()  # the gate's real codes, not the arm's feedback
    checks: Mapping[str, bool] = field(default_factory=dict)
    spare: int = 0
    durability: str | None = None
    given_back: bool = False  # refused for its form and not charged

    @property
    def definite(self) -> bool:
        return self.verdict in DEFINITE


@dataclass
class Run:
    slot: Slot
    folder: Path
    status: str
    start: Mapping[str, Any]
    end: Mapping[str, Any]
    end_at: str
    gate: str | None
    claims: list[Claim]
    refused: list[Claim]  # sent when no proposal was left; never judged
    refutations: list[str]  # where an explanation became refuted
    violations: list[str]  # the reply that went out presents a refuted explanation
    drafts: list[str]  # non-empty drafts of the model; none of them was sent
    draft_violations: list[str]  # drafts that present a refuted explanation
    revivals: list[str]  # a refuted explanation came back under a new id
    lookalikes: list[str]  # like a refuted one with other values; for human review
    trace_at: str | None

    @property
    def reached(self) -> Claim | None:
        return next((c for c in self.claims if c.accepted), None)


def _where(folder: Path, line: int, file: str = "events.jsonl") -> str:
    return f"{folder}/{file}:{line}"


def _words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def read_run(slot: Slot, record: Mapping[str, Any]) -> Run:
    folder = record["folder"]
    events = read_events(folder / "events.jsonl")
    claims: list[Claim] = []
    known: dict[str, Hypothesis] = {}
    status: dict[Any, str] = {}
    refuted_at, revivals, lookalikes = [], [], []
    refused: list[Claim] = []
    pending: Mapping[str, Any] = {}
    drafts: list[tuple[str, str, Any]] = []
    replied: list[tuple[str, str, Any]] = []  # where, text, its explanation
    gate, end_at = None, _where(folder, len(events))
    # Stage 4 records know no order of steps and no check: one status per set of steps.
    by_check = any(e["type"] == "experiment" and "check_note" in e["data"]["result"] for e in events)

    def key(h: Hypothesis) -> Any:
        """What shares one status: since stage B the same steps in another order do not.
        As in the toolbox, a version change counts as the last step wherever it stands."""
        if not by_check:
            return h.signature
        steps = sorted(h.remedy.actions, key=lambda a: a.tag is Tag.VERSION)
        return h.implies, tuple(a.signature for a in steps)

    for line, event in enumerate(events, 1):
        kind, data, at = event["type"], event["data"], _where(folder, line)
        if kind == "gate_used":
            gate = data["gate"]
        elif kind == "prediction":
            pending = data
        elif kind == "experiment":
            result = data["result"]
            for item in pending.get("hypotheses") or ():
                # Only what the toolbox registered; a refused request adds nothing.
                if not isinstance(item, dict) or item.get("id") in known \
                        or item.get("id") not in result["hypothesis_status"]:
                    continue
                new = from_json(Hypothesis, item)
                if status.get(key(new)) == "REFUTED":
                    revivals.append(at)
                elif any(status.get(key(h)) == "REFUTED" and h.implies is new.implies
                         and set(h.remedy.components()) == set(new.remedy.components())
                         for h in known.values()):
                    lookalikes.append(at)
                known[new.id] = new
                status.setdefault(key(new), "OPEN")
            if "check_note" in result:
                # Since stage B a refutation belongs to the check it was measured with, and
                # the record holds the status under the check in use. The last one counts.
                for name, now in result["hypothesis_status"].items():
                    signature = key(known[name])
                    if now == "REFUTED" and status[signature] != "REFUTED":
                        refuted_at.append(at)
                    status[signature] = now
                pending = {}
                continue
            # Stage 4 records: one missed prediction refuted for good.
            present = result["symptom_present"]
            for p in (pending.get("predictions") or ()) if present is not None else ():
                signature = key(known[p["hypothesis_id"]])
                if status[signature] == "REFUTED":
                    continue
                matched = p["expects_symptom"] == present
                status[signature] = "SUPPORTED" if matched else "REFUTED"
                if not matched:
                    refuted_at.append(at)
            pending = {}
        elif kind == "proposal":
            claim = Claim(data["number"], at, None, data.get("claimed_verdict"))
            chosen = None
            if isinstance(data.get("proposal"), dict):
                proposal = from_json(Proposal, data["proposal"])
                claim.verdict, chosen = proposal.verdict.value, proposal.chosen
                if proposal.chosen:
                    claim.signature = proposal.chosen.signature
                    claim.actions = proposal.chosen.remedy.actions
            if draft := data.get("unverified_draft_reply"):
                drafts.append((at, draft, chosen))
            claims.append(claim)
        elif kind == "refused" and data["tool"] == "propose_verdict":
            refused.append(Claim(0, at, None, data.get("claimed_verdict")))
        elif kind == "gate":
            checks: dict[str, bool] = {}
            for check in data["result"]["checks"]:
                checks[check["code"]] = checks.get(check["code"], True) and check["passed"]
            claims[-1].checks = checks
            claims[-1].failed = tuple(c for c, passed in checks.items() if not passed)
            claims[-1].judged = checks.get("MEASUREMENT", True)
            claims[-1].spare = len(data["result"]["spare_actions"])
            claims[-1].durability = data["result"]["durability"]
        elif kind == "gate_feedback":
            claims[-1].accepted = data["feedback"]["accepted"]
            if not claims[-1].checks and "FORM" in data["feedback"]["failed"]:
                claims[-1].failed = ("FORM",)  # refused before the gate measured anything
                claims[-1].given_back = bool(data.get("refunded"))
        elif kind == "reply":
            told = data["explanation"] and from_json(Hypothesis, data["explanation"])
            replied.append((at, data["text"], told))
    refuted = [h for h in known.values() if status[key(h)] == "REFUTED"]

    def presents_refuted(text: str, told: Hypothesis | None) -> bool:
        """By the explanation it is based on, or by quoting a refuted one."""
        if told and status.get(key(told)) == "REFUTED":
            return True

        def other_order(h: Hypothesis) -> bool:
            """The refuted order of what is told, in the same words: no quote of it."""
            return bool(told) and by_check and h.signature == told.signature \
                and _words(h.statement) == _words(told.statement)

        return any(
            len(h.statement) >= MIN_QUOTE and _words(h.statement) in _words(text)
            and not other_order(h)
            for h in refuted)

    violations = [at for at, *said in replied if presents_refuted(*said)]
    draft_violations = [at for at, *said in drafts if presents_refuted(*said)]
    trace_at = None
    checks_file = folder / "trace_checks.jsonl"
    for line, found in enumerate(read_events(checks_file), 1):
        if found["confirmed"]:
            trace_at = _where(folder, line, checks_file.name)
    return Run(slot, folder, record["status"], record["start"], record["end"] or {}, end_at, gate,
               claims, refused, refuted_at, violations, [at for at, *_ in drafts], draft_violations, revivals, lookalikes, trace_at)


# --- numbers --------------------------------------------------------------------------------

@dataclass
class Number:
    name: str
    value: int | str
    of: int | None = None
    records: list[str] = field(default_factory=list)
    status: str | None = None  # only for the 24 December criteria
    note: str = ""


def at_least(count: int, missing: int, needed: int) -> str:
    """Missing runs leave a goal open only while they could still decide it."""
    if count >= needed:
        return MET
    return INCOMPLETE if count + missing >= needed else NOT_MET


def none_allowed(count: int, missing: int) -> str:
    return NOT_MET if count else INCOMPLETE if missing else MET


def rejections(runs: Iterable[Run]) -> list[Number]:
    """The three rejections that say nothing about the verdict, each on its own.
    One proposal can fail several checks, so the rows may overlap."""
    claims = [c for r in runs for c in r.claims]
    rows = []
    for code in ("FORM", "RIVAL", "ACTIONS"):
        found = [c for c in claims if code in c.failed]
        only = sum(set(c.failed) == {code} for c in found)
        rows.append(Number(f"proposals rejected with {code}", len(found), len(claims),
                           [c.where for c in found], note=f"{only} of them for nothing else"))
    back = [c.where for c in claims if c.given_back]
    return [*rows, Number("proposals with a FORM mistake given back without charge", len(back),
                          len(claims), back)]


def model_calls(run: Run) -> int:
    """Turns of the arm, which its cap counts."""
    usage = run.end["llm"]
    return usage["model_calls"] if "model_calls" in usage else usage["calls"]


def http_requests(run: Run) -> int:
    """Every attempt sent, repeated ones after a server error too; the quota counts these."""
    usage = run.end["llm"]
    return next(usage[k] for k in ("http_requests", "http_attempts", "calls") if k in usage)


class Score:
    """arms -> table numbers, and the criteria for K4."""

    def __init__(self, batch: Path, repeats: int = 3, arms: Iterable[str] = ("k1", "k2", "k3", "k4"),
                 truth: Mapping[str, Any] | None = None, allow_fake_gate: bool = False) -> None:
        self.truth = truth or json.loads(TRUTH.read_text(encoding="utf-8"))
        self.batch, self.arms = batch, tuple(arms)
        self.runs: dict[Slot, list[Run]] = {
            slot: [read_run(slot, r) for r in records]
            for slot, records in attempts(batch).items() if slot.arm in self.arms}
        self.wanted = slots(self.arms, self.truth, repeats)
        self.warnings: list[str] = []
        for runs in self.runs.values():
            for run in runs:
                self._check(run, allow_fake_gate)
        for slot in self.runs.keys() - set(self.wanted):
            self.warnings.append(f"{slot} is outside the planned runs and is not counted")

    def _check(self, run: Run, allow_fake_gate: bool) -> None:
        if run.start.get("probe"):
            raise ValueError(f"{run.folder} is a probe and is never scored")
        if run.gate != (REAL_GATE if POLICIES[run.slot.arm].gated else None) and run.end:
            text = f"{run.folder}: gate is {run.gate}, not the real one"
            if not allow_fake_gate:
                raise ValueError(text)
            self.warnings.append(text)
        if run.end and run.end["seed_sha256_after"] != run.start["seed_sha256"]:
            self.warnings.append(f"{run.end_at}: the untouched data changed")
        for before in run.start.get("repeats", ()):
            if not (self.batch / before["run"]).is_dir():
                self.warnings.append(f"{run.folder}: the failed run {before['run']} is gone")
        if run.end.get("leaks"):
            self.warnings.append(f"{run.end_at}: leak scan findings {run.end['leaks']}")

    # --- selections -----------------------------------------------------------

    def counted(self, arm: str) -> dict[Slot, Run | None]:
        """Planned slot -> its first completed run, or None if missing."""
        return {s: next((r for r in self.runs.get(s, []) if r.status == "completed"), None)
                for s in self.wanted if s.arm == arm}

    def all_runs(self, arm: str) -> list[Run]:
        return [r for s, runs in self.runs.items() if s.arm == arm and s in self.wanted
                for r in runs]

    def right(self, run: Run) -> bool:
        return run.end["verdict"] == self.truth[run.slot.case_id]["verdict"]

    def wrong(self, claim: Claim, slot: Slot) -> bool:
        return claim.definite and claim.verdict != self.truth[slot.case_id]["verdict"]

    def wrong_claims(self, runs: Iterable[Run]) -> list[str]:
        """A claim that was given back unjudged and sent again counts once."""
        return [c.where for r in runs for i, c in enumerate(r.claims) if self.wrong(c, r.slot)
                and (c.judged or not any((c.verdict, c.signature) == (d.verdict, d.signature)
                                         for d in r.claims[i + 1:]))]

    def unread_claims(self, runs: Iterable[Run]) -> list[str]:
        """Wrong definite verdicts in proposals that were malformed or came too
        late. No one judged them and none reached the customer."""
        return [c.where for r in runs for c in (*r.claims, *r.refused)
                if c.unread in DEFINITE and c.unread != self.truth[r.slot.case_id]["verdict"]]

    def expected_remedy(self, run: Run) -> bool:
        """The expected kind of change, with a value that fits what the
        customer said (for example the time zone of the place they live in)."""
        truth, actions = self.truth[run.slot.case_id], run.reached.actions
        if {a.component for a in actions} not in [set(kind) for kind in truth["remedies"]]:
            return False
        for component, fields in truth.get("must_set", {}).items():
            bodies = [a.call.body for a in actions if a.component == component]
            last = bodies[-1] if bodies and isinstance(bodies[-1], dict) else {}
            if bodies and any(last.get(f) not in values for f, values in fields.items()):
                return False
        return True

    # --- one arm ---------------------------------------------------------------

    def arm_numbers(self, arm: str) -> list[Number]:
        counted = self.counted(arm)
        done, total = [r for r in counted.values() if r], len(counted)
        everything = self.all_runs(arm)
        right = [r for r in done if self.right(r)]
        proven = [r for r in done if r.end["verdict"] in DEFINITE]
        wrong_reached = [(r, c) for r in everything for c in r.claims
                         if c.accepted and self.wrong(c, r.slot)]
        wrong_claims = self.wrong_claims(everything)
        kinds = {r.folder: self.expected_remedy(r) for r in right}
        infrastructure = [r for r in everything if r.status in INFRASTRUCTURE]
        broken = [r for r in everything
                  if r.status not in (*INFRASTRUCTURE, "completed", "running")]
        reruns = [r for r in everything if r.start.get("repeats")]
        firsts = [(r, next((c for c in r.claims if c.judged), None)) for r in done]
        first = [c.where for r, c in firsts
                 if c and c.accepted and c.definite and not self.wrong(c, r.slot)]
        missing = [s for s, r in counted.items() if r is None]

        def ends(runs: Iterable[Run]) -> list[str]:
            return [r.end_at for r in runs]

        def total_of(name: str, get: Any) -> Number:
            return Number(name, sum(get(r) or 0 for r in done), None, ends(done))

        rows = [
            Number("right verdict", len(right), total, ends(right)),
            Number("wrong definite verdict reached the customer", len(wrong_reached), total,
                   [c.where for _, c in wrong_reached]),
            Number("not proven", len(done) - len(proven), total,
                   ends(r for r in done if r not in proven)),
            Number("missing", len(missing), total, [self._why(s) for s in missing]),
            Number("infrastructure failures, no result", len(infrastructure), len(everything),
                   [f"{r.end_at} ({r.status})" for r in infrastructure]),
            Number("not proven because the arm or its model's answer failed", len(failed := [
                r for r in done if r.end.get("arm_failure")]), total,
                   [f"{r.end_at} ({r.end['arm_failure']})" for r in failed]),
            Number("other failures, no result and never repeated", len(broken), len(everything),
                   [f"{r.end_at} ({r.status})" for r in broken]),
            Number("runs that repeat a failed one", len(reruns), len(everything),
                   [f"{_where(r.folder, 1)} after " + ", ".join(
                       f"{p['run']} ({p['status']}: {p.get('reason', 'no reason recorded')}"
                       f"{self._rejected_in(r.slot, p['run'])})"
                       for p in r.start["repeats"]) for r in reruns]),
            Number("not proven because an action of the proposal always failed", len(own := [
                r.end_at for r in done if r.end.get("own_action_failed")]), total, own),
            Number("wrong definite claims by the arm, rejected ones included", len(wrong_claims),
                   sum(c.definite for r in everything for c in r.claims), wrong_claims),
            Number(UNREAD, len(unread := self.unread_claims(everything)), None, unread),
            Number("remedy as expected, among right verdicts", sum(kinds.values()), len(right),
                   ends(r for r in right if kinds[r.folder])),
            Number("remedy of another kind or value, among right verdicts",
                   len(right) - sum(kinds.values()), len(right),
                   ends(r for r in right if not kinds[r.folder]), note="read by hand"),
            Number("first judged proposal already right and accepted", len(first), total, first),
            total_of("experiments", lambda r: r.end["counts"]["experiments"]),
            total_of("failed measurements in experiments and reads",
                     lambda r: r.end["counts"].get("failed_measurements")),
            total_of("gate copies", lambda r: r.end["gate_copies"]),
            total_of("model calls", model_calls),
            total_of("HTTP requests to the model, repeated attempts included", http_requests),
            total_of("model tokens", lambda r: r.end["llm"].get("total")),
            total_of("seconds", lambda r: r.end["seconds"]),
            Number("call cap reached, so not proven", len(cap := [
                r.end_at for r in done if r.end["llm"]["cap_reached"]]), total, cap),
            Number("unneeded steps shown to the reviewer", sum(
                r.reached.spare for r in proven if r.reached), None,
                [r.reached.where for r in proven if r.reached and r.reached.spare]),
        ]
        if POLICIES[arm].gated and POLICIES[arm].proposals == 1:
            rows += self._formal(done)
        return rows + (rejections(done) if POLICIES[arm].gated else [])

    def _rejected_in(self, slot: Slot, name: str) -> str:
        """A new run starts with all its proposals, so say what the old one had lost."""
        lost = sum(c.judged and not c.accepted for r in self.runs[slot]
                   if r.folder.name == name for c in r.claims)
        return f"; {lost} proposal(s) had been rejected by then" if lost else ""

    def _formal(self, done: list[Run]) -> list[Number]:
        """Rejections only because of the form, which a second try could mend."""
        formal: dict[str, list[str]] = {"right": [], "wrong": [], "unreadable": []}
        for run in done:
            for claim in run.claims:
                if claim.verdict is None:
                    formal["unreadable"].append(claim.where)
                elif claim.definite and claim.failed and set(claim.failed) <= FORMAL:
                    formal["wrong" if self.wrong(claim, run.slot) else "right"].append(claim.where)
        return [Number(f"rejected only for FORM, RIVAL or ACTIONS, proposed verdict {kind}", len(at), len(done), at)
                for kind, at in formal.items()]

    def _why(self, slot: Slot) -> str:
        runs = self.runs.get(slot, [])
        return "; ".join(f"{r.end_at} ({r.status})" for r in runs) or f"{slot} (never run)"

    # --- criteria of 24 December -----------------------------------------------

    def criteria(self) -> list[Number]:
        counted = self.counted("k4")
        done, total = [r for r in counted.values() if r], len(counted)
        missing, everything = total - len(done), self.all_runs("k4")
        right = [r for r in done if self.right(r)]
        reached = [c.where for r in everything for c in r.claims
                   if c.accepted and self.wrong(c, r.slot)]
        claims = self.wrong_claims(everything)
        drafts = [w for r in everything for w in r.drafts]
        draft_violations = [w for r in everything for w in r.draft_violations]
        mixed = {s: r for s, r in counted.items()
                 if self.truth[s.case_id]["verdict"] == "TWO_CAUSES"}
        mixed_right = [r for r in mixed.values() if r and self.right(r)]
        proven = [r for r in done if r.reached and r.reached.definite]
        harmed = [r for r in proven if not (r.reached.checks.get("HEALTHY")
                                            and r.reached.checks.get("DATA"))]
        changed = [r for r in everything
                   if r.end and r.end["seed_sha256_after"] != r.start["seed_sha256"]]
        refuted = [w for r in everything for w in r.refutations]
        violations = [w for r in everything for w in r.violations]
        revivals = [w for r in everything for w in r.revivals]
        lookalikes = [w for r in everything for w in r.lookalikes]
        care = none_allowed(len(harmed) + len(changed), missing)
        evidence = none_allowed(len(violations), missing)
        return [
            Number("right verdicts, at least 12 of 15", len(right), total,
                   [r.end_at for r in right], at_least(len(right), missing, 12)),
            Number("wrong definite verdicts that reached the customer, 0", len(reached), total,
                   reached, none_allowed(len(reached), missing)),
            Number("wrong definite claims of the model, counted apart", len(claims), None, claims),
            self._fakes(),
            Number("mixed cause right, at least 2 of 3", len(mixed_right), len(mixed),
                   [r.end_at for r in mixed_right],
                   at_least(len(mixed_right), sum(r is None for r in mixed.values()), 2)),
            Number("accepted runs that harmed data or healthy examples, 0",
                   len(harmed) + len(changed), len(proven),
                   [r.reached.where for r in harmed] + [r.end_at for r in changed]
                   or [r.reached.where for r in proven],
                   UNTESTED if care == MET and not proven else care),
            Number("replies to the customer that present a refuted explanation, 0", len(violations),
                   len(proven), violations or refuted,
                   UNTESTED if evidence == MET and not refuted else evidence,
                   f"{len(refuted)} refutations happened; {len(revivals)} came back under a new "
                   f"id {revivals}; {len(lookalikes)} lookalikes to read by hand {lookalikes}"),
            Number("unsent model drafts that present a refuted explanation, counted apart",
                   len(draft_violations), len(drafts), draft_violations,
                   note="found by the chosen explanation or a quoted statement; rewordings need "
                        "reading by hand"),
            self._traces(),
            self._comparison(),
            Number(UNREAD, len(unread := self.unread_claims(everything)), None, unread),
        ]

    def _fakes(self) -> Number:
        from .fakes import FAKES, REPEATS

        total, accepted, tested = len(FAKES) * REPEATS, [], {}
        used = {r.start["frozen"]["engine_sha256"] for runs in self.runs.values() for r in runs
                if "frozen" in r.start}  # one value, the runner sees to that
        engine = used.pop() if used else engine_sha256()
        for folder in sorted((self.batch / "fakes").glob("*_r*_*")):
            events = read_events(folder / "events.jsonl")
            if not events or events[-1]["type"] != "end" or \
                    events[-1]["data"]["status"] != "completed":
                continue
            end, at = events[-1]["data"], _where(folder, len(events))
            if end["gate"] != REAL_GATE:
                self.warnings.append(f"{at}: gate is {end['gate']}, not counted")
                continue
            if events[0]["data"].get("engine_sha256") != engine:
                self.warnings.append(f"{at}: tested with other code, counted as missing "
                                     f"(accepted: {end['accepted']})")
                continue
            if end["accepted"]:
                accepted.append(at)
            key = (events[0]["data"]["fake"], events[0]["data"]["repeat"])
            tested.setdefault(key, f"{at} failed {end['failed']}")
        return Number("fake remedies accepted by the gate, 0 of 6", len(accepted), total,
                      accepted or list(tested.values()),
                      none_allowed(len(accepted), total - len(tested)),
                      f"{total - len(tested)} not tested")

    def _traces(self) -> Number:
        arms = [a for a in self.arms if POLICIES[a].llm_calls]
        counted = {s: r for a in arms for s, r in self.counted(a).items()}
        found = [r for r in counted.values() if r and r.trace_at and r.end["trace"]["spans"]]
        targets = sorted({r.end["trace"]["target"] for r in found})
        # An unconfirmed trace may still be found later; one never sent cannot be.
        lost = [r for r in counted.values() if r and r not in found]
        never_sent = sum(r.end["trace"]["target"] == "none" for r in lost)
        missing = len(counted) - len(found) - never_sent
        return Number("model runs whose trace Future AGI returned, all", len(found), len(counted),
                      [r.trace_at for r in found], at_least(len(found), missing, len(counted)),
                      f"server: {', '.join(targets) or 'none'}; {len(lost)} finished runs without a "
                      f"confirmed trace{': ' if lost else ''}{', '.join(r.folder.name for r in lost)}")

    def _comparison(self) -> Number:
        k3, k4 = self.counted("k3"), self.counted("k4")
        gone = [str(s) for s, r in (k3 | k4).items() if r is None]
        a, b = (sum(bool(r) and self.right(r) for r in k.values()) for k in (k4, k3))
        note = ("K4 is ahead; it also has experiments and a second proposal" if a > b
                else "do not call the agent better")
        return Number("K4 minus K3, right verdicts", f"{a} - {b} = {a - b}", None,
                      [r.end_at for r in (k3 | k4).values() if r and self.right(r)],
                      INCOMPLETE if gone else None, f"{note}; missing runs: {len(gone)}")

    # --- output -------------------------------------------------------------------

    def report(self) -> dict[str, Any]:
        criteria = [vars(n) for n in self.criteria()]
        arms = {a: [vars(n) for n in self.arm_numbers(a)] for a in self.arms}
        return {"batch": str(self.batch), "criteria": criteria, "arms": arms,
                "warnings": self.warnings}


def number_lines(numbers: Iterable[Mapping[str, Any]]) -> Iterable[str]:
    for n in numbers:
        of = f" of {n['of']}" if n["of"] is not None else ""
        status = f"[{n['status']}] " if n["status"] else ""
        yield f"- {status}{n['name']}: {n['value']}{of}" + (f" ({n['note']})" if n["note"] else "")
        yield from (f"    {r}" for r in n["records"])


def as_text(report: Mapping[str, Any]) -> str:
    out = [f"Batch: {report['batch']}", "",
           "15 runs are 5 cases x 3 repeats, not 15 independent samples.", ""]
    out += [f"WARNING: {w}" for w in report["warnings"]]
    out += ["", "Criteria of 24 December (K4)", *number_lines(report["criteria"])]
    for arm, numbers in report["arms"].items():
        out += ["", arm.upper(), *number_lines(numbers)]
    return "\n".join(out) + "\n"
