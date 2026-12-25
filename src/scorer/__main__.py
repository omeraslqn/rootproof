"""Run after the batch, in its own process, from the repository root.

Stage 4:

    PYTHONPATH=src .venv/bin/python -m scorer fakes runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m scorer score runs/stage4/main

Stage B (docs/ASAMA_B_PROTOKOL.md; TRUTH and RULINGS are described in truth.py):

    ... -m scorer check-truth TRUTH                       before the freeze
    ... -m scorer fakes BATCH --truth TRUTH               old and new fake remedies
    ... -m scorer interim BATCH --truth TRUTH             between rounds: three numbers
    ... -m scorer disputes BATCH --truth TRUTH            between rounds, for the world auditor
    ... -m scorer protocol BATCH --truth TRUTH --rulings RULINGS

`score` and `protocol` print the report and keep it under <batch>/scores/. `protocol`
refuses while runs are still to be made; --closed --reason TEXT says that none will be.
It closes the batch for good before it counts: the runner starts nothing there any more.
For the same reason `score` refuses a batch that ran with the router. `interim`
ends with 0 only if all its numbers are 0, and `disputes` shows no arm, run or number of
runs; give both the --rulings made so far. An error in either says only its kind.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.record import to_json

from . import protocol
from .fakes import run_fakes
from .score import Score, as_text
from .truth import Invalid, load_rulings, load_truth, sha256


FREEZE = "dondurma-2"  # the tag of section 7


def _keep(batch: Path, report: dict[str, Any], text: str) -> None:
    folder = batch / "scores"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(folder / f"{stamp}.json", "x", encoding="utf-8") as file:
        json.dump(report, file, indent=1)
    with open(folder / f"{stamp}.txt", "x", encoding="utf-8") as file:
        file.write(text)
    print(text)


def _between_rounds(args: argparse.Namespace) -> int:
    """`interim` and `disputes`. An error shows only its kind: a message could name a run."""
    try:
        truth = load_truth(args.truth)
        scored = protocol.Protocol(args.batch, truth, load_rulings(args.rulings, truth))
        found = scored.interim() if args.command == "interim" else scored.undecided()
    except Exception as error:
        print(f"could not be counted: {type(error).__name__}", file=sys.stderr)
        return 2
    if args.command == "disputes":
        print(json.dumps({i: {"case_id": case, "verdict": claim.verdict,
                              "actions": to_json(protocol.in_plain_order(claim.actions))}
                          for i, (case, claim) in found.items()}, indent=1))
        return 0
    for name, count in found.items():
        print(f"{name}: {count}")
    return 1 if any(found.values()) else 0


def _frozen_problem(truth: Path) -> str | None:
    """Why the truth file is not the one of the freeze (section 7), if so."""
    path = truth.resolve()
    shown = subprocess.run(["git", "-C", str(path.parent), "show", f"{FREEZE}:./{path.name}"],
                           capture_output=True)
    if shown.returncode:
        return f"the truth file could not be found under the tag {FREEZE}"
    return None if shown.stdout == path.read_bytes() else \
        f"the truth file differs from the one under the tag {FREEZE}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scorer", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("score", "fakes", "interim", "disputes", "protocol"):
        sub = commands.add_parser(name)
        sub.add_argument("batch", type=Path)
        if name == "score":
            sub.add_argument("--repeats", type=int, default=3)
        else:
            sub.add_argument("--truth", type=Path, required=name != "fakes")
        if name in ("interim", "disputes", "protocol"):
            sub.add_argument("--rulings", type=Path)
        if name == "protocol":
            sub.add_argument("--closed", action="store_true")
            sub.add_argument("--reason", default="", help="why runs stay undone; needs --closed")
    commands.add_parser("check-truth").add_argument("truth", type=Path)
    args = parser.parse_args(argv)
    if args.command == "protocol" and args.closed != bool(args.reason.strip()):
        parser.error("--closed and --reason belong together")
    if args.command in ("interim", "disputes"):
        return _between_rounds(args)
    if args.command == "score":
        if protocol.is_routed(args.batch):
            print("a stage B batch is scored with `protocol`, which closes it first", file=sys.stderr)
            return 2
        report = Score(args.batch, args.repeats).report()
        _keep(args.batch, report, as_text(report))
        return 0
    try:
        truth = load_truth(args.truth) if args.truth else None
        if args.command == "check-truth":
            print(f"valid: {len(truth)} worlds, sha256 {sha256(args.truth)}")
            return 0
        if args.command == "fakes":
            from gate import CodeGate
            from runner.__main__ import all_worlds, heldout_worlds

            return 1 if run_fakes(args.batch, all_worlds() | heldout_worlds(),
                                  lambda lab, rec: CodeGate(lab, rec, workers=3), truth) else 0
        scored = protocol.Protocol(args.batch, truth, load_rulings(args.rulings, truth))
        report = scored.report(args.closed, args.reason.strip())
    except (Invalid, protocol.NotFinished) as error:
        print(error, file=sys.stderr)
        return 2
    report["files"] = {"truth_sha256": sha256(args.truth), "rulings_sha256": sha256(args.rulings)}
    if problem := _frozen_problem(args.truth):
        report["warnings"].append(problem)
    _keep(args.batch, report, protocol.as_text(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
