"""Read real traces back without redaction and look for key values. Prints no key."""
import json, sys, time
from pathlib import Path
import requests
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from runner.__main__ import _environment
from llm.tracing import trace_target
env = _environment(); t = trace_target(env)
keys = [env[k] for k in ("GEMINI_API_KEY", "FI_API_KEY", "FI_SECRET_KEY")]
for i in sys.argv[1:]:
    r = requests.get(f"{t.api_url}/tracer/trace/{i}/", headers=t.headers, timeout=60)
    b = r.json().get("result", {}) if r.ok else {}
    print(json.dumps({"target": t.name, "trace_id": i, "http": r.status_code, "project_id": b.get("trace", {}).get("project"),
        "summary": b.get("summary"), "any_key_in_answer": any(k in r.text for k in keys)}))
if len(sys.argv) > 1:
    d = ROOT / "runs/stage0"
    texts = [p.read_text() for p in d.glob("smoke_trace_20261223T174552Z*")]
    print("any key in the 3 smoke files:", any(k in x for x in texts for k in keys), len(texts))
