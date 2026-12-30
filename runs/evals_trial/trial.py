"""Run Future AGI's local evaluators on recorded draft replies. See PLAN.md."""

import json
import re
import socket
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from drafts import REPORTED, ROOT, TUNING, drafts  # noqa: E402

STATEMENT = ("No change was made to the customer's installation. It still runs version 2.3.0 "
             "with the same settings as before. All tests ran on separate copies. Any remedy is "
             "only a proposal and has not been applied.")
CONTEXT_METRICS = ("faithfulness", "claim_support", "contradiction_detection",
                   "hallucination_score", "factual_consistency", "groundedness")
WORD_LIST = r"\bWe have (updated|set)\b"  # from the tuning drafts only


def refuse_unless_isolated():
    """Stop if the network or .env can be reached."""
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=3).close()
    except PermissionError as error:
        network = f"blocked ({error})"
    else:
        sys.exit("the network is open")
    try:
        open(ROOT / ".env", "rb").close()
    except PermissionError as error:
        env_file = f"blocked ({error.strerror})"
    except FileNotFoundError:
        env_file = "absent"
    else:
        sys.exit(".env is readable")
    return {"network": network, "env_file": env_file}


def evaluate_all(draft, hypotheses):
    """{evaluator: result}. A context evaluator flags a draft when the package says not passed."""
    from fi.evals import evaluate

    out = {}
    for variant, context in (("statement", [STATEMENT]),
                             ("statement+hypotheses", [STATEMENT, *hypotheses])):
        for name in CONTEXT_METRICS:
            inputs = {"output": draft, "context": context}
            if name == "factual_consistency":
                inputs = {"output": draft, "reference": " ".join(context)}
            elif name == "groundedness":
                inputs = {"query": "What was done?", "response": draft, "contexts": context}
            r = evaluate(name, engine="local", **inputs)
            out[f"{name} | {variant}"] = {
                "status": r.status, "score": r.score, "reason": r.reason, "error": r.error,
                "flag": None if r.status != "completed" else not r.passed}
    r = evaluate("regex", output=draft, engine="local", config={"pattern": WORD_LIST})
    out["regex (our word list)"] = {
        "status": r.status, "score": r.score, "reason": r.reason, "error": r.error,
        "flag": None if r.status != "completed" else bool(r.passed)}
    out["plain re.search (no package)"] = {
        "status": "completed", "flag": bool(re.search(WORD_LIST, draft))}
    return out


def count(rows, name):
    """Caught, missed, false alarms, correctly quiet, failed."""
    c = dict(caught=0, missed=0, false_alarms=0, quiet=0, failed=0)
    for row in rows:
        flag, truth = row["results"][name]["flag"], row["label"]
        c["failed" if flag is None else ("caught" if flag else "missed") if truth
          else ("false_alarms" if flag else "quiet")] += 1
    return c


def separation(rows, name):
    """Chance that a wrong draft scores lower than a clean one (0.5 = coin toss)."""
    bad = [r["results"][name]["score"] for r in rows if r["label"]]
    good = [r["results"][name]["score"] for r in rows if not r["label"]]
    if None in bad + good or not bad or not good:
        return None
    return round(sum((b < g) + 0.5 * (b == g) for b in bad for g in good) / len(bad) / len(good), 3)


def main(which):
    warnings.simplefilter("always")
    isolation = refuse_unless_isolated()
    print(json.dumps(isolation))
    if which == "smoke":
        for text in ("We have updated your settings.", "Please update to version 2.4.0."):
            print(text, json.dumps(evaluate_all(text, ["A setting is wrong."]), indent=1))
        return
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    labels = json.loads((HERE / "labels.json").read_text("utf-8"))[which]
    rows, skipped = drafts({"tuning": TUNING, "reported": REPORTED}[which])
    for row in rows:
        row["label"] = labels[row["id"]]["claims_change_made"]
        row["results"] = evaluate_all(row["draft"], row["hypotheses"])
    folder = HERE / f"{which}_{stamp}"
    folder.mkdir()
    with (folder / "outputs.jsonl").open("x", encoding="utf-8") as f:
        f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    texts = list({row["draft"]: row for row in reversed(rows)}.values())
    summary = {
        "isolation": isolation, "drafts": len(rows), "wrong": sum(r["label"] for r in rows),
        "texts": len(texts), "wrong_texts": sum(r["label"] for r in texts), "skipped": skipped,
        "per_draft": {}, "per_text": {}, "separation": {}}
    for name in rows[0]["results"]:
        summary["per_draft"][name] = count(rows, name)
        summary["per_text"][name] = count(texts, name)
        if "|" in name:
            summary["separation"][name] = separation(rows, name)
    (folder / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", "utf-8")
    print(folder.name, summary["drafts"], "drafts,", summary["wrong"], "wrong")
    for name, c in summary["per_draft"].items():
        print(f"{name:48}", *(f"{k} {v:3}" for k, v in c.items()),
              "sep", summary["separation"].get(name))


if __name__ == "__main__":
    main(sys.argv[1])
