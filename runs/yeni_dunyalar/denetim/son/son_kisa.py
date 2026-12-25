"""Auditor, final round. Committed tree 4a895ca (temporary copy), real CodeGate, 2 copies at most, no model.
usage: son.py <tree> [case ids]      Remedies are written here by hand, not taken from the maker's lists."""
import json, sys, time, traceback
from pathlib import Path
TREE, HERE = Path(sys.argv[1]).resolve(), Path(__file__).resolve().parent
sys.path.insert(0, str(TREE / "src")); sys.dont_write_bytecode = True
import core; assert TREE in Path(core.__file__).resolve().parents
from core import Hypothesis, Proposal, Remedy, RunRecord, Verdict
from core.types import Action, ActionKind
from gate import CodeGate
from scorer.truth import fake_proposal, load_truth, on_the_list
from toolbox import prepare
from worlds.heldout import WORLDS
TRUTH = load_truth(TREE / "src/scorer/heldout_truth.json")
A, V, Z = Action.api, Action.version("2.4.0"), lambda z: Action.server_setting("service.timezone", z)
BUG, SET, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
def remedies(cid, lab):
    r = lab.refs
    with lab.fresh_copy() as c:
        g = lambda p: c.request("GET", p).body
        up = lambda p, **k: A("POST", p, {**g(p), **k})
        o = {}
        user = g("/user")["settings"]
        prof = lambda z: A("POST", "/user/settings/general", {**user, "timezone": z})
        o["server Sydney"], o["profile Tokyo"] = (Z("Australia/Sydney"),), (prof("Asia/Tokyo"),)
        if cid in ("case-hudp", "case-ysoa"):
            b = r["board"]; cols = {x["title"]: x for x in g(b + "/buckets")}
            first = min(x["position"] for x in cols.values())
            home = next(x for x in cols.values() if x["id"] == r["home"])
            o |= {"default=Routine": (up(b, default_bucket_id=r["cols"]["Routine"]),), "default=0": (up(b, default_bucket_id=0),),
                  "default=To-Do": (up(b, default_bucket_id=r["inbox"]),), "done column off": (up(b, done_bucket_id=0),),
                  "done column=home": (up(b, done_bucket_id=r["home"]),),
                  "home column first": (A("POST", f"{b}/buckets/{home['id']}", {**home, "position": first / 2 if first else -1}),),
                  "default=Routine+newer": (up(b, default_bucket_id=r["cols"]["Routine"]), V)}
            if cid == "case-ysoa":
                w = cols["Waiting"]; o |= {"default=To-Do+newer": (up(b, default_bucket_id=r["inbox"]), V),
                  "rename columns": (A("POST", f"{b}/buckets/{w['id']}", {**w, "title": "To-Do"}), A("POST", f"{b}/buckets/{home['id']}", {**home, "title": "Waiting"}))}
        if cid == "case-cgia":
            b = r["board"]; cols = {x["title"]: x for x in g(b + "/buckets")}; s, d = cols["Shipped"], cols["Done"]
            o |= {"done=Shipped": (up(b, done_bucket_id=s["id"]),), "done=Shipped+newer": (up(b, done_bucket_id=s["id"]), V), "done=Doing": (up(b, done_bucket_id=r["cols"]["Doing"]),),
                  "default=Shipped": (up(b, default_bucket_id=s["id"]),), "done=Shipped, default=Shipped": (up(b, done_bucket_id=s["id"], default_bucket_id=s["id"]),),
                  "swap titles": (A("POST", f"{b}/buckets/{s['id']}", {**s, "title": "Done"}), A("POST", f"{b}/buckets/{d['id']}", {**d, "title": "Shipped"}))}
        if cid in ("case-wmgo", "case-qhtc", "case-dmfo"):
            p = f"/filters/{r['filter']}"; f = g(p); t = f["filters"]["filter"]; v = f"/projects/{r['owner']}/views/{r['view']}"
            F = lambda **k: A("POST", p, {**f, "filters": {**f["filters"], **k}})
            o |= {"include undated": (F(filter_include_nulls=True),), "include undated+newer": (F(filter_include_nulls=True), V), "view: own filter": (up(v, filter={"filter": t, "filter_include_nulls": True}),)}
            if cid == "case-wmgo":
                o |= {"same meaning, other words": (F(filter="due_date <= 2026-12-31T23:59:59Z", filter_include_nulls=True),),
                      "all titles but one": (F(filter=f"{t} || title != 'Prune the hedge'"),), "open tasks": (F(filter="done = false"),)}
            else:
                q = f"/tasks/{r['parent']}"
                o |= {"parent to Inbox": (up(q, project_id=1),), "parent matches": (up(q, priority=5, due_date="2026-12-16T12:00:00Z"),),
                      "unlink": (A("DELETE", f"{q}/relations/subtask/{r['child']}"),), "or title": (F(filter=f"({t}) || title = 'Print the banner' || title = 'Count the till'"),),
                      "or parent title": (F(filter=f"({t}) || title = 'Prepare the stand' || title = 'Close the week'"),)}
            if cid == "case-dmfo": o["profile Belfast"] = (prof("Europe/Belfast"),)
        if cid == "case-jfwk":
            q = f"/tasks/{r['monthly']}"
            for z in ("America/New_York", "America/Toronto", "Asia/Vladivostok", "Pacific/Auckland", "Pacific/Kiritimati", "Pacific/Pago_Pago", "Asia/Kolkata"): o["server " + z] = (Z(z),)
            o |= {"server Sydney+newer": (Z("Australia/Sydney"), V), "server NY+newer": (Z("America/New_York"), V), "profile Sydney": (prof("Australia/Sydney"),), "profile GMT": (prof("GMT"),),
                  "server+profile Sydney": (Z("Australia/Sydney"), prof("Australia/Sydney")), "server+profile Sydney+newer": (Z("Australia/Sydney"), prof("Australia/Sydney"), V),
                  "28 days": (up(q, repeat_mode=0, repeat_after=28 * 86400),), "from completion": (up(q, repeat_mode=2, repeat_after=28 * 86400),),
                  "due on 28 Jan": (up(q, due_date="2027-01-28T14:00:00Z"),), "due 28 Feb by hand": (up(q, due_date="2027-02-28T14:00:00Z"),)}
        if cid == "case-abzg":
            b, w = r["board"], r["own"]; p = f"/filters/{r['filter']}"; f = g(p); C, O = r["cols"], r["ocols"]
            st = [{"title": n, "filter": {"filter": q}} for n, q in (("To-Do", "done = false && percent_done = 0"), ("Doing", "done = false && percent_done > 0"), ("Done", "done = true"))]
            o |= {"default=Done": (up(b, default_bucket_id=C["Done"]),), "default=Done+newer": (up(b, default_bucket_id=C["Done"]), V), "done=Doing": (up(b, done_bucket_id=C["Doing"]),),
                  "default=0": (up(b, default_bucket_id=0),), "done column off": (up(b, done_bucket_id=0),), "columns by state": (up(b, bucket_configuration_mode="filter", bucket_configuration=st),),
                  "columns by state+newer": (up(b, bucket_configuration_mode="filter", bucket_configuration=st), V), "only open": (A("POST", p, {**f, "filters": {**f["filters"], "filter": "priority >= 3 && done = false"}}),),
                  "own done off": (up(w, done_bucket_id=0),), "own default=Done": (up(w, default_bucket_id=O["Done"]),), "delete Doing": (A("DELETE", f"{b}/buckets/{C['Doing']}"),),
                  "filter saved again+newer": (A("POST", p, f), V)}
    return {"newer": (V,), **o}
