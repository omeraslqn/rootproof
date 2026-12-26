"""Build, investigate, and only then reveal.

The investigation is the unchanged playbook arm with the unchanged gate, started by the
unchanged runner. It gets the case and the five tools. The choice is held here, in
memory, and is written down only after the investigation has ended (`reveal.json`).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.types import Case, Verdict
from gate import CodeGate
from runner.__main__ import _settings, awake
from runner.batch import Slot, load_arm, run_one
from runner.policy import PLAYBOOK
from toolbox import SeededLab, prepare
from toolbox.leakscan import ROOT
from worlds.limit_worlds import check_symptom

from .setup import CAUSES, Setup
from .world import CASE_ID, make_world, sealed

RUNS = ROOT / "runs" / "trap" / "live"
GATE_COPIES = 2  # at the same time
NOTE = (
    "The playbook was written knowing these two kinds of cause. This shows that the experiments "
    "work on settings it has not seen. It does not show that it can find new kinds of cause.")


def new_folder() -> Path:
    """A folder named after the time only."""
    return RUNS / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def build(setup: Setup, say: Callable[[str], None]) -> tuple[SeededLab, Case]:
    """The installation, and what the investigation is told. The choice stays behind.
    The complaint must be true, else there would be nothing to find."""
    lab, case = prepare(make_world(setup), lambda line: say("Building the installation failed once."))
    lab.world = sealed(lab.world)
    try:
        with lab.fresh_copy() as copy:
            if not check_symptom(copy, lab.refs)["complaint"]:
                raise RuntimeError("the installation does not show the complaint")
    except BaseException:
        lab.close()
        raise
    return lab, case


def compare(setup: Setup, verdict: str | None) -> str:
    if verdict is None:
        return "not_finished"
    if verdict == Verdict.NOT_PROVEN.value:
        return "not_proven"
    return "right" if verdict == CAUSES[setup.cause].value else "wrong"


def run(setup: Setup, out: Path | None = None, say: Callable[[str], None] = print) -> dict[str, Any]:
    """One trap from start to end, at most two copies at a time. No model, no keys.

    `out` must not exist yet, and its name must not tell the choice. It gets the runner's
    own records and then reveal.json, which is also what is returned:
    outcome is right, wrong, not_proven or not_finished (the run broke or was stopped).
    """
    out = out or new_folder()
    settings = _settings(out, {}, False)  # raises Refused if Vikunja is missing
    settings.make_gate = lambda lab, record: CodeGate(lab, record, workers=GATE_COPIES)
    settings.say = say
    out.mkdir(parents=True)
    end, problem = None, None
    try:
        with awake():
            say("Building the installation.")
            lab, case = build(setup, say)
            try:
                say("Investigating. The choice is not passed on.")
                end = run_one(Slot(PLAYBOOK, CASE_ID, 1), load_arm(PLAYBOOK), lab, case, settings)
            finally:
                lab.close()
    except BaseException as error:
        problem = f"{type(error).__name__}: {error}"
        raise
    finally:
        verdict = end["verdict"] if end else None
        result = {
            "outcome": compare(setup, verdict), "verdict": verdict,
            "expected": CAUSES[setup.cause].value, "setup": asdict(setup),
            "seconds": end["seconds"] if end else None, "status": end["status"] if end else None,
            "reason": end["reason"] if end else problem,
            "run": next((p.name for p in sorted(out.glob(f"{PLAYBOOK}_*"))), None), "note": NOTE}
        (out / "reveal.json").write_text(
            json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return result
