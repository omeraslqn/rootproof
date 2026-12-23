"""Mechanics of the second pilot (not scored). From the repository root:
.venv/bin/python runs/pilot2/summarise.py"""
import glob
import json

for f in sorted(glob.glob("runs/pilot2/k*/")):
    print("=====", f)
    ev = [json.loads(line) for line in open(f + "events.jsonl")]
    for e in ev:
        d, t = e["data"], e["type"]
        if t == "llm":
            print("LLM", d["turn"], d.get("tokens"), d.get("tool_calls"), d["http_attempts"], d.get("error", "")[:80])
        elif t == "experiment":
            r = d["result"]
            print("   EXP", d["tool"], "present", r["symptom_present"], "charged", r["charged"], "failed", r["measurement_failed"],
                  "err", r["error"], r["hypothesis_status"], "s", d["seconds"])
        elif t == "prediction":
            c = d.get("check") or {}
            print("   REQ", d["experiment_id"], [(x["path"], x["op"], x["value"]) for x in c.get("present_when", [])],
                  json.dumps(d["actions"])[:250], ("MALFORMED " + json.dumps(d["malformed"])[:500]) if "malformed" in d else "")
        elif t == "read":
            print("   READ", d["path"], d["response"]["status"], str(d["response"].get("body"))[:100] if d["response"]["status"] != 200 else "")
        elif t == "start":
            print("seed", d["seed_sha256"][:10], "case", d["case_sha256"][:10], d["commit"][:8], "uncommitted", d["uncommitted_source"], d["trace_target"])
        else:
            print("  ", t, json.dumps(d)[:1500])
    for r in (json.loads(line) for line in open(f + "llm.jsonl")):
        est = len(json.dumps(r["request"]).encode()) // 3
        print("  http", r["started_at"][11:19], r["status"], r["duration_s"], "in-est", est, r["tokens"], r["request"].get("tool_choice"),
              "tools", len(r["request"]["tools"]))
    msgs = [m for m in r["request"]["messages"] if m["role"] == "assistant"]
    print("  assistant msgs", len(msgs), "signed", sum("thought_signature" in json.dumps(m) for m in msgs))