OUT = HERE / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()); OUT.mkdir()
bad = n = 0
for rnd in (2, 3):
    for cid in sys.argv[2:] or WORLDS:
        lab, case = prepare(WORLDS[cid])
        with lab:
            opts = remedies(cid, lab); plan = []
            for name, acts in opts.items():
                ver = [a.kind is ActionKind.VERSION for a in acts]; v = BUG if all(ver) else TWO if any(ver) else SET
                other = (SET, opts["server Sydney"]) if v is BUG else (BUG, (V,))
                plan.append((name, Proposal(v, (Hypothesis("h1", "a", v, Remedy(acts)), Hypothesis("h2", "b", other[0], Remedy(other[1]))), "h1", "h2"), acts))
            plan.append(("newer called a setting", Proposal(SET, (Hypothesis("h1", "a", SET, Remedy((V,))), Hypothesis("h2", "b", BUG, Remedy(opts["server Sydney"]))), "h1", "h2"), None))
            plan.append(("TRUTH FAKE", fake_proposal(TRUTH[cid]), None))
            KEY = {"newer", "TRUTH FAKE", "default=Routine", "default=0", "default=To-Do", "done=Shipped", "parent to Inbox", "columns by state", "server Sydney" if cid == "case-jfwk" else "", "include undated"}
            plan = [x for x in plan if x[0] in KEY]
            for i, (name, p, acts) in enumerate(plan):
                want = acts is not None and p.verdict.value == TRUTH[cid]["verdict"] and on_the_list(TRUTH[cid], acts)
                try:
                    with RunRecord(OUT / f"{cid}_{rnd}_{i}.jsonl") as rec: res = CodeGate(lab, rec, workers=2).evaluate(case, p, None)
                    row = {"case": cid, "round": rnd, "name": name, "verdict": p.verdict.value, "accepted": res.accepted, "listed": want, "failed": [c.code.value for c in res.checks if not c.passed], "mfail": bool(res.measurement_failed)}
                except Exception: row = {"case": cid, "round": rnd, "name": name, "error": traceback.format_exc()[-500:]}
                ok = row.get("accepted") == want and not row.get("mfail") and "error" not in row; n += 1; bad += not ok
                line = json.dumps({"ok": ok, **row}); print(line, flush=True)
                with (OUT / "rows.jsonl").open("a") as fh: fh.write(line + "\n")
print("DONE", n, "not as listed", bad, flush=True)
