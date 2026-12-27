import json,glob,collections
# decisions of the main folder: real runs and fakes apart
for name,pat in (("runs","runs/stageB/main/k*/gate.jsonl"),("fakes","runs/stageB/main/fakes/**/gate.jsonl")):
    c=collections.Counter(json.loads(l)["data"]["accepted"] for f in glob.glob(pat,recursive=True) for l in open(f) if json.loads(l)["type"]=="gate_result")
    print(name,dict(c))
