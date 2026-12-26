"""Runs plan.json one after another: PYTHONPATH=src .venv/bin/python runs/trap/set1/run_set.py <folder>
Each run has its own numbered folder; the numbers follow the shuffled plan. Nothing is repeated."""
import json, sys
from collections import Counter
from pathlib import Path
from trap import read_setup, run
here = Path(__file__).parent
out, rows = here / sys.argv[1], []
out.mkdir()
for number, one in enumerate(json.loads((here / "plan.json").read_text(encoding="utf-8")), 1):
    try:
        found = run(read_setup(one["setup"]), out / f"{number:02d}", lambda line: None)
        row = {k: found[k] for k in ("outcome", "verdict", "expected", "seconds", "reason")}
    except Exception as error:
        row = {"outcome": "not_finished", "reason": f"{type(error).__name__}: {error}"}
    rows.append({"number": number, "about": one["about"], "cause": one["setup"]["cause"], "limit": one["setup"]["limit"],
                 "tasks": len(one["setup"]["tasks"]), **row})
    print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    (out / "summary.json").write_text(json.dumps({"counts": Counter(r["outcome"] for r in rows), "runs": rows},
                                                 indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(Counter(r["outcome"] for r in rows))
