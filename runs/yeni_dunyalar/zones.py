"""Simulation only (addOneMonthToDate rebuilt here): which server zones pass the corrected E and H probes?"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

NY, UTC = ZoneInfo("America/New_York"), timezone.utc


def ny(text):
    return datetime.fromisoformat(text).replace(tzinfo=NY).astimezone(UTC)


def moved(d, zone):
    local = d.astimezone(ZoneInfo(zone))
    y, m = (local.year, local.month + 1) if local.month < 12 else (local.year + 1, 1)
    first = datetime(y, m, 1, local.hour, local.minute)
    return (first + timedelta(days=local.day - 1)).replace(tzinfo=ZoneInfo(zone)).astimezone(UTC)


PAIRS = {"E": [("2027-01-31T09:00", "2027-02-28T09:00"), ("2027-04-30T14:00", "2027-05-30T14:00")],
         "H": [("2027-02-15T09:00", "2027-03-15T09:00"), ("2027-03-01T00:30", "2027-04-01T00:30"),
               ("2027-04-30T23:30", "2027-05-30T23:30")]}
zones = sorted(z for z in available_timezones() if z != "localtime")
out = {k: {"first pair only": [z for z in zones if moved(ny(p[0][0]), z) == ny(p[0][1])],
           "all pairs": [z for z in zones if all(moved(ny(a), z) == ny(b) for a, b in p)]}
       for k, p in PAIRS.items()}
Path(__file__).with_name("zones.json").write_text(json.dumps(out, indent=1))
print({k: {n: len(v) for n, v in o.items()} for k, o in out.items()}, out["H"]["all pairs"], out["E"]["all pairs"])
