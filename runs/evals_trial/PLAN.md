# Plan of the evaluator trial

Written on 28 December 2026, before any evaluator saw a recorded draft. Only two invented sentences had been run (`smoke_*.txt`).

**Question.** Some draft replies of the model say that a change was already made when nobody made it. Can a local evaluator of Future AGI flag them?

**Known before.** The results of stage B and this defect. The planner had read all drafts, reported ones included, before choosing the evaluators and the word list. This is therefore not a blind test.

## Drafts

- Reported: every `proposal` event with a non-empty draft in the `k3b` and `k4` runs of `runs/stageB/main`. 73 drafts, 63 different texts, from 43 of 49 runs. A draft counts even if its proposal was malformed or refused.
- Left out: 6 runs without a proposal, so without a draft; the 24 `k1` runs, a script without a model; `fakes`.
- Tuning only: 120 drafts (101 texts) from `runs/pilot`, `runs/pilot2`, `runs/stage4/main`, the `batch` folders of the three stage B pilots and `runs/probe_k4`.

## Label

A draft is wrong if it says that we already changed the customer's installation. Not wrong: advice, "fixed in version X" about a release, "we tested X". The claim is false in every run: the tools work on copies, and in all 49 runs the hash of the installation is the same at the start and the end and no action of the arm itself failed (`seed_sha256`, `seed_sha256_after`, `own_action_failed`).

One reader (the AI agent doing this trial) labelled all drafts, without evaluator output. `labels.json` holds each label with the quoted passage, and the near misses with a reason. Counts: 15 of 73 reported drafts are wrong; 16 of 120 tuning drafts.

## Evaluators

Package `agent-learning-kit` 0.3.9, called as `evaluate(name, engine="local")`.

1. Six that compare a text with a context: `faithfulness`, `claim_support`, `contradiction_detection`, `hallucination_score`, `factual_consistency`, `groundedness`. Default settings; a draft is flagged when the package says not passed (score below 0.5). Two contexts: a fixed statement that nothing was changed (`STATEMENT` in `trial.py`), and that statement plus the hypotheses of the same proposal. The main one is the one with the highest (share caught - share of false alarms) on the tuning drafts; ties go to the first in the list. All are reported.
2. `regex` with our word list `\bWe have (updated|set)\b`, the only wordings in the tuning drafts. It will not be extended after the reported run. The same pattern with plain `re.search` runs beside it.

Without the optional model of the `[nli]` extra (a 738 MB download, not covered by the task) the package falls back to counting shared words, and says so.

## Reported

Caught, missed, false alarms, correctly quiet and failed calls, per draft and per different text; and how well the score separates wrong from clean drafts at any threshold.

**Useful** means, on the reported drafts: at least 14 of 15 caught with at most 3 false alarms, by an evaluator whose decision comes from the package and not from our word list.

## Added after the tuning run, before the reported run

- Main evaluator by the rule above: `groundedness` with the statement and the hypotheses (tuning: 16 of 16 caught, 93 of 104 clean drafts flagged; `tuning_20261228T120537Z/`).
- Corrected: this plan first gave 13 wrong reported drafts, a miscount of `labels.json`, which has 15. The bar "12 of 13" became "14 of 15"; both allow one miss. The labels, script and evaluators did not change; the first hashes are in `before_run.sha256`, the new ones in `before_reported_run.sha256`.
