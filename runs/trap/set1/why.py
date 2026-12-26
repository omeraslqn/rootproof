"""For each run that is not right: the experiments and what the gate answered."""
import json, sys
from pathlib import Path
for folder in sorted((Path(__file__).parent / sys.argv[1]).glob("[0-9]*")):
    reveal = json.loads((folder / "reveal.json").read_text())
    if reveal["outcome"] == "right" and "--all" not in sys.argv: continue
    print("==", folder.name, reveal["setup"]["cause"], "limit", reveal["setup"]["limit"], "tasks", len(reveal["setup"]["tasks"]), reveal["outcome"])
    for line in (folder / reveal["run"] / "events.jsonl").read_text().splitlines():
        e = json.loads(line); d = e["data"]
        if e["type"] == "experiment":
            r = d["result"]
            print("  ", d["tool"], [a["value"] or a["kind"] for a in r["actions"]][:3], len(r["actions"]), "symptom", r["symptom_present"],
                  "actions", [x and x["status"] for x in r["action_responses"]], "check", [x["status"] for x in r["check_responses"]], r["error"], r["hypothesis_status"])
        elif e["type"] == "gate_feedback": print("   gate", d["feedback"]["accepted"], d["feedback"]["failed"], d["feedback"]["messages"])
        elif e["type"] == "proposal": print("   proposal", d["proposal"]["verdict"])
