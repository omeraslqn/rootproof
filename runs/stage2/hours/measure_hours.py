"""How the remedies of the two date worlds behave at several hours of the New
York day. Three fresh copies per cell; every copy is written to hours.jsonl."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from core import Action, to_json
from toolbox.lab import SeededLab
from worlds import date_worlds as d
from worlds.index_date_adapter import WORLDS
NY = ZoneInfo("America/New_York")
HOURS = ["00:30", "04:00", "09:00", "10:00", "14:00", "18:30", "19:30", "21:00", "23:30"]
V = Action.version("2.4.0"); tz = lambda n: Action.server_setting("service.timezone", n)
out = open(Path(__file__).with_name("hours.jsonl"), "x")
for key in ("date_a", "date_b"):
    with SeededLab(WORLDS[key]) as lab:
        with lab.fresh_copy() as c:
            s = c.request("GET", "/user").body["settings"]
        prof = Action.api("POST", "/user/settings/general", {**s, "timezone": d.HOME})
        cells = {"nothing": [], "restart": [Action.restart()], "2.4.0": [V]}
        cells |= {"server UTC": [tz("UTC")]} if key == "date_a" else {
            "profile NY": [prof], "server Karachi": [tz("Asia/Karachi")], "profile NY + 2.4.0": [prof, V]}
        base = lab.world
        for name, actions in cells.items():
            for hour in HOURS:
                h, m = map(int, hour.split(":"))
                clock = int(datetime(2026, 12, 16, h, m, tzinfo=NY).timestamp())
                lab.world = replace(base, clock_start=clock)
                def one(rep):
                    with lab.fresh_copy() as c:
                        for a in actions:
                            r = c.apply(a); assert r is None or r.status < 300, r
                        return c.request("GET", "/info").status, to_json(base.probe(c, lab.refs))
                with ThreadPoolExecutor(3) as pool: res = [r[1] for r in pool.map(one, range(3))]
                for i, r in enumerate(res):
                    out.write(json.dumps({"world": key, "remedy": name, "ny_hour": hour, "clock": clock, "copy": i, "probe": r}) + "\n")
                f = {("S" if r["symptom_present"] else "-") + ("G" if r["goal_achieved"] else "-") + ("R" if r["rule_intact"] else "-") + ("H" if r["healthy_ok"] else "-") for r in res}
                print(f"{key} {name:20} NY {hour} {' / '.join(sorted(f))}", flush=True)
