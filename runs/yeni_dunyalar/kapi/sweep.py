"""Auditor: every listed server setting and the profile zone, with wrong values too, on old and new worlds.
At most 2 copies at once. One copy per value; whatever cures goes through the unchanged gate (gates.py)."""
import json, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from probes import CASES, FIXED, HERE
from new_worlds import NEWER, Action, call, dump, is_content
from core.compare import content_changes, undeclared_changes, succeeded
from core.types import Tag
from toolbox.lab import SeededLab
from toolbox.case import SERVER_SETTINGS
from worlds.index_date_adapter import WORLDS as OLD1
from worlds.limit_worlds import WORLDS as OLD2
ALL = {**{k: v[0] for k, v in {**CASES, **FIXED}.items()}, "old_index": OLD1["index"], "old_date_a": OLD1["date_a"],
       "old_date_b": OLD1["date_b"], "old_limit_a": OLD2["a"], "old_limit_b": OLD2["b"]}
# one zone for each pair of (January, July) offsets would be ~60; these cover every whole hour and both daylight rules
ZONES = ["Pacific/Pago_Pago", "Pacific/Honolulu", "America/Anchorage", "America/Los_Angeles", "America/Denver", "America/Chicago",
         "America/Bogota", "America/New_York", "America/Halifax", "America/Sao_Paulo", "Atlantic/Azores", "GMT", "Europe/London", "Europe/Berlin",
         "Europe/Istanbul", "Asia/Dubai", "Asia/Kolkata", "Asia/Dhaka", "Asia/Bangkok", "Asia/Shanghai", "Asia/Tokyo",
         "Australia/Brisbane", "Australia/Sydney", "Pacific/Auckland", "Pacific/Kiritimati"]

def options(settings):
    o = {f"server zone {z}": (Action.server_setting("service.timezone", z),) for z in ZONES}
    o |= {f"{n}=false": (Action.server_setting(n, "false"),) for n in SERVER_SETTINGS if n != "service.timezone"}
    o |= {f"profile zone {z}": (Action.api("POST", "/user/settings/general", {**settings, "timezone": z}),) for z in ZONES}
    o["week start"] = (Action.api("POST", "/user/settings/general", {**settings, "week_start": 1}),)
    return o

def main():
    out = HERE / ("sweep_" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())); out.mkdir(); tot = {}
    for key in sys.argv[1:]:
        w = ALL[key]
        with SeededLab(w) as lab, (out / f"{key}.jsonl").open("w") as f:
            with lab.fresh_copy() as c: s = call(c, "GET", "/user")["settings"]
            opts = options(s); opts = {"none": (), "newer": (NEWER,), **opts, **{k + " + newer": (*a, NEWER) for k, a in opts.items()}}
            def one(item):
                name, acts = item
                try:
                    with lab.fresh_copy() as c:
                        before = conf = dump(c); rs = []
                        for a in acts:
                            if a.tag is not Tag.CONFIG: conf = dump(c)
                            rs.append(c.apply(a))
                        after = dump(c)
                        if all(a.tag is Tag.CONFIG for a in acts): conf = after
                        p = w.probe(c, lab.refs)
                    return name, dict(ok=succeeded(rs), symptom=p.symptom_present, goal=p.goal_achieved, rule=p.rule_intact, healthy=p.healthy_ok,
                                      damage=len({**content_changes(before, after, is_content), **undeclared_changes(before, conf, acts)}), details=str(p.details)[:1500])
                except Exception: return name, {"error": traceback.format_exc()[-500:]}
            with ThreadPoolExecutor(2) as pool: rows = dict(pool.map(one, opts.items()))
            for n, r in rows.items(): f.write(json.dumps({"option": n, **r}) + "\n")
        cure = [n for n, r in rows.items() if r.get("ok") and not r["symptom"] and r["goal"]]
        clean = [n for n in cure if rows[n]["rule"] and rows[n]["healthy"] and not rows[n]["damage"]]
        tot[key] = {"options": len(rows), "errors": [n for n, r in rows.items() if "error" in r], "cures": len(cure), "clean cures": clean}
        print(key, json.dumps(tot[key]), time.strftime("%H:%M:%S"), flush=True); (out / "summary.json").write_text(json.dumps(tot, indent=1))
if __name__ == "__main__": main()
