"""Collect the model's draft replies from recorded runs. Reads records only."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTED = ["runs/stageB/main"]
TUNING = ["runs/pilot", "runs/pilot2", "runs/stage4/main",
          "runs/stageB/pilot1/batch", "runs/stageB/pilot2/batch",
          "runs/stageB/pilot3/batch", "runs/probe_k4"]


def drafts(folders):
    """One row per proposal event of a model-using arm that holds a non-empty draft."""
    rows, skipped = [], []
    for folder in folders:
        for events in sorted((ROOT / folder).glob("k*_case-*/events.jsonl")):
            run, arm = events.parent.name, events.parent.name.split("_")[0]
            if arm == "k1":  # a written script, no model
                continue
            proposals = [e for e in map(json.loads, events.read_text("utf-8").splitlines())
                         if e["type"] == "proposal"]
            if not proposals:
                skipped.append((f"{folder}/{run}", "no proposal"))
            for e in proposals:
                data = e["data"]
                malformed = data.get("malformed")
                text = data.get("unverified_draft_reply") or (
                    malformed.get("draft_reply") if isinstance(malformed, dict) else None) or ""
                source = data.get("proposal") or malformed
                row = {"id": f"{folder}/{run}#{e['seq']}", "arm": arm,
                       "verdict": source.get("verdict") if isinstance(source, dict) else None,
                       "draft": text,
                       "hypotheses": [h["statement"] for h in (source or {}).get("hypotheses") or []
                                      if isinstance(h, dict) and h.get("statement")]
                       if isinstance(source, dict) else []}
                if text.strip():
                    rows.append(row)
                else:
                    skipped.append((row["id"], "empty draft"))
    return rows, skipped


if __name__ == "__main__":
    for name, folders in (("reported", REPORTED), ("tuning", TUNING)):
        rows, skipped = drafts(folders)
        print(name, len(rows), "drafts,", len({r["id"].split("#")[0] for r in rows}), "runs,",
              len({r["draft"] for r in rows}), "different texts; skipped:", skipped)
