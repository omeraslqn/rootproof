"""Decide every recorded proposal again from its recorded observations, without a server.

    replay.py SRC FILES OUT SHARD SHARDS

SRC is the source tree to use (old or new). Nothing under the read folders is written.
A trial that the code asks for but the record does not hold makes the decision
"not replayable"; it is counted, never guessed.
"""
import json, re, sys, traceback
from dataclasses import replace
from pathlib import Path
SRC, FILES, OUT, SHARD, SHARDS = sys.argv[1], *sys.argv[2:4], *map(int, sys.argv[4:6])
sys.path[:0] = [SRC]
import core.compare
from core.record import from_json, to_json
from core.compare import content_changes, diff, undeclared_changes
from core.types import Action, ApiResponse, Case, ProbeResult, Proposal
from gate import gate as G
from runner.__main__ import all_worlds
from toolbox.case import SERVER_SETTINGS
from trap.world import make_world
from trap.setup import DEFAULT_TASKS, Setup
from worlds.heldout import ALL
assert core.compare.__file__.startswith(SRC), core.compare.__file__
REFS = json.load(open("runs/compare_fix/refs.json"))
WORLDS = {**all_worlds(), **ALL}
KEYS = dict(zip(("W1", "W2", "W3", "W4", "W5"), all_worlds()))
TRAP = make_world(Setup("bug", 2, DEFAULT_TASKS))

class Missing(Exception): pass

def key(actions): return json.dumps(actions, sort_keys=True)

def trap_refs(dump):
    """Project, view, column, limit and open cards, read back from the untouched copy."""
    title = {re.fullmatch(r"project\[(\d+)\]\.title", k)[1]: v for k, v in dump.items()
             if re.fullmatch(r"project\[(\d+)\]\.title", k)}
    site = next(k for k, v in title.items() if v == "Website")
    cols = [(m[1], m[2], m[3]) for k, v in dump.items() if v == "Doing"
            and (m := re.fullmatch(r"project\[(-?\d+)\]\.view\[(\d+)\]\.column\[(\d+)\]\.title", k))]
    limited = [c for c in cols if dump["project[%s].view[%s].column[%s].limit" % c]
               and (int(c[0]) < -1 or c[0] == site)]
    p, v, c = sorted(limited, key=lambda c: int(c[0]))[0]
    cards = [int(m[1]) for k, x in dump.items() if (m := re.fullmatch(r"task\[(\d+)\]\.project_id", k))
             and x == int(site) and not dump[f"task[{m[1]}].done"]]
    return {"project": int(p), "view": int(v), "column": int(c), "cards": cards,
            "limit": dump[f"project[{p}].view[{v}].column[{c}].limit"]}

def signature(dump):
    return json.dumps({k: v for k, v in dump.items()
                       if k.endswith((".title", ".timezone", ".limit", ".done", ".filters", ".cards"))},
                      sort_keys=True)

SIGNS = json.load(open("runs/compare_fix/signatures.json")) if Path(
    "runs/compare_fix/signatures.json").exists() else {}
NEW = "responses" in G._Observation.__dataclass_fields__
from core.types import Remedy
def answers(note): return [r and from_json(ApiResponse, r) for r in note["responses"]]
signs = {}

class Ledger:
    def __init__(self, status, ok): self.status, self._ok = status, ok
    def problems(self, proposal): return [] if self._ok else ["as recorded"]

class Lab:
    def __init__(self, world, refs): self.world, self.refs = world, refs

class Replay(G.CodeGate):
    def __init__(self, lab, notes, dumps, measured):
        super().__init__(lab, None, 1)
        self.notes, self.dumps, self.measured = notes, dumps, measured
    def _on_fresh_copy(self, trial, repeat, actions, measure, clock=None, refused=None):
        if trial.startswith("arm_check"): return None
        found = self.notes.get((trial == "recurs", key(to_json(actions)), clock, repeat))
        if not found: raise Missing(trial)
        # A failed attempt may be noted without its clock; a good one speaks for itself.
        note = ([n for n in found if not n.get("measurement_failed")] or found)[-1]
        seen = {k: self.dumps[note[k]] for k in ("before", "configured", "after") if note.get(k)}
        if NEW: seen["responses"] = tuple(answers(note))
        if note.get("measurement_failed"):
            if self.measured and len(seen) == 3 + NEW:
                return G._Observation(frozenset(), refused="as recorded", **seen)
            raise G.MeasurementFailed("as recorded")
        if trial == "recurs": return note["recurs"]
        failed = frozenset(i for i, r in enumerate(note["responses"])
                           if r is not None and not 200 <= r["status"] < 300)
        if failed: return G._Observation(failed)
        return G._Observation(frozenset(), probe=from_json(ProbeResult, note["probe"]), **seen)

