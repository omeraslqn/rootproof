"""Set the trap yourself, from the repository root:

    PYTHONPATH=src .venv/bin/python -m trap

It asks for the hidden cause, the limit and the task names. Without a terminal it reads
them as one line of JSON from standard input, so the choice is in no argument list:

    echo '{"cause": "setting", "limit": 2, "tasks": ["A", "B", "C", "D", "E"]}' | ... -m trap

Exit status: 0 the run finished, whatever the verdict; 1 it did not; 2 the input was refused.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from runner.batch import Refused

from .run import NOTE, run
from .setup import CAUSES, DEFAULT_TASKS, LIMITS, SetupError, least_tasks, read_setup


def ask() -> dict:
    cause = input(f"Hidden cause ({' or '.join(CAUSES)}): ").strip()
    limit = input(f"Limit of the column ({LIMITS[0]} to {LIMITS[-1]}): ").strip()
    limit = int(limit) if limit.isascii() and limit.isdigit() else limit
    least = least_tasks(limit) if limit in LIMITS else len(DEFAULT_TASKS)
    print(f"Task names, one per line, at least {least}. An empty line ends the list; "
          "an empty list takes ready names.")
    tasks = []
    while line := input("> "):
        tasks.append(line)
    return {"cause": cause, "limit": limit, "tasks": tasks or list(DEFAULT_TASKS[:least])}


def main() -> int:
    parser = argparse.ArgumentParser(prog="trap", description=NOTE)
    parser.add_argument("--out", type=Path, help="a new folder; its name must not tell the cause")
    args = parser.parse_args()
    try:
        setup = read_setup(ask() if sys.stdin.isatty() else json.loads(sys.stdin.readline()))
        if args.out and args.out.exists():
            raise SetupError([f"{args.out} already exists."])
    except SetupError as error:
        print("\n".join(error.problems), file=sys.stderr)
        return 2
    except (ValueError, RecursionError):  # the second: nested too deeply
        print("The input is not one line of JSON.", file=sys.stderr)
        return 2
    try:
        found = run(setup, args.out)
    except (Refused, RuntimeError) as error:
        print(f"The run did not finish: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 1
    print(f"\nVerdict of the gate: {found['verdict'] or 'none, the run did not finish'}")
    print(f"Hidden cause, revealed now: {setup.cause} ({found['expected']})")
    print(f"Result: {found['outcome'].replace('_', ' ')}\n{NOTE}")
    return 0 if found["verdict"] else 1


if __name__ == "__main__":
    sys.exit(main())
