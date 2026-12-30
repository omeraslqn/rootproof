"""Scan of the request bodies: nothing private, no answers, no model or gate words."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
items = [json.loads(l) for l in (HERE / "payload.jsonl").read_text().splitlines()]
bodies = [json.dumps(i["body"], ensure_ascii=False) for i in items]
truth = json.loads((ROOT / "src/scorer/heldout_truth.json").read_text())["worlds"]
docs = {line.strip() for p in (ROOT / "docs").rglob("*.md") for line in p.read_text().splitlines() if len(line.strip()) > 40}
patterns = {
    "e-mail address": r"[\w.+-]+@[\w-]+\.\w+",
    "home path or user name": r"/Users/|/private/|user",
    "key-like text": r"AIza|sk-|Bearer|(?i:api[_-]?key|secret|password)",
    "long random text (32+)": r"(?<![\w/.-])[A-Za-z0-9+_-]{32,}(?![\w/.-])",
    "links": r"https?://",
    "issue numbers (3+ digits)": r"#\d{3,}",
    "case or run names": r"case-[a-z]{4}|k4_",
    "model or gate words": r"hypothes|refuted|draft_reply|NOT_PROVEN|SOFTWARE_BUG|MISCONFIGURATION|description\W+(?:Task|Ticking|Weekly|Cards|Do now)",
}
for name, pattern in patterns.items():
    hits = sorted({m for b in bodies for m in re.findall(pattern, b)})
    print(f"{name}: {len(hits)} {hits[:5]}")
print("known cause names:", sum(w["root_cause"] in b for w in truth.values() for b in bodies))
print("docs/ lines:", sum(json.dumps(line, ensure_ascii=False)[1:-1] in b for line in docs for b in bodies))
print("explanation repeated in its own context:", sum(i["body"]["inputs"]["output"] in i["body"]["inputs"]["context"] for i in items))
print("fields:", sorted({k for i in items for k in i["body"]}), sorted({k for i in items for k in i["body"]["inputs"]}))
print("bodies:", len(bodies), "bytes:", sum(len(b.encode()) for b in bodies), "largest context:", max(len(i["body"]["inputs"]["context"]) for i in items))
