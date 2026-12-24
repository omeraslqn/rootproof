"""Run after the batch, in its own process, from the repository root.

Stage 4:

    PYTHONPATH=src .venv/bin/python -m scorer fakes runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m scorer score runs/stage4/main

Stage B (docs/ASAMA_B_PROTOKOL.md; TRUTH and RULINGS are described in truth.py):

    ... -m scorer check-truth TRUTH                       before the freeze
    ... -m scorer fakes BATCH --truth TRUTH               old and new fake remedies
    ... -m scorer interim BATCH --truth TRUTH             between rounds: two numbers
    ... -m scorer disputes BATCH --truth TRUTH            for the world auditor, no arms shown
    ... -m scorer protocol BATCH --truth TRUTH --rulings RULINGS

`score` and `protocol` print the report and keep it under <batch>/scores/. `protocol`
and `disputes` refuse while runs are still to be made; --closed says that none will be.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.record import to_json

from . import protocol
from .fakes import run_fakes
from .score import Score, as_text
from .truth import Invalid, load_rulings, load_truth, sha256


def _keep(batch: Path, report: dict[str, Any], text: str) -> None:
    folder = batch / "scores"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(folder / f"{stamp}.json", "x", encoding="utf-8") as file:
        json.dump(report, file, indent=1)
    with open(folder / f"{stamp}.txt", "x", encoding="utf-8") as file:
        file.write(text)
    print(text)


def _interim(args: argparse.Namespace) -> int:
    """Two numbers and nothing else, not even in an error: a message could name a run."""
    try:
        truth = load_truth(args.truth)
        found = protocol.Protocol(args.batch, truth, load_rulings(args.rulings, truth)).interim()
    except Exception as error:
        print(f"could not be counted: {type(error).__name__}", file=sys.stderr)
        return 2
    for name, count in found.items():
        print(f"{name}: {count}")
    return 1 if any(found.values()) else 0


def _disputes(scored: protocol.Protocol, closed: bool) -> int:
    if scored.open_slots() and not closed:
        raise protocol.NotFinished("runs are still to be made")
    print(json.dumps({i: {"case_id": case, "verdict": claim.verdict, "actions": to_json(claim.actions)}
                      for i, (case, claim) in scored.undecided().items()}, indent=1))
    return 0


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
        if name in ("disputes", "protocol"):
            sub.add_argument("--closed", action="store_true")
    commands.add_parser("check-truth").add_argument("truth", type=Path)
    args = parser.parse_args(argv)
    if args.command == "interim":
        return _interim(args)
    if args.command == "score":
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
            from runner.__main__ import all_worlds

            return 1 if run_fakes(args.batch, all_worlds(),
                                  lambda lab, rec: CodeGate(lab, rec, workers=3), truth) else 0
        scored = protocol.Protocol(args.batch, truth, load_rulings(args.rulings, truth))
        if args.command == "disputes":
            return _disputes(scored, args.closed)
        report = scored.report(args.closed)
    except (Invalid, protocol.NotFinished) as error:
        print(error, file=sys.stderr)
        return 2
    report["files"] = {"truth_sha256": sha256(args.truth), "rulings_sha256": sha256(args.rulings)}
    _keep(args.batch, report, protocol.as_text(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