rows, pairs = [], []
# The strictest reading of "customer content": it holds for every world, also unknown ones.
def content(key): return True
for file in Path(FILES).read_text().split()[SHARD::SHARDS]:
    name = re.search(r"case-[a-z]{4}", file.rsplit("/runs/", 1)[-1])
    short = re.search(r"(W[1-5])(?=[_.])", Path(file).name)
    notes, dumps, compared, number = {}, {}, set(), 0
    for line in open(file):
        try: e = json.loads(line)
        except ValueError: continue
        d, kind = e.get("data"), e.get("type")
        if kind == "gate_dump": dumps[d["dump"]] = d["values"]
        elif kind == "gate_start": start, first = d, {}
        elif kind == "gate_copy":
            k = (d["trial"] == "recurs", key(d["actions"]), d.get("clock"), d["repeat"])
            if not d["trial"].startswith("arm_check"):
                if k not in first: first[k] = True; notes[k] = []
                notes[k].append(d)
            seen = [dumps.get(d.get(k)) for k in ("before", "configured", "after")]
            if None not in seen and d.get("before") is not None:
                actions = [from_json(Action, a) for a in d["actions"]]
                pair = (d["before"], d["configured"], d["after"], key(d["actions"]), json.dumps(d["responses"], sort_keys=True))
                if pair not in compared:
                    compared.add(pair)
                    before, configured, after = seen
                    extra = (answers(d),) if NEW else ()
                    pairs.append([file, *pair[:3], to_json([
                        diff(before, configured), diff(configured, after), diff(before, after),
                        content_changes(before, after, content), undeclared_changes(
                            before, configured, actions, *extra)])])
        elif kind == "gate_result":
            number += 1
            row = {"file": file, "n": number, "recorded": d["accepted"],
                   "recorded_failed": sorted(c["code"] for c in d["result"]["checks"] if not c["passed"]),
                   "recorded_changes": d["result"].get("remedy_changes")}
            rows.append(row)
            try:
                case_id = name[0] if name else KEYS[short[1]] if short else None
                base = next((n[-1] for k, n in notes.items() if k[1] == "[]" and n[-1].get("before")), None)
                sign = signature(dumps[base["before"]]) if base else None
                if case_id and sign and case_id != "case-trap":
                    signs.setdefault(sign, []).append(case_id) if case_id not in signs.get(sign, []) else None
                if case_id is None and len(SIGNS.get(sign, [])) == 1: case_id = SIGNS[sign][0]
                if case_id is None: raise Missing("world")
                if case_id == "case-trap":
                    world = TRAP
                    refs = trap_refs(dumps[base["before"]]) if base else {}
                else: world, refs = WORLDS[case_id], REFS[case_id]
                proposal = from_json(Proposal, start["proposal"])
                case = Case(world.case_id, world.complaint, world.installed_version,
                            world.available_versions, "2026-12-16T15:00:00Z",
                            server_settings={k: world.config.get(k, v) for k, v in SERVER_SETTINGS.items()})
                codes = row["recorded_failed"]
                ledger = None if start["hypothesis_status"] is None else Ledger(
                    start["hypothesis_status"], "HYPOTHESIS" not in codes)
                gate = Replay(Lab(world, refs), notes, dumps, "MEASUREMENT" not in codes)
                result = gate.evaluate(case, proposal, ledger)
                row["result"] = to_json(result)
                row["accepted"] = result.accepted
                row["failed"] = sorted({c.code.value for c in result.checks if not c.passed})
                row["feedback"] = to_json(result.feedback(1))
                # B2: all treated copies are clean, the reduced remedy cures but is not clean.
                whole = G._ordered(proposal.chosen.remedy.actions)
                if whole and "MEASUREMENT" not in row["failed"]:
                    from concurrent.futures import ThreadPoolExecutor
                    with ThreadPoolExecutor(1) as gate._pool:
                        treated = gate._trial("remedy", whole)
                        if len(whole) > 1 and all(o.valid and gate._clean_cure(o, whole) for o in treated):
                            row["clean"] = True
                            core = G.needed_actions(Remedy(whole), gate._failing, gate._cures)
                            messy = [str(o) + " damage " + str(sorted(gate._damage(o, core))[:4]) for o in gate._trial("needed", core)
                                     if not gate._clean_cure(o, core)]
                            if messy: row["dependency"] = [messy, to_json(core), to_json(whole)]
            except Missing as error: row["not_replayable"] = "not in the record: " + str(error)
            except Exception as error:
                row["not_replayable"] = f"{type(error).__name__}: {error}"[:200]
Path(OUT).write_text(json.dumps({"rows": rows, "pairs": pairs, "signs": signs}))
print(len(rows), "decisions", sum("result" in r for r in rows), "replayed")
