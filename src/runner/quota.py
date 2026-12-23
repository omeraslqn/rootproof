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
import time
import uuid
from collections.abc import Callable, Iterator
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


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class QuotaLedger:
    def __init__(
        self, path: Path, clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.path = Path(path)
        self._clock, self._sleep = clock, sleep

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
        """Refuse a run whose worst case might not stay below the daily stop."""
        with self._locked() as lines:
            used, held = self._used(lines), self._reserved(lines)
            if used + held + calls >= DAILY_STOP:
                raise DailyLimit(
                    f"{used} requests used today, {held} held by running runs, this run needs up "
                    f"to {calls}; the total must stay below {DAILY_STOP}")
            self._append({"kind": "reserve", "run": run, "count": calls, "pid": os.getpid()})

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
                wait = self._wait(lines, tokens)
                if wait <= 0:
                    name = uuid.uuid4().hex[:12]
                    self._append({"kind": "attempt", "id": name, "run": run,
                                  "day": quota_day(self._clock()), "tokens": tokens})
                    return name
            self._sleep(wait)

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
        for e in lines:
            if e["kind"] == "reserve" and _alive(e["pid"]):
                held[e["run"]] = e["count"]
            elif e["kind"] == "release":
                held.pop(e["run"], None)
            elif e["kind"] == "attempt" and e["run"] in held:
                held[e["run"]] = max(0, held[e["run"]] - 1)
        return sum(held.values())

    @contextmanager
    def _locked(self) -> Iterator[list[dict[str, Any]]]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            text = self.path.read_text(encoding="utf-8") if self.path.exists() else ""
            yield [json.loads(line) for line in text.splitlines()]

    def _append(self, entry: dict[str, Any]) -> None:
        moment = self._clock()
        stamp = datetime.fromtimestamp(moment, timezone.utc).isoformat(timespec="milliseconds")
        with open(self.path, "a", encoding="utf-8") as file:
            file.write(json.dumps({"ts": moment, "utc": stamp, **entry}) + "\n")
            file.flush()
            os.fsync(file.fileno())
