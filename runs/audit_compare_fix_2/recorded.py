"""recorded.py: own recount over ALL recorded gate copies with config steps, old rule (no answers) against new (answers given)."""
import collections, glob, json, sys
sys.path[:0] = [sys.argv[1] + "/src"]
import core.compare as C
from core.record import from_json
from core.types import Action, ApiResponse
n, diffs = collections.Counter(), []
for f in sorted(set(glob.glob("runs/**/*.jsonl", recursive=True))):
    if f.endswith(("raw.jsonl", "events.jsonl")) or "audit_compare_fix_2" in f: continue
    D, seen = {}, set(); g = "/".join(f.split("/")[1:3]); trial = result = None
    for l in open(f):
        if '"gate_' not in l[:400] and '"gate_' not in l: continue
        try: e = json.loads(l)
        except ValueError: continue
        d = e.get("data")
        if e.get("type") == "gate_dump": D[d["dump"]] = d["values"]
        if e.get("type") == "gate_copy" and d.get("configured") and d.get("responses") is not None:
            put = any((a.get("call") or {}).get("method") == "PUT" for a in d["actions"])
            k = (d["before"], d["configured"], json.dumps(d["actions"]))
            if k in seen or d["before"] not in D or d["configured"] not in D: continue
            seen.add(k); acts = [from_json(Action, a) for a in d["actions"]]
            rs = [r and ApiResponse(r["status"], r.get("body")) for r in d["responses"]]
            b, c = D[d["before"]], D[d["configured"]]
            old, new = C.undeclared_changes(b, c, acts), C.undeclared_changes(b, c, acts, rs)
            n["copies"] += 1; n["with a PUT"] += put; n["with a new entry"] += any(v[0] is C.ABSENT for v in C.diff(b, c).values())
            n["created and clean under both"] += put and not new and not old and any(v[0] is C.ABSENT for v in C.diff(b, c).values())
            if old != new: diffs.append((f, d["trial"], sorted(set(new) - set(old))[:3], [a.signature[:90] for a in acts]))
print(dict(n), "different:", len(diffs))
for x in diffs[:20]: print(x)
