"""Once, 26 Dec 2026: replaced the platform account's identifiers in the files saved before
scripts/push_scores.py did it itself. Checks that nothing else changed. Prints no identifier."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "scripts"))
import push_scores as ps

files = [HERE / "http.jsonl", *sorted(HERE.glob("read_back/*.json")), *sorted(HERE.glob("traces/*.json"))]


def load(path):
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()] if path.suffix == ".jsonl" else json.loads(text)


ids = {}
for path in files:
    ids |= ps.account_ids(load(path))
print("identifiers:", len(ids), "kinds:", sorted(set(ids.values())))
for path in files:
    before = path.read_text(encoding="utf-8")
    expected = before
    for found, neutral in ids.items():
        expected = expected.replace(found, neutral).replace(found.replace("-", ""), neutral)
    data = ps.clean(load(path), ids)
    after = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in data) if path.suffix == ".jsonl" \
        else json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    assert after == expected, path
    path.write_text(after, encoding="utf-8")
    print(path.relative_to(HERE), "masked" if after != before else "had none")
