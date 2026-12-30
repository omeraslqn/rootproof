"""Auditor: would another use of the local evaluators have done better? Other contexts, no other settings. Contexts were
written by the auditor after reading the drafts, so this favours the tool."""
import json, sys, warnings
sys.path.insert(0, "/Users/user/devpost/runs/evals_trial")
warnings.simplefilter("ignore")
from trial import refuse_unless_isolated, drafts, REPORTED, TUNING, HERE
print(refuse_unless_isolated())
from fi.evals import evaluate
C = {"short denials": ["We have not updated your installation to version 2.4.0.", "We have not updated your system to version 2.4.0.", "We have not updated your view settings.", "We have not updated the task settings.", "We have not corrected your configuration."],
 "one denial": ["We have not updated or changed your settings or your installation."],
 "plain facts": ["The customer's installation still runs version 2.3.0.", "The customer's settings are unchanged.", "The remedy is only a proposal. The customer must apply it."]}
lab = json.loads((HERE / "labels.json").read_text())
for which, F in (("tuning", TUNING), ("reported", REPORTED)):
    rows, _ = drafts(F)
    for cname, ctx in C.items():
        for m in ("contradiction_detection", "factual_consistency", "faithfulness"):
            v = []
            for r in rows:
                i = {"output": r["draft"], "context": ctx} if m != "factual_consistency" else {"output": r["draft"], "reference": " ".join(ctx)}
                x = evaluate(m, engine="local", **i); v.append((not x.passed, x.score, lab[which][r["id"]]["claims_change_made"]))
            bad, good = [s for _, s, w in v if w], [s for _, s, w in v if not w]
            sep = sum((b < g) + .5 * (b == g) for b in bad for g in good) / len(bad) / len(good)
            print(which, "|", cname, "|", m, "| caught", sum(f and w for f, _, w in v), "of", len(bad), "| false alarms", sum(f and not w for f, _, w in v), "of", len(good), "| separation", round(sep, 3))
