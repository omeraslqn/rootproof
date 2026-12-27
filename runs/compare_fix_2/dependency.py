"""B2: in the gate records, a proposal that cures cleanly while a smaller subset of its steps
still cures but breaks something (healthy example, rule, or customer data)."""
import collections, glob, json, sys
sys.path[:0] = ["src"]
seen = collections.OrderedDict(); n = collections.Counter()
for f in sorted(glob.glob("runs/**/*.jsonl", recursive=True)):
    if "yeni_dunyalar" in f or f.endswith(("raw.jsonl", "events.jsonl")): continue
    trials, start = {}, None
    for line in open(f):
        if '"gate_' not in line: continue
        try: e = json.loads(line)
        except ValueError: continue
        d = e.get("data", {})
        if e.get("type") == "gate_start": start, trials = d, {}
        elif e.get("type") == "gate_copy" and d.get("probe"):
            trials.setdefault(json.dumps(d["actions"], sort_keys=True), []).append((d["trial"], d["probe"]))
        elif e.get("type") == "gate_result" and start:
            n["decisions"] += 1
            p = start["proposal"]; chosen = next(h for h in p["hypotheses"] if h["id"] == p["chosen_id"])
            full = chosen["remedy"]["actions"]
            cured = lambda x: not x["symptom_present"] and x["goal_achieved"]
            clean = lambda x: cured(x) and x["healthy_ok"] and x["rule_intact"]
            bag = collections.Counter(json.dumps(a, sort_keys=True) for a in full)
            whole = [x for k, v in trials.items() if collections.Counter(json.dumps(a, sort_keys=True) for a in json.loads(k)) == bag for _, x in v]
            if len(full) < 2 or not whole or not all(map(clean, whole)): continue
            n["clean cures with 2 or more steps"] += 1
            for k, v in trials.items():
                part = collections.Counter(json.dumps(a, sort_keys=True) for a in json.loads(k))
                if part < bag and part and all(cured(x) and not clean(x) for _, x in v):
                    seen[(f, n["decisions"])] = (d["accepted"], [c["code"] for c in d["result"]["checks"] if not c["passed"]], json.loads(k), full)
print(dict(n)); print("subset cures but breaks a healthy example or the rule:", len(seen))
for (f, i), v in seen.items(): print(f, i, json.dumps(v)[:700])
