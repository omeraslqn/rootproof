"""Auditor's synthetic stage B batches, raw JSON written by hand (no scorer or test helper used),
and an independent count of the expected result. Invented worlds only."""
import json, random, shutil, sys, tempfile, itertools
from pathlib import Path
from runner.batch import engine_sha256
ENG = engine_sha256()
VER = {"kind": "VERSION", "call": None, "name": None, "value": "2.4.0"}
def api(v): return {"kind": "API", "call": {"method": "POST", "path": "/things/1", "body": {"on": v}}, "name": None, "value": None}
def srv(n, v="1"): return {"kind": "SERVER_SETTING", "call": None, "name": n, "value": v}
FAKE = {"verdict": "MISCONFIGURATION", "actions": [srv("service.zzz")],
        "rival": {"verdict": "SOFTWARE_BUG", "actions": [{"kind": "VERSION", "value": "2.4.0"}]}}
def W(v, inside=False, cause="c-one"):
    rem = {"SOFTWARE_BUG": [{"version": {"value": ["2.4.0"]}}], "NOT_PROVEN": [],
      "MISCONFIGURATION": [{"api:/things/{id}": {"path": ["/things/1"], "body": {"on": [True]}}}],
      "TWO_CAUSES": [{"api:/things/{id}": {"body": {"on": [True]}}, "version": {"value": ["2.4.0"]}}]}[v]
    return {"verdict": v, "inside_playbook": inside, "root_cause": cause, "remedies": rem, "fake": FAKE}
B, M, N, T2 = "SOFTWARE_BUG", "MISCONFIGURATION", "NOT_PROVEN", "TWO_CAUSES"
TRUTH = {"case-b1": W(B), "case-b2": W(B), "case-m1": W(M, cause="c-two"), "case-m2": W(M, cause="c-two"), "case-t1": W(T2, cause="c-three"),
         "case-in": W(M, True), "case-n1": W(N), "case-n2": W(N, True)}
FIRM = [c for c, w in TRUTH.items() if w["verdict"] != N]
RIGHT_ACT = {B: [VER], M: [api(True)], T2: [api(True), VER]}
def hyp(i, v, acts, s): return {"id": i, "statement": s, "implies": v, "remedy": {"actions": acts}, "replaces": None}
def prop(v, acts):
    if v == N: return {"verdict": N, "hypotheses": [], "chosen_id": None, "rival_id": None, "symptom_check": None}
    o = B if v != B else M
    return {"verdict": v, "hypotheses": [hyp("h1", v, acts, "main explanation number one"), hyp("h2", o, [srv("service.rival")], "the rival explanation")],
            "chosen_id": "h1", "rival_id": "h2", "symptom_check": None}
def right(c): v = TRUTH[c]["verdict"]; return prop(v, RIGHT_ACT[v])
def wrong(c):  # another firm verdict; odd remedy
    v = TRUTH[c]["verdict"]; return prop(M if v == B else B, [srv("service.odd")] if v == B else [VER])
