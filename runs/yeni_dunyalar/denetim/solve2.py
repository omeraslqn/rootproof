"""Auditor: can the symptom be measured with the arms' own tools? Scripted, no model. Checks are
written from the case only (complaint, state, reads). Unchanged ArmToolbox, no gate."""
import json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.dont_write_bytecode = True
from new_worlds import CASES, NEWER
from core import ApiCall, Budget, Condition, Op, RunRecord, SymptomCheck
from toolbox import ArmToolbox
from toolbox.case import build_case
from toolbox.lab import SeededLab
out = HERE / ("solve2_" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())); out.mkdir()
C, G = Condition, lambda p: ApiCall("GET", p)
def tick(t, full, **k): return ApiCall("POST", f"/tasks/{t['id']}", {**full, "done": True} if not k else k)
def checks(key, lab, tb):
    r = lab.refs; rd = lambda p: tb.read_state(p).body
    if key[0] == "R":
        t = rd(f"/tasks/{r['weekly']}"); cols = rd(r["board"] + "/tasks"); i = [c["id"] for c in cols].index(r["home"])
        cond = (C(1, f"body.{i}.tasks.*.id", Op.NOT_CONTAINS, t["id"]),)
        j = [c["id"] for c in cols].index(r["inbox"]); wrong = (C(1, f"body.{j}.tasks.*.id", Op.CONTAINS, t["id"]),)
        if key != "R3": return {"in To-Do": SymptomCheck("c", (tick(t, t), G(r["board"] + "/tasks")), wrong),
            "in To-Do, short body": SymptomCheck("c", (tick(t, t, title=t["title"], done=True), G(r["board"] + "/tasks")), wrong)}
        return {"full body": SymptomCheck("c", (tick(t, t), G(r["board"] + "/tasks")), cond),
                "short body": SymptomCheck("c", (tick(t, t, title=t["title"], done=True), G(r["board"] + "/tasks")), cond)}
    if key == "L":
        t = rd(f"/tasks/{r['weekly']}"); cond = (C(1, "body.description", Op.CONTAINS, 'data-checked="true"'),)
        return {"full body": SymptomCheck("c", (tick(t, t), G(f"/tasks/{t['id']}")), cond)}
    if key == "F":
        return {"drag": SymptomCheck("c", (ApiCall("POST", f"{r['board']}/buckets/{r['cols']['Shipped']}/tasks", {"task_id": r["cards"][1]}),
                G(f"/tasks/{r['cards'][1]}")), (C(1, "body.done", Op.EQ, False),))}
    if key in "HE":
        t = rd(f"/tasks/{r['monthly']}"); want = "2027-03-15T13:00:00Z" if key == "H" else "2027-02-28T14:00:00Z"
        bad = "2027-03-15T14:00:00Z" if key == "H" else "2027-03-03T14:00:00Z"
        return {"equals the wrong value": SymptomCheck("c", (tick(t, t), G(f"/tasks/{t['id']}")), (C(1, "body.due_date", Op.EQ, bad),))}
    page = CASES[key][0].open_page(r)[0]
    title = {"S": "Print the banner", "G": "Renew the insurance"}.get(key, "Clean the shed")
    return {"page": SymptomCheck("c", (page,), (C(0, "body.*.title", Op.NOT_CONTAINS, title),))}
FIX = {"R1": None, "R2": "default=0", "R3": "default=0", "F": "done column=Shipped", "H": "server zone=NY", "N3": "include undated"}
rows = []
for key in sys.argv[1:]:
    w, cells = CASES[key]
    with SeededLab(w) as lab:
        case = build_case(lab); cc = cells(lab)
        tb = ArmToolbox(lab=lab, case=case, gate=None, budget=Budget(10, 2), events=RunRecord(out / f"{key}_events.jsonl"), raw=RunRecord(out / f"{key}_raw.jsonl"))
        for name, chk in checks(key, lab, tb).items():
            a = tb.check_symptom(chk); row = {"case": key, "check": name, "untouched": a.symptom_present, "error": a.error}
            row["newer"] = tb.try_version_or_restart(NEWER).symptom_present
            if FIX.get(key):
                fix = cc[FIX[key]]; row["fix"] = tb.try_actions(fix).symptom_present
                row["fix+newer"] = tb.try_version_or_restart(NEWER, fix).symptom_present
            rows.append(row); print(json.dumps(row), flush=True)
            (out / "summary.json").write_text(json.dumps(rows, indent=1))
