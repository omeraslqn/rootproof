"""Facts of the round from the raw records. Reads only."""
import glob, json, os
from collections import defaultdict
P = os.path.dirname(os.path.abspath(__file__))
sums = defaultdict(lambda: [0, 0, 0])
for d in sorted(glob.glob(P + "/batch/k*")):
    ev = [json.loads(l) for l in open(d + "/events.jsonl")]
    s, r = ev[0]["data"], json.load(open(d + "/result.json"))
    t = [json.loads(l) for l in open(d + "/trace_checks.jsonl")]
    m = r["llm"]; a = sums[s["arm"]]; a[0] += 1; a[1] += m["http_requests"]; a[2] += m["total"]
    print(f"\n{s['arm']} {s['case_id']}: {r['status']} {r['verdict']}, calls {m['model_calls']}, requests {m['http_requests']}, tokens {m['total']}, cap reached {m['cap_reached']}, {r['seconds']} s")
    print("  data preserved", s["seed_sha256"] == r["seed_sha256_after"], "| leaks", r["leaks"], "| counts", r["counts"])
    print("  trace", t[-1]["target"], t[-1]["confirmed"], t[-1]["spans_expected"], "spans, checks", len(t))
    for e in ev:
        x = e["data"]
        if e["type"] == "llm" and x["failed_attempts"]: print("  failed attempts:", x["failed_attempts"])
        if e["type"] == "proposal":
            p = x.get("proposal") or x["malformed"]; print("  proposal", x["number"], p.get("verdict"), "| malformed:", x.get("problem"))
            for h in p.get("hypotheses") or []:
                for c in (h.get("remedy") or {}).get("actions", []):
                    c = c.get("call")
                    if c and c["method"] in ("POST", "PUT"): print("    body filled:", bool(c.get("body")), h["id"], "chosen" if h["id"] == p.get("chosen_id") else "rival/other", c["method"], c["path"], json.dumps(c.get("body"))[:230])
        if e["type"] == "gate": print("    gate accepted", x["accepted"], "failed", [c["code"] for c in x["result"]["checks"] if not c["passed"]])
        if e["type"] == "gate_feedback" and not x["gated"]: print("    not gated:", x["feedback"])
        if e["type"] == "experiment" and x["result"].get("error"): print("  request turned back or failed:", x["result"]["error"][:200])
for arm, (n, q, t) in sums.items(): print(f"\n{arm}: {n} runs, {q} requests ({q/n:.1f} a run), {t} tokens ({t//n} a run)")