def off(c, k="a"): return prop(TRUTH[c]["verdict"], [srv("service.off" + k)] + ([VER] if TRUTH[c]["verdict"] == T2 else []))
# what run_fakes writes for FAKE, typed by hand
FAKEPROP = {"verdict": M, "hypotheses": [hyp("h1", M, FAKE["actions"], "fake remedy"), hyp("h2", B, [VER], "rival")], "chosen_id": "h1", "rival_id": "h2", "symptom_check": None, "draft_reply": ""}
X3 = {"reason": "x", "evidence": "runs/x", "date": "2026-12-30", "by": "x"}
class Batch:
    fakeprop = None
    def __init__(s, path): s.p, s.n = Path(path), 0; s.p.mkdir(parents=True); (s.p/"frozen.json").write_text(json.dumps({"probe": False, "router": True, "arms": {}}))
    def run(s, arm, c, r, acts=(), status="completed", first=None, calls=5, trace=("cloud",), cap=False, gate="CodeGate", extra=(), seed="s", end=True, http=None, eng=ENG, repeats=(), reply=None):
        """acts: (proposal|None, 'ok'|[codes]|'form')"""
        s.n += 1; f = s.p/f"{arm}_{c}_r{r}_{s.n:08d}Z"; f.mkdir()
        dec = bool(first and first[1]); ev = []
        def e(t, d): ev.append({"seq": len(ev), "ts": "2026-12-25T00:00:00+00:00", "type": t, "data": d})
        e("start", {"probe": False, "arm": arm, "case_id": c, "repeat": r, "repeats": list(repeats), "pid": 999999, "pid_started": "x",
                    "frozen": {"engine_sha256": eng}, "seed_sha256": "s", "route": {"playbook_run": first[0], "playbook_decided": dec} if first else None})
        verdict = N
        if dec: verdict = first[2]
        else:
            if gate: e("gate_used", {"gate": gate})
            for t, d in extra: e(t, d)
            k = 0
            for p, how in acts:
                k += 1
                if p is None: e("proposal", {"number": k, "malformed": "{", "problem": "x", "claimed_verdict": None})
                else: e("proposal", {"number": k, "proposal": p, "unverified_draft_reply": ""})
                if how == "form": e("gate_feedback", {"number": k, "gated": True, "refunded": True, "feedback": {"accepted": False, "failed": ["FORM"], "messages": [], "proposals_left": 2}}); k -= 1; continue
                ok = how == "ok"; codes = [] if ok else how
                if p["verdict"] != N:
                    e("gate", {"number": k, "accepted": ok, "result": {"proposed": p["verdict"], "accepted": ok, "spare_actions": [], "durability": "NOT_MEASURED",
                       "checks": [{"code": x, "passed": x not in codes, "detail": ""} for x in dict.fromkeys(["HEALTHY", "DATA", "GOAL", *codes])]}})
                e("gate_feedback", {"number": k, "gated": True, "feedback": {"accepted": ok, "failed": codes, "messages": [], "proposals_left": 0}})
                if ok: verdict = p["verdict"]
            if reply is not None: e("reply", reply)
        if arm == "k1" or dec: calls = 0
        if end: e("end", {"status": status, "reason": "x", "verdict": verdict if status == "completed" else None, "decided_by": "playbook" if dec else "arm", "arm_failure": None,
            **({"playbook_run": first[0]} if dec else {}), "counts": {"experiments": 0 if dec else 3}, "gate_copies": 0, "leaks": [], "seconds": 0.0 if dec else 2.0, "seed_sha256_after": seed,
            "llm": {"cap": 25, "calls": calls, "model_calls": calls, "http_requests": http if http is not None else calls, "cap_reached": cap}, "trace": {"target": "cloud", "trace_id": "t", "spans": []}})
        (f/"events.jsonl").write_text("".join(json.dumps(x)+"\n" for x in ev))
        if calls: (f/"llm.jsonl").write_text('{"x":1}\n')
        if calls and trace: (f/"trace_checks.jsonl").write_text("".join(json.dumps({"target": t, "confirmed": True} if t != "no" else {"target": "cloud", "confirmed": False})+"\n" for t in trace))
        return f.name
    def fakes(s, truth=TRUTH, accept=(), skip=(), failed=("GOAL",), eng=ENG, status="completed", gate="CodeGate"):
        for name in ["raise-limit", "server-utc", *("fake-"+c for c in truth)]:
            for r in (1, 2, 3):
                if (name, r) in skip: continue
                d = s.p/"fakes"/f"{name}_r{r}_{r:06d}Z"; d.mkdir(parents=True)
                a = (name, r) in accept
                rows = [("start", {"fake": name, "case_id": "x", "repeat": r, "engine_sha256": eng}), ("proposal", {"proposal": s.fakeprop or FAKEPROP}), ("end", {"status": status, "gate": gate, "accepted": a, "failed": [] if a else list(failed)})]
                (d/"events.jsonl").write_text("".join(json.dumps({"seq": i, "ts": "", "type": t, "data": x})+"\n" for i, (t, x) in enumerate(rows)))
