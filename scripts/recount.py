"""Count the main test again from its archived results, with Python alone. Nothing is run again.

    python scripts/recount.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARMS = {"k1": "Playbook", "k4": "Playbook, then agent", "k3b": "Model without experiments"}
# As in the README: right, right where the answer names a cause, model requests, tokens.
PUBLISHED = {"k1": (9, 3, 0, 0), "k4": (18, 12, 314, 6673677), "k3b": (16, 10, 44, 470521)}
SLOTS, NAMED = 24, 18


def recount(root: Path) -> dict[str, tuple[int, int, int, int]]:
    truth = {case: world["verdict"] for case, world in
             json.loads((root / "src/scorer/heldout_truth.json").read_text(encoding="utf-8"))["worlds"].items()}
    wanted = {(case, repeat) for case in truth for repeat in (1, 2, 3)}
    if len(wanted) != SLOTS or 3 * sum(v != "NOT_PROVEN" for v in truth.values()) != NAMED:
        raise ValueError("the answers are not those of the main test")
    counts = {}
    for arm in ARMS:
        verdicts, requests, tokens = {}, 0, 0
        for file in sorted((root / "runs/stageB/main").glob(f"{arm}_*/result.json")):
            result = json.loads(file.read_text(encoding="utf-8"))
            with (file.parent / "events.jsonl").open(encoding="utf-8") as events:
                start = json.loads(next(events))["data"]
            slot = start["case_id"], start["repeat"]
            if start["arm"] != arm or slot not in wanted or slot in verdicts:
                raise ValueError(f"unexpected run: {file.parent.name}")
            usage = result["llm"] or {}  # an attempt that broke off also cost requests
            requests, tokens = requests + usage.get("http_requests", 0), tokens + usage.get("total", 0)
            if result["status"] == "completed":
                verdicts[slot] = result["verdict"]
        if verdicts.keys() != wanted:
            raise ValueError(f"{arm}: {len(verdicts)} of {SLOTS} runs are there")
        right = [truth[case] for (case, _), verdict in verdicts.items() if verdict == truth[case]]
        counts[arm] = len(right), sum(v != "NOT_PROVEN" for v in right), requests, tokens
    return counts


def main() -> None:
    counts = recount(ROOT)
    for arm, (right, named, requests, tokens) in counts.items():
        print(f"{ARMS[arm]:26} right {right:2} of {SLOTS}, where the answer names a cause {named:2} of {NAMED}, "
              f"{requests:3} requests, {tokens:9,} tokens")
    if counts != PUBLISHED:
        raise SystemExit("These are not the published numbers.")
    print("These are the published numbers. They were counted from the saved results; no run was repeated.")


if __name__ == "__main__":
    main()
