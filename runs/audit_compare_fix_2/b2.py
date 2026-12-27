"""B2: recorded remedies that are clean as a whole while a part of the steps cures but harms. Unlike the builder's
dependency.py this also counts changed customer data and unnamed settings, not only `healthy` and `rule`."""
import collections, glob, json, sys
sys.path[:0] = ["src"]
from core.compare import content_changes, undeclared_changes
from core.record import from_json
from core.types import Action, ApiResponse
from worlds.user_data import is_content
n, hits = collections.Counter(), []
for f in sorted(glob.glob("runs/**/*.jsonl", recursive=True)):
    if f.endswith(("raw.jsonl", "events.jsonl")): continue
    aud = "audited" if f.startswith("runs/audit") else "yeni_dunyalar" if "yeni_dunyalar" in f else "other"
    D, trials, start = {}, {}, None
    for line in open(f):
        if '"gate_' not in line: continue
        try: e = json.loads(line)
        except ValueError: continue
        d, k = e.get("data"), e.get("type")
        if k == "gate_dump": D[d["dump"]] = d["values"]
        elif k == "gate_start": start, trials = d, {}
        elif k == "gate_copy" and d.get("probe"): trials.setdefault(json.dumps(d["actions"], sort_keys=True), []).append(d)
        elif k == "gate_result" and start:
            p = start["proposal"]; full = next(h for h in p["hypotheses"] if h["id"] == p["chosen_id"])["remedy"]["actions"]
            def harm(c):
                x = c["probe"]
                if not all(c.get(q) in D for q in ("before", "configured", "after")): return None
                b, g, a = (D[c[q]] for q in ("before", "configured", "after")); acts = [from_json(Action, z) for z in c["actions"]]
                rs = [r and ApiResponse(r["status"], r.get("body")) for r in c["responses"]]
                return ["healthy"] * (not x["healthy_ok"]) + ["rule"] * (not x["rule_intact"]) + (["data"] if content_changes(b, a, is_content) or undeclared_changes(b, g, acts, rs) else [])
            cured = lambda c: not c["probe"]["symptom_present"] and c["probe"]["goal_achieved"]
            bag = lambda s: collections.Counter(json.dumps(a, sort_keys=True) for a in s)
            whole = [c for t, cs in trials.items() if bag(json.loads(t)) == bag(full) for c in cs]
            if len(full) < 2 or not whole or not all(cured(c) and harm(c) == [] for c in whole): continue
            n[aud + ": clean, 2+ steps"] += 1; n["all"] += 1
            for t, cs in trials.items():
                s = json.loads(t)
                if s and bag(s) < bag(full) and all(cured(c) and harm(c) for c in cs):
                    n[aud + ": pattern"] += 1
                    hits.append((f, d["accepted"], [c["code"] for c in d["result"]["checks"] if not c["passed"]], harm(cs[0]), [(a.get("call") or {}).get("path") or a.get("value") for a in s], [(a.get("call") or {}).get("path") or a.get("value") for a in full])); break
print(dict(n)); [print(h) for h in hits]
