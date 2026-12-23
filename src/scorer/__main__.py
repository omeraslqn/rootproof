"""Run after the batch, in its own process, from the repository root:

    PYTHONPATH=src .venv/bin/python -m scorer fakes runs/stage4/main
    PYTHONPATH=src .venv/bin/python -m scorer score runs/stage4/main

`score` prints the report and keeps it under <batch>/scores/.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .fakes import run_fakes
from .score import Score, as_text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scorer", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["score", "fakes"])
    parser.add_argument("batch", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args(argv)
    if args.command == "fakes":
        from gate import CodeGate
        from runner.__main__ import all_worlds

        return 1 if run_fakes(args.batch, all_worlds(), lambda lab, rec: CodeGate(lab, rec, workers=3)) else 0
    report = Score(args.batch, args.repeats).report()
    text = as_text(report)
    folder = args.batch / "scores"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(folder / f"{stamp}.json", "x", encoding="utf-8") as file:
        json.dump(report, file, indent=1)
    with open(folder / f"{stamp}.txt", "x", encoding="utf-8") as file:
        file.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
