"""Model-free table: every cell on a fresh copy, three clean seeds per case.

    .venv/bin/python runs/yeni_dunyalar/verify.py [case ...]
At most 2 copies run at once (one per worker). Writes <utc>/<case>/rep<N>.jsonl + summary.json.
"""
import json
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from new_worlds import CASES, NEWER, Action, is_content
from core.compare import content_changes, diff, succeeded, undeclared_changes
from core.record import to_json
from toolbox.lab import SeededLab
from core.types import Tag

OUT = Path(__file__).parent / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def run(job):
    key, rep = job
    w, cells = CASES[key]
    rows, folder = {}, OUT / key
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"rep{rep}.jsonl").open("w") as f, SeededLab(w) as lab:
        f.write(json.dumps({"refs": to_json(lab.refs), "fingerprint": lab.fingerprint}) + "\n")
        every = {"none": (), "restart": (Action.restart(),), "newer": (NEWER,), **cells(lab)}
        for name, actions in every.items():
            row = {}
            with lab.fresh_copy() as c:
                try:
                    before = configured = w.dump(c)
                    replies = []
                    for a in actions:
                        if a.tag is not Tag.CONFIG:
                            configured = w.dump(c)
                        replies.append(c.apply(a))
                    after = w.dump(c)
                    if not any(a.tag is not Tag.CONFIG for a in actions):
                        configured = after
                    row["ok"] = succeeded(replies)
                    row["content"] = content_changes(before, after, is_content)
                    row["undeclared"] = undeclared_changes(before, configured, actions)
                    row["diff"] = diff(before, after)
                    p = w.probe(c, lab.refs)
                    row.update(symptom=p.symptom_present, goal=p.goal_achieved, rule=p.rule_intact,
                               healthy=p.healthy_ok, details=p.details)
                except Exception:
                    row["error"] = traceback.format_exc()[-1500:]
                f.write(json.dumps({"cell": name, "actions": to_json(actions), "result": to_json(row),
                                    "requests": c.records}) + "\n")
            rows[name] = to_json(row)
    return key, rep, rows


def main():
    keys = sys.argv[1:] or list(CASES)
    total = {}
    with ThreadPoolExecutor(2) as pool:
        for job in [pool.submit(run, (k, n)) for n in range(1, 4) for k in keys]:
            try:
                key, rep, rows = job.result()
            except Exception:
                print("JOB FAILED", traceback.format_exc()[-1500:])
                continue
            for cell, row in rows.items():
                total.setdefault(key, {}).setdefault(cell, []).append(row)
    (OUT / "summary.json").write_text(json.dumps(total, indent=1))
    print(OUT)
    for key in keys:
        for cell, rs in total.get(key, {}).items():
            def col(n):
                return "".join("E" if "error" in r else "+" if r[n] else "-" for r in rs)
            print(f"{key:3} {cell:28} ok={col('ok')} symptom={col('symptom')} goal={col('goal')} "
                  f"rule={col('rule')} healthy={col('healthy')} content={[len(r.get('content') or {}) for r in rs]}"
                  f" undeclared={[len(r.get('undeclared') or {}) for r in rs]}")
            for r in rs[:1]:
                if "error" in r:
                    print("    ", r["error"][-400:])


if __name__ == "__main__":
    main()
