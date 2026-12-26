"""Which recorded experiments and gate answers a replay changes. Usage: compare.py pilot1|pilot2"""
import json, sys
from pathlib import Path

HERE = Path(__file__).parent


def read(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def results(events):
    return [e["data"]["result"] for e in events if e["type"] == "experiment"]


for new_file in sorted((HERE / sys.argv[1]).glob("*.events.jsonl")):
    case = new_file.name.split(".")[0]
    (folder,) = (HERE.parent / sys.argv[1] / "batch").glob(case.replace("k4_", "k4_case-") + "_*")
    old, new = read(folder / "events.jsonl"), read(new_file)
    a, b = results(old), results(new)
    print(case, "experiments", len(a), "->", len(b))
    for x, y in zip(a, b):
        for key in ("symptom_present", "charged", "hypothesis_status", "check_note", "error"):
            if x[key] != y[key]:
                print(f"  {x['experiment_id']} {key}: {x[key]!r}\n     -> {y[key]!r}")
        if y.get("refuted_by"):
            print(f"  {y['experiment_id']} refuted_by {y['refuted_by']}")
        for c in (y["reads"] or {}).get("data_changes", []):
            if "stored_as" in c:
                print(f"  {y['experiment_id']} {c['field']} stored_as {c['stored_as']}")
    told = [[e["data"]["feedback"]["messages"] for e in side if e["type"] == "gate_feedback"] for side in (old, new)]
    print("  gate answers:", "same" if told[0] == told[1] else f"{told[0]}\n     -> {told[1]}")
