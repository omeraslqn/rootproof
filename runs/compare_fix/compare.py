"""List every difference between two sets of replay results: compare.py OLD_PREFIX NEW_PREFIX"""
import json, re, sys, collections
def load(p):
    rows, pairs = [], []
    for i in range(6):
        d = json.load(open(f"{p}_{i}.json")); rows += d["rows"]; pairs += d["pairs"]
    return rows, pairs
(old, op), (new, np) = load(sys.argv[1]), load(sys.argv[2])
assert [(r["file"], r["n"]) for r in old] == [(r["file"], r["n"]) for r in new] and len(op) == len(np)
C = collections.Counter
group = lambda f: re.sub(r"^runs/([^/]*)/?.*", r"\1", f)
table = collections.defaultdict(C)
for o, n in zip(old, new):
    t = table[group(o["file"])]
    t["decisions"] += 1; t["accepted in the record"] += o["recorded"]
    if "result" in o and "result" in n:
        t["replayed with both"] += 1
        t["same accept/reject as recorded"] += n["accepted"] == n_rec if (n_rec := n["recorded"]) is not None else 0
        t["same failed checks as recorded"] += n["failed"] == n["recorded_failed"]
        t["accepted by both"] += o["accepted"] and n["accepted"]
        if o["result"] != n["result"]:
            t["DIFFERENT old/new"] += 1; print("DIFFERENT", o["file"], o["n"], o["failed"], n["failed"])
        if n["accepted"] != n["recorded"]: print("not as recorded (old and new agree: %s)" % (o["accepted"] == n["accepted"]), n["file"], n["n"], n["recorded_failed"], "->", n["failed"])
    elif ("result" in o) != ("result" in n): print("ONLY ONE REPLAYED", o["file"], o["n"])
    else:
        t["not replayable"] += 1; t["not replayable, accepted in the record"] += o["recorded"]
for name, t in table.items(): print(name, dict(t))
print("total", dict(sum((C(t) for t in table.values()), C())))
print("why not replayable", C(r["not_replayable"] for r in new if "result" not in r).most_common())
print("dump comparisons (5 each):", len(np), "different:", sum(a != b for a, b in zip(op, np)))
