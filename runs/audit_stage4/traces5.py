"""Re-check traces on the local Future AGI through the project's loader. Writes nothing under main/."""
import json, sys, collections
from pathlib import Path
sys.path.insert(0, "src")
from runner.__main__ import _environment
from runner.batch import _spans_by_name
from llm.tracing import trace_target, confirm_trace
t = trace_target(_environment()); print("target", t.name, t.api_url)
B = Path("runs/stage4/main"); allruns = "--all" in sys.argv
pick = sorted(p for p in B.glob("k[234]_*") ) if allruns else [next(B.glob(g)) for g in ("k2_case-wkdu_r2*", "k3_case-hzmo_r3*", "k4_case-hzmo_r1*", "k4_case-nfgi_r3*", "k4_case-wkdu_r1*")]
def spans(n):
    if isinstance(n, dict):
        if isinstance(n.get("observation_span"), dict): yield n["observation_span"]
        for v in n.values(): yield from spans(v)
    elif isinstance(n, list):
        for v in n: yield from spans(v)
good = 0
for d in pick:
    tr = json.load(open(d/"result.json"))["trace"]
    f = confirm_trace(tr["trace_id"], tr["spans"], t, timeout_s=20)
    body = f.pop("server_response", None)
    want, got = collections.Counter(tr["spans"]), _spans_by_name(body)
    ss = {s.get("id"): s for s in spans(body or [])}
    tok = sum(s.get("total_tokens") or 0 for s in ss.values() if str(s.get("name","")).startswith("llm-"))
    raw = sum(json.loads(l)["tokens"]["total"] for l in open(d/"llm.jsonl") if json.loads(l)["status"] == 200)
    ok = f["confirmed"] and want == got; good += ok
    print(d.name, "OK" if ok else "BAD", tr["trace_id"], "HTTP", f.get("last_status"), "spans", got.total(), "/", want.total(), "tokens server/raw", tok, raw)
print(good, "of", len(pick))
