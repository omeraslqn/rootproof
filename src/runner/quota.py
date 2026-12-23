"""Free-quota bookkeeping shared by every process that uses the same key.

Free quota of gemini-3.5-flash-lite, read from the user's AI Studio screenshot
on 23 Dec 2026: 15 requests/min, 250K tokens/min, 500 requests/day. The daily
counter resets at 11:00 Turkish time (08:00 UTC; the provider resets at midnight
Pacific time, so this moves by an hour when US daylight saving starts). The
screenshot showed 14 requests while our own probe had recorded 6, so our count
can be too low: read the console and use `set_console_count`.

One append-only JSONL file holds every attempt, also failed and retried ones. A
lock file makes check-and-append one step across processes. Calls made without
this module (for example scripts/probe_gemini.py) are not seen here.
"""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

RESET_UTC_HOUR = 8  # 11:00 in Turkey
CALLS_PER_MINUTE = 12  # of 15
TOKENS_PER_MINUTE = 200_000  # of 250,000
DAILY_STOP = 480  # of 500; the count must stay below this
WINDOW_S = 60.0


class RequestTooLarge(ValueError):
    """One request alone exceeds the tokens allowed per minute."""


class DailyLimit(Exception):
    """Going on could reach the daily stop."""


def quota_day(moment: float) -> str:
    """The day a quota period starts on: 11:00 to 11:00 Turkish time."""
    start = datetime.fromtimestamp(moment, timezone.utc) - timedelta(hours=RESET_UTC_HOUR)
    return start.date().isoformat()


def _started(pid: int) -> str | None:
    """When this process started, or None if there is none (or only a dead one
    that nobody has collected yet)."""
    shown = subprocess.run(["/bin/ps", "-o", "stat=,lstart=", "-p", str(pid)], text=True,
                           capture_output=True, env={"LC_ALL": "C", "TZ": "UTC"}).stdout.split()
    return " ".join(shown[1:]) if shown and not shown[0].startswith("Z") else None


def this_process() -> dict[str, Any]:
    """The number alone is not enough: it is given out again, surely after a restart."""
    return {"pid": os.getpid(), "pid_started": _started(os.getpid())}


def is_alive(entry: Mapping[str, Any]) -> bool:
    """Whether the process that wrote `this_process()` into this entry still runs."""
    started = entry.get("pid_started")
    return started is not None and _started(entry["pid"]) == started


