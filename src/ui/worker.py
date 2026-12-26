"""Run one engine process and make sure that nothing of it is left afterwards.

    python -m ui.worker --out runs/ui/live/<id> -- <command of the engine>

The page starts it. The engine and all its copies are one process group. A stop is a file
in the run's folder, so asking twice changes nothing, and a new server can ask as well. The
engine then gets exactly one SIGINT and some time to record its end. However it ends, the
whole group is killed and waited for before the outcome is written to worker.json. If this
process is killed itself, the engine notices it and ends the group (see `engine.py`).

With --pass-line, the first line of standard input is handed on to the engine. It is input
of a person that must not be in an argument list, a file or a log.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

GRACE_S = 20  # from the stop to the end by force
STOPPED = {"page": "Stopped by a person.", "server": "Stopped, because the server of the page was closed.",
           "signal": "Stopped from outside the page."}


def ask_to_stop(out: Path, by: str) -> None:
    """The first one who asks is recorded; asking again changes nothing."""
    try:
        with open(out / "stop.json", "x", encoding="utf-8") as file:
            json.dump({"by": by}, file)
    except FileExistsError:
        pass


def end_group(group: int) -> None:
    """Kill every process of the group and wait until all of them are gone."""
    while True:
        try:
            os.killpg(group, signal.SIGKILL)
        except ProcessLookupError:
            return
        except PermissionError:  # macOS: only processes that are just ending are left
            pass
        time.sleep(0.02)


def supervise(command: list[str], out: Path, line: bytes = b"") -> dict:
    private = tempfile.mkdtemp(prefix="app-")  # all data of the copies
    engine = subprocess.Popen(command, stdin=subprocess.PIPE, process_group=0,
                              env={**os.environ, "TMPDIR": private})
    try:
        if line:
            try:
                engine.stdin.write(line)
                engine.stdin.flush()  # but not closed: see `end_with_the_worker`
            except BrokenPipeError:  # it has ended already; told below
                pass
        force_at = None
        while engine.poll() is None and (force_at is None or time.monotonic() < force_at):
            if force_at is None and (out / "stop.json").exists():
                engine.send_signal(signal.SIGINT)
                force_at = time.monotonic() + GRACE_S
            time.sleep(0.05)
    finally:
        if engine.poll() is None:
            engine.kill()
            engine.wait()
        end_group(engine.pid)
        shutil.rmtree(private, ignore_errors=True)
    told = out / "engine.json"
    outcome = json.loads(told.read_text(encoding="utf-8")) if told.exists() else {
        "state": "failed", "message": f"The engine ended without an outcome (exit {engine.returncode})."}
    if outcome["state"] != "done" and (out / "stop.json").exists():
        outcome = {"state": "stopped", "message": STOPPED["page"]}
        try:
            by = json.loads((out / "stop.json").read_text(encoding="utf-8"))["by"]
            outcome["message"] = STOPPED[by]
        except (ValueError, KeyError):  # being written just now
            pass
    return outcome


def main() -> int:
    parser = argparse.ArgumentParser(prog="ui.worker")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pass-line", action="store_true")
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    line = sys.stdin.buffer.readline() if args.pass_line else b""
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda *_: ask_to_stop(args.out, "signal"))
    with open(args.out.parent.parent / "worker.lock", "a") as lock:
        for _ in range(20):
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                outcome = supervise(args.command, args.out, line)
                break
            except BlockingIOError:
                time.sleep(0.1)
        else:
            outcome = {"state": "refused", "message": "another run is still going"}
        fresh = args.out / "worker.new"
        fresh.write_text(json.dumps(outcome) + "\n", encoding="utf-8")
        fresh.replace(args.out / "worker.json")
    return 0 if outcome["state"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
