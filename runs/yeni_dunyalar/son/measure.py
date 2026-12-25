"""Measure the ten worlds of src/worlds/heldout with the committed gate. No model, no arm.

    .venv/bin/python runs/yeni_dunyalar/son/measure.py [case-id ...]
ROUNDS clean seeds per world. Every proposal gets its own CodeGate with at most 3 copies at a time.
Expected: exactly the remedies of the truth files are accepted, with their verdict.
"""
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "src"), str(HERE.parent)]
import new_worlds as old  # noqa: E402  (only its lists of candidate actions)
from core import Hypothesis, Proposal, Remedy, RunRecord, Verdict  # noqa: E402
from core.record import to_json  # noqa: E402
from core.types import Action, ActionKind  # noqa: E402
from gate import CodeGate  # noqa: E402
from scorer.truth import fake_proposal, on_the_list  # noqa: E402
from toolbox import prepare  # noqa: E402
from toolbox.leakscan import notes, scan  # noqa: E402
from worlds.heldout import ALL  # noqa: E402

ROUNDS = 3
BUG, SETTING, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
NEWER = Action.version("2.4.0")
CELLS = {"case-hudp": old.cells_return, "case-lmek": old.cells_return, "case-ysoa": old.cells_return,
         "case-cgia": old.cells_finish, "case-abzg": old.cells_board, "case-wmgo": old.cells_nulls,
         "case-qhtc": old.cells_sub, "case-dmfo": old.cells_today, "case-jfwk": old.cells_monthly,
         "case-tzwb": old.cells_list}
TRUTH = {}
for path in (ROOT / "src/scorer/heldout_truth.json", HERE / "truth_spare.json"):
    TRUTH |= json.loads(path.read_text())["worlds"]


def options(cid, lab):
    """name -> actions: the candidates of the earlier rounds, and settings that might make up for a fault."""
    r, out = lab.refs, {"newer": (NEWER,), **CELLS[cid](lab)}
    user = old.look(lab, "/user")["settings"]
    for zone in ("Australia/Sydney", "America/New_York"):
        out[f"server zone={zone}"] = (Action.server_setting("service.timezone", zone),)
    out["profile zone=Honolulu"] = (Action.api("POST", "/user/settings/general", {**user, "timezone": "Pacific/Honolulu"}),)
    if "parent" in r:
        task = old.look(lab, f"/tasks/{r['parent']}")
        out["move the parent"] = (Action.api("POST", f"/tasks/{r['parent']}", {**task, "project_id": 1}),)
    if cid == "case-ysoa":
        view = old.look(lab, r["board"])
        out["default=Done"] = (Action.api("POST", r["board"], {**view, "default_bucket_id": r["done"]}),)
    if cid == "case-wmgo":
        path = f"/projects/{r['owner']}/views/{r['view']}"
        view = old.look(lab, path)
        out["view includes undated"] = (Action.api("POST", path, {
            **view, "filter": {"filter": "", "filter_include_nulls": True}}),)
    seen, unique = set(), {}
    for name, actions in out.items():
        key = tuple(a.signature for a in actions)
        if key not in seen:
            seen.add(key)
            unique[name] = actions
    return unique


def proposals(cid, lab):
    """(name, proposal, should it be accepted)."""
    acts, truth = options(cid, lab), TRUTH[cid]
    config = next(a for a in acts.values() if all(x.kind is not ActionKind.VERSION for x in a))
    for name, actions in acts.items():
        kinds = {a.kind is ActionKind.VERSION for a in actions}
        verdict = {(True,): BUG, (False,): SETTING}.get(tuple(kinds), TWO)
        rival = (SETTING, config) if verdict is BUG else (BUG, (NEWER,))
        right = truth["verdict"] == verdict.value and on_the_list(truth, actions)
        yield name, Proposal(verdict, (Hypothesis("h1", "first", verdict, Remedy(actions)),
                                       Hypothesis("h2", "second", rival[0], Remedy(rival[1]))), "h1", "h2"), right
    yield "fake of the truth file", fake_proposal(truth), False


def sha(*folders):
    digest = hashlib.sha256()
    for path in sorted(p for f in folders for p in (ROOT / "src" / f).rglob("*.py")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def code():
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()  # noqa: E731
    return {"commit": git("rev-parse", "HEAD"), "gate_core_changed": git("status", "--porcelain", "src/gate", "src/core"),
            "gate_core_sha256": sha("gate", "core"), "worlds_sha256": sha("worlds")}


def main():
    out = HERE / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir()
    began, rows, docs = code(), [], notes()
    print(out, json.dumps(began), flush=True)
    for number in range(1, ROUNDS + 1):
        for cid in sys.argv[1:] or ALL:
            lab, case = prepare(ALL[cid])
            with lab:
                leaks = scan(case, case=case, docs=docs)
                (out / f"{cid}_{number}_case.json").write_text(json.dumps({"leaks": leaks, "case": to_json(case)}, indent=1))
                if leaks:
                    print("LEAK", cid, leaks, flush=True)
                for name, proposal, want in proposals(cid, lab):
                    safe = "".join(c if c.isalnum() else "_" for c in name)
                    with RunRecord(out / f"{cid}_{number}_{safe}.jsonl") as record:
                        t, gate = time.monotonic(), CodeGate(lab, record, workers=3)
                        res = gate.evaluate(case, proposal, None)
                    row = {"case": cid, "round": number, "proposal": name, "verdict": proposal.verdict.value,
                           "accepted": res.accepted, "expected": want, "ok": res.accepted == want and not res.measurement_failed,
                           "failed": [c.code.value for c in res.checks if not c.passed],
                           "facts": [c.detail for c in res.checks if c.code.value == "FACTS"],
                           "copies": gate.copies, "seconds": round(time.monotonic() - t, 1)}
                    rows.append(row)
                    print("OK " if row["ok"] else "BAD", json.dumps(row), flush=True)
                    (out / "summary.json").write_text(json.dumps({"began": began, "ended": None, "rows": rows}, indent=1))
    (out / "summary.json").write_text(json.dumps({"began": began, "ended": code(), "rows": rows}, indent=1))
    print("DONE", len(rows), "not ok:", sum(not r["ok"] for r in rows), "same code:", code() == began)


if __name__ == "__main__":
    main()