class QuotaLedger:
    def __init__(
        self, path: Path, clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.path = Path(path)
        self._clock = clock
        self.sleep = sleep

    # --- daily count ---------------------------------------------------------

    def used_today(self) -> int:
        with self._locked() as lines:
            return self._used(lines)

    def reserved(self) -> int:
        with self._locked() as lines:
            return self._reserved(lines)

    def set_console_count(self, seen: int, source: str) -> int:
        """Set today's count to what the provider's console shows, but not
        below the attempts recorded here. Returns the new count."""
        with self._locked() as lines:
            recorded = self._attempts(lines)
            offset = max(0, seen - recorded)
            self._append({"kind": "offset", "day": quota_day(self._clock()), "count": offset,
                          "console": seen, "source": source})
            return recorded + offset

    def reserve(self, run: str, calls: int) -> None:
        """Refuse a run if `calls` more requests might not stay below the daily stop."""
        with self._locked() as lines:
            used, held = self._used(lines), self._reserved(lines)
            if used + held + calls >= DAILY_STOP:
                raise DailyLimit(
                    f"{used} requests used today, {held} held by running runs, this run needs up "
                    f"to {calls}; the total must stay below {DAILY_STOP}")
            self._append({"kind": "reserve", "run": run, "count": calls, **this_process()})

    def pause(self, run: str, seconds: float) -> None:
        """Hold back every request of every process for a while."""
        with self._locked():
            self._append({"kind": "pause", "run": run, "until": self._clock() + seconds})

    def paused_for(self) -> float:
        with self._locked() as lines:
            return self._paused(lines)

    def release(self, run: str) -> None:
        with self._locked():
            self._append({"kind": "release", "run": run})

    # --- one request --------------------------------------------------------

    def acquire(self, run: str, tokens: int) -> str:
        """Wait for a free slot, then count one attempt. `tokens` is an estimate
        that `settle` replaces."""
        if tokens > TOKENS_PER_MINUTE:
            raise RequestTooLarge(f"one request of about {tokens} tokens exceeds the pace limit")
        while True:
            with self._locked() as lines:
                if self._used(lines) + 1 >= DAILY_STOP:
                    raise DailyLimit(f"{self._used(lines)} requests used today")
                wait = max(self._wait(lines, tokens), self._paused(lines))
                if wait <= 0:
                    name = uuid.uuid4().hex[:12]
                    self._append({"kind": "attempt", "id": name, "run": run,
                                  "day": quota_day(self._clock()), "tokens": tokens})
                    return name
            self.sleep(wait)

    def settle(self, attempt: str, status: int | None, tokens: int | None) -> None:
        with self._locked():
            self._append({"kind": "result", "id": attempt, "status": status, "tokens": tokens})

    # --- internals --------------------------------------------------------------

    def _wait(self, lines: list[dict[str, Any]], tokens: int) -> float:
        now = self._clock()
        actual = {e["id"]: e["tokens"] for e in lines if e["kind"] == "result" and e["tokens"]}
        recent = [(e["ts"], actual.get(e["id"], e["tokens"])) for e in lines
                  if e["kind"] == "attempt" and e["ts"] > now - WINDOW_S]
        if not recent:
            return 0.0
        # Even spacing keeps any 60 seconds at or below the limit.
        wait = max(ts for ts, _ in recent) + WINDOW_S / CALLS_PER_MINUTE - now
        total = tokens + sum(count for _, count in recent)
        for ts, count in sorted(recent):
            if total <= TOKENS_PER_MINUTE:
                break
            total -= count
            wait = max(wait, ts + WINDOW_S - now)
        return wait

    def _paused(self, lines: list[dict[str, Any]]) -> float:
        ends = [e["until"] for e in lines if e["kind"] == "pause"]
        return max(0.0, max(ends, default=0.0) - self._clock())

    def _attempts(self, lines: list[dict[str, Any]]) -> int:
        today = quota_day(self._clock())
        return sum(e["kind"] == "attempt" and e["day"] == today for e in lines)

    def _used(self, lines: list[dict[str, Any]]) -> int:
        today = quota_day(self._clock())
        offsets = [e["count"] for e in lines if e["kind"] == "offset" and e["day"] == today]
        return self._attempts(lines) + (offsets[-1] if offsets else 0)

    def _reserved(self, lines: list[dict[str, Any]]) -> int:
        """Calls that runs in progress may still make. Dead processes hold none."""
        held: dict[str, int] = {}
        owner: dict[str, Mapping[str, Any]] = {}
        for e in lines:
            if e["kind"] == "reserve":
                held[e["run"]], owner[e["run"]] = e["count"], e
            elif e["kind"] == "release":
                held.pop(e["run"], None)
            elif e["kind"] == "attempt" and e["run"] in held:
                held[e["run"]] = max(0, held[e["run"]] - 1)
        return sum(count for run, count in held.items() if is_alive(owner[run]))

    @contextmanager
    def _locked(self) -> Iterator[list[dict[str, Any]]]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield self._read()

    def _read(self) -> list[dict[str, Any]]:
        """All entries. A crash can leave half a line; it goes to another file. An
        attempt is on disk before its request is sent, so no request is lost."""
        if not self.path.exists():
            return []
        text = self.path.read_text(encoding="utf-8", errors="replace")
        good, broken, entries = [], [], []
        for line in text.splitlines():
            try:
                entry = json.loads(line)
                entry["kind"], entry["ts"]
            except (ValueError, TypeError, KeyError):
                broken.append(line)
                continue
            good.append(line)
            entries.append(entry)
        if broken:
            aside = self.path.with_suffix(".broken")
            with open(aside, "a", encoding="utf-8") as file:
                file.write("".join(f"{line}\n" for line in broken))
            print(f"warning: {len(broken)} unreadable line(s) of {self.path} moved to {aside}",
                  file=sys.stderr)
        if broken or (text and not text.endswith("\n")):
            fresh = self.path.with_suffix(".new")
            with open(fresh, "w", encoding="utf-8") as file:
                file.write("".join(f"{line}\n" for line in good))
                file.flush()
                os.fsync(file.fileno())
            os.replace(fresh, self.path)
        return entries

    def _append(self, entry: dict[str, Any]) -> None:
        moment = self._clock()
        stamp = datetime.fromtimestamp(moment, timezone.utc).isoformat(timespec="milliseconds")
        with open(self.path, "a", encoding="utf-8") as file:
            file.write(json.dumps({"ts": moment, "utc": stamp, **entry}) + "\n")
            file.flush()
            os.fsync(file.fileno())
