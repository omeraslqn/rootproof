"""Once, 26 Dec 2026: replaced the cloud project's identifier in one smoke trace with [project].
Checks that nothing else changed. Prints no identifier."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import push_scores as ps

path = HERE / "smoke_trace_20261224T140154Z.json"
before = path.read_text(encoding="utf-8")
ids = ps.account_ids(json.loads(before))
after = before
for found, neutral in ids.items():
    after = after.replace(found, neutral).replace(found.replace("-", ""), neutral)
assert json.loads(after) == json.loads(before, object_hook=lambda d: {
    k: ids.get(v, v) if isinstance(v, str) else v for k, v in d.items()})
path.write_text(after, encoding="utf-8")
print("identifiers:", len(ids), "places:", sum(before.count(i) for i in ids))
