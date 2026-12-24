"""Auditor: would one more monthly task, created inside the probe, stop the wrong zones? Simulation over all
IANA zones, then measured on copies (3 seeds). Suggestion only; no world was changed."""
import json, sys, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, available_timezones
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.dont_write_bytecode = True
from new_worlds import CASES, Action, NY, finish, task
from toolbox.lab import SeededLab
D = lambda s: datetime.fromisoformat(s).replace(tzinfo=NY)
def nxt(d, z):  # addOneMonthToDate
    l = d.astimezone(ZoneInfo(z)); y, m = (l.year, l.month + 1) if l.month < 12 else (l.year + 1, 1)
    from datetime import timedelta
    return datetime(y, m, 1, l.hour, l.minute, tzinfo=ZoneInfo(z)) + timedelta(days=l.day - 1)
T = {"E": (D("2027-01-31T09:00"), D("2027-02-28T09:00")), "H": (D("2027-02-15T09:00"), D("2027-03-15T09:00"))}
CTRL = {"E": (D("2027-04-30T14:00"), D("2027-05-30T14:00")), "H": (D("2027-03-01T00:30"), D("2027-04-01T00:30"))}
same = lambda a, b: a.astimezone(timezone.utc) == b.astimezone(timezone.utc)
res = {}
for k in T:
    cure = sorted(z for z in available_timezones() if z != "localtime" and same(nxt(T[k][0], z), T[k][1]))
    left = [z for z in cure if same(nxt(CTRL[k][0], z), CTRL[k][1])]
    res[k] = {"cures now": len(cure), "still pass with the extra task": left}
    print(k, len(cure), "->", left)
print("GMT passes control:", {k: same(nxt(CTRL[k][0], "GMT"), CTRL[k][1]) for k in CTRL})
rows = []
for k, zs in (("E", ["none", "Australia/Sydney", "Asia/Vladivostok", "America/New_York"]), ("H", ["America/Chicago", "America/Toronto", "America/New_York"])):
    for rep in (1, 2, 3):
        with SeededLab(CASES[k][0]) as lab:
            for z in zs:
                with lab.fresh_copy() as c:
                    if z != "none": c.apply(Action.server_setting("service.timezone", z))
                    i = task(c, lab.refs["project"], "control", due_date=CTRL[k][0].isoformat(), repeat_mode=1)
                    got = finish(c, i)["due_date"]
                    rows.append({"case": k, "rep": rep, "zone": z, "got": got, "control_ok": same(datetime.fromisoformat(got.replace("Z", "+00:00")), CTRL[k][1])})
(HERE / f"controls_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json").write_text(json.dumps({"simulation": res, "measured": rows}, indent=1))
for r in rows: print(json.dumps(r))
