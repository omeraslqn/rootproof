"""Accepted gate records: on how many copies was each measured, and does the reply's 'every copy' hold for all of them?"""
import collections, glob, json
seen, contra = collections.Counter(), []
for f in sorted(glob.glob("runs/stageB/main/k*/gate.jsonl") + glob.glob("runs/trap/**/gate.jsonl", recursive=True) + glob.glob("runs/ui/live/**/gate.jsonl", recursive=True)):
    copies, start = [], None
    for l in open(f):
        e = json.loads(l); d = e["data"]
        if e["type"] == "gate_start": start, copies = d["proposal"], copies if start else []
        if e["type"] == "gate_copy": copies.append(d)
        if e["type"] == "gate_result" and d["accepted"]:
            ch = next(h for h in start["hypotheses"] if h["id"] == start["chosen_id"]); fix = sorted(json.dumps(a, sort_keys=True) for a in ch["remedy"]["actions"])
            key = lambda c: sorted(json.dumps(a, sort_keys=True) for a in c["actions"])
            ver = [c["probe"]["symptom_present"] for c in copies if c.get("probe") and len(c["actions"]) == 1 and c["actions"][0].get("kind", "").upper() == "VERSION"]
            full = [c["probe"]["symptom_present"] for c in copies if c.get("probe") and key(c) == fix]
            base = [c["probe"]["symptom_present"] for c in copies if c.get("probe") and not c["actions"]]
            seen[(start["verdict"], "version alone", len(ver), "remedy", len(full), "untouched", len(base), "unmeasured", sum(bool(c.get("measurement_failed")) for c in copies))] += 1
            if any(full) or not all(base) or any(ver) == (start["verdict"] == "SOFTWARE_BUG") or not ver: contra.append((f, ver, full, base))
for k, v in seen.items(): print(v, k)
print("contradictions", contra[:5], len(contra))
