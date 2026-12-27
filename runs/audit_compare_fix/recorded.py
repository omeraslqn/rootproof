"""recorded.py TREE OUT: own recount. For every measured gate copy of the main and trap runs: the changed content
and undeclared settings, from the stored dumps; plus every raw answer flattened. Written as text to compare."""
import glob, hashlib, json, sys
T, OUT = sys.argv[1:]; sys.path[:0] = [T + "/src"]
import core.compare as C
from core.record import from_json
from core.types import Action
from worlds.user_data import is_content
assert C.__file__.startswith(T)
out, n, nonempty, objs = open(OUT, "w"), 0, 0, 0
def objects(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from objects(v)
    elif isinstance(o, list):
        for v in o: yield from objects(v)
for f in sorted(glob.glob("runs/stageB/main/k*/gate.jsonl") + glob.glob("runs/trap/**/gate.jsonl", recursive=True)):
    D, seen = {}, set()
    for l in open(f):
        e = json.loads(l); d = e["data"]
        if e["type"] == "gate_dump": D[d["dump"]] = d["values"]
        if e["type"] == "gate_copy" and d.get("after"):
            b, c, a = (D[d[k]] for k in ("before", "configured", "after"))
            acts = [from_json(Action, x) for x in d["actions"]]
            r = [C.diff(b, a), C.diff(c, a), C.content_changes(b, a, is_content), C.undeclared_changes(b, c, acts)]
            n += 1; nonempty += bool(r[0]); print(f, d["trial"], d["repeat"], json.dumps(r, sort_keys=True), file=out)
    for l in open(f.replace("gate.jsonl", "raw.jsonl")):
        for q in json.loads(l)["data"].get("requests") or []:
            t = json.dumps(q.get("response"), sort_keys=True); h = hashlib.md5(t.encode()).digest()
            if h in seen: continue
            seen.add(h)
            for o in objects(q.get("response")):
                objs += 1; x = C.flatten("x[1]", o); x.pop("x[1].deletion_scheduled_at", None)
                print(json.dumps(x, sort_keys=True), file=out)
print("copies", n, "with a difference", nonempty, "raw objects", objs)
