"""Flatten every object in the recorded raw server answers with the old and the new code.
flatten_raw.py OLD_SRC SHARD SHARDS"""
import collections, glob, importlib.util, json, sys, types
def load(src, name):
    pkg = types.ModuleType(name); pkg.__path__ = [src + "/core"]; sys.modules[name] = pkg
    for part in ("types", "compare"):
        spec = importlib.util.spec_from_file_location(f"{name}.{part}", f"{src}/core/{part}.py")
        mod = importlib.util.module_from_spec(spec); sys.modules[f"{name}.{part}"] = mod
        spec.loader.exec_module(mod)
    return mod
old, new = load(sys.argv[1], "oldcore"), load("src", "newcore")
seen, n, bad = set(), collections.Counter(), []
def objects(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from objects(v)
    elif isinstance(o, list):
        for v in o: yield from objects(v)
for f in sorted(glob.glob("runs/**/raw.jsonl", recursive=True))[int(sys.argv[2])::int(sys.argv[3])]:
    n["files"] += 1
    for line in open(f):
        for q in json.loads(line)["data"].get("requests") or []:
            n["answers"] += 1
            text = json.dumps(q.get("response"), sort_keys=True)
            if hash(text) in seen: continue
            seen.add(hash(text)); n["distinct answers"] += 1
            for o in objects(q.get("response")):
                n["objects"] += 1
                try: a = old.flatten("x[1]", o)
                except ValueError as e: a = repr(e)
                b = new.flatten("x[1]", o)
                if a != b: bad.append(str({k: (a.get(k), b.get(k)) for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
                                      if isinstance(a, dict) else a)[:300])
print(dict(n), "different:", len(bad), dict(collections.Counter(bad)))
