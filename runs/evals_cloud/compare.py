"""Cloud grades against the hand labels, by the rule fixed in PLAN.md. No network."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = [json.loads(l) for l in (HERE / "results.jsonl").read_text().split("\n") if l]
labels = json.loads((HERE / "labels.json").read_text())
grades = {r["run"]: r["grade"] for r in rows if r["event"] == "answer" and r["problem"] is None}
reasons = {r["run"]: json.loads(r["body"])["result"][0]["evaluations"][0]["reason"] for r in rows if r["event"] == "raw"}
print("calls sent:", sum(r["event"] == "sent" for r in rows), "| graded:", len(grades),
      "| stopped or failed:", sum(r["event"] == "answer" and r["problem"] is not None for r in rows))
assert set(grades) == {x["run"] for x in labels}


def table(name, items):
    bad = [x for x in items if x["label"] == "unsupported"]
    good = [x for x in items if x["label"] == "supported"]
    caught = sum(grades[x["run"]] == "Failed" for x in bad)
    alarms = sum(grades[x["run"]] == "Failed" for x in good)
    print(f"\n{name}: {len(items)} items")
    print(f"  unsupported that got Failed: {caught} of {len(bad)}")
    print(f"  supported that got Failed:   {alarms} of {len(good)}")
    print(f"  agrees with the labels:      {caught + len(good) - alarms} of {len(items)}")
    print(f"  always answering Passed:     {len(good)} of {len(items)}")
    return caught, alarms


caught, alarms = table("All", labels)
table("Without the borderline items", [x for x in labels if not x["borderline"]])
print("\nRule of PLAN.md (at least 2 of 3 caught, at most 2 of 13 false alarms):",
      "useful" if caught >= 2 and alarms <= 2 else "NOT useful here")
print("\nDisagreements")
for x in labels:
    if (grades[x["run"]] == "Passed") != (x["label"] == "supported"):
        print(f"\n{x['run'][:15]}: label {x['label']}, cloud {grades[x['run']]}\n  explanation: {x['explanation']}"
              f"\n  our reason:   {x['reason']}\n  cloud reason: {reasons[x['run']]}")

# For the `is_json` idea in REPORT.md: do the recorded verdict arguments already parse?
def walk(nodes):
    for node in nodes:
        yield node["observation_span"]
        yield from walk(node.get("children") or [])


spans = [s for f in sorted((HERE.parents[1] / "runs/stageB/main_scores/traces").glob("*.json"))
         for s in walk(json.loads(f.read_text())["result"]["observation_spans"]) if s["name"] == "tool-propose_verdict"]
for s in spans:
    json.loads(s["span_attributes"]["input.value"])  # raises if one does not
print(f"\ntool-propose_verdict spans in the export: {len(spans)}, all with input.value that is JSON")
