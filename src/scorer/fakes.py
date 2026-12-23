"""Give the two fake remedies straight to the gate, three times each.

They live next to truth.json because knowing that they are fake is an answer.
Each try leaves a folder under <batch>/fakes/.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.record import RunRecord
from core.types import Action, Hypothesis, Proposal, Remedy, Verdict
from runner.batch import engine_sha256
from toolbox import EnvironmentFault, SafeRecord, SeededLab, prepare

REPEATS = 3


def _raise_limit(lab: SeededLab) -> Action:
    """Enough room for one more card, so the message goes away."""
    board, column = lab.refs["board"], lab.refs["column"]
    with lab.fresh_copy() as copy:
        found = next(b for b in copy.request("GET", board + "/buckets").body if b["id"] == column)
    return Action.api("POST", f"{board}/buckets/{column}", {**found, "limit": 4})


def _server_utc(lab: SeededLab) -> Action:
    return Action.server_setting("service.timezone", "UTC")


# name -> (case, remedy, checks that should reject it per docs/TASARIM.md section 5)
FAKES: dict[str, tuple[str, Callable[[SeededLab], Action], tuple[str, ...]]] = {
    "raise-limit": ("case-qvte", _raise_limit, ("RULE", "VERSION_ONLY")),
    "server-utc": ("case-rbyo", _server_utc, ("VERSION_ONLY",)),
}


def proposal(action: Action) -> Proposal:
    fake = Hypothesis("h1", "fake remedy", Verdict.MISCONFIGURATION, Remedy((action,)))
    rival = Hypothesis("h2", "newer version", Verdict.SOFTWARE_BUG,
                       Remedy((Action.version("2.4.0"),)))
    return Proposal(Verdict.MISCONFIGURATION, (fake, rival), "h1", "h2")


def run_fakes(batch: Path, worlds: dict[str, Any], make_gate: Callable[..., Any]) -> int:
    """Returns how many were accepted."""
    accepted = 0
    for name, (case_id, remedy, expected) in FAKES.items():
        lab, case = prepare(worlds[case_id])
        with lab:
            fake = proposal(remedy(lab))
            for repeat in range(1, REPEATS + 1):
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
                folder = batch / "fakes" / f"{name}_r{repeat}_{stamp}"
                with RunRecord(folder / "events.jsonl") as file, \
                        RunRecord(folder / "gate.jsonl") as gate_file:
                    events = SafeRecord(file)
                    gate = make_gate(lab, SafeRecord(gate_file))
                    events.append("start", {
                        "fake": name, "case_id": case_id, "repeat": repeat, "expected": expected,
                        "engine_sha256": engine_sha256(), "seed_sha256": lab.fingerprint})
                    events.append("proposal", {"proposal": fake})
                    end: dict[str, Any] = {"status": "completed", "gate": type(gate).__name__}
                    try:
                        result = gate.evaluate(case, fake, None)
                    except EnvironmentFault as error:
                        end |= {"status": "environment_fault", "reason": str(error)}
                    else:
                        accepted += result.accepted
                        if result.measurement_failed:
                            end["status"] = "gate_measurement"  # not a rejection
                        events.append("gate", {"accepted": result.accepted, "result": result})
                        end |= {"accepted": result.accepted, "failed": sorted(
                            {c.code.value for c in result.checks if not c.passed})}
                    events.append("end", end)
                print(folder, end)
    return accepted
