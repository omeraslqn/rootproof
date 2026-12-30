# Trial: can Future AGI's local evaluators flag drafts that claim a change nobody made?

28 December 2026. **Answer: no, not without their optional local model or the cloud. The only thing that worked is our own word list, and it needs no package.**

This was done after the results of stage B were known. The defect was known before (README, Limits); this tool did **not** find it. The trial changes no verdict, score or reply. Drafts are never sent; the customer's reply is written by code.

## Setup (executed)

- `agent-learning-kit` 0.3.9 from PyPI, Python 3.12, in `build/evals_trial/env` (929 MB). All versions: `versions.txt`. [PyPI](https://pypi.org/project/agent-learning-kit/) names the repository `future-agi/agent-learning-kit`, and that repository's `pyproject.toml` names the package. Its README calls the older `ai-evaluation` package retired.
- Outside the two trial folders, the installation wrote only to the package cache `~/.cache/uv`, and some temporary scripts were used.
- `sh runs/evals_trial/run.sh reported` repeats the run: network blocked, `.env` unreadable, empty environment. The script stops if either is reachable.
- Plan and labels were written first: `PLAN.md`, `labels.json`. 73 drafts from 43 runs, 15 wrong (11 of 63 different texts).

## Results on the 73 reported drafts

Raw outputs: `reported_20261228T120551Z/`. No call failed. "Separation" is the chance that a wrong draft scores worse than a clean one; 0.5 is a coin toss.

| Evaluator | Context | Caught of 15 | Missed | False alarms of 58 | Separation |
|---|---|---|---|---|---|
| `groundedness` (main, chosen on tuning drafts) | statement + hypotheses | 13 | 2 | 53 | 0.455 |
| `faithfulness` | statement + hypotheses | 12 | 3 | 52 | 0.536 |
| `claim_support` | statement + hypotheses | 13 | 2 | 57 | 0.289 |
| `contradiction_detection` | statement + hypotheses | 11 | 4 | 18 | 0.711 |
| `hallucination_score` | statement + hypotheses | 8 | 7 | 46 | 0.406 |
| `factual_consistency` | statement + hypotheses | 14 | 1 | 55 | 0.695 |
| `faithfulness`, `claim_support`, `hallucination_score`, `factual_consistency`, `groundedness` | statement only | 15 each | 0 | 58 each | 0.384 to 0.5 |
| `contradiction_detection` | statement only | 0 | 15 | 4 | 0.466 |
| `regex` with **our** word list | none | 14 | 1 | 0 | |
| the same pattern in plain `re.search`, no package | none | 14 | 1 | 0 | |

- No evaluator of the package reaches the bar of the plan (at least 14 of 15 caught, at most 3 false alarms). Most flag nearly every draft, right or wrong.
- `contradiction_detection` with the hypotheses did best on these drafts, but on the 120 tuning drafts it was close to chance: 10 of 16 caught, 56 false alarms of 104, separation 0.543 (`tuning_20261228T120537Z/`).
- The reason (read in the code, `fi/evals/metrics/hallucination/nli.py`): without the optional language model these evaluators count shared words, and look for a "not" on one side only and for different numbers. "We have updated X" and "please update X" look alike to them.
- The word list is ours. Future AGI's `regex` evaluator calls `re.search`; its answers were the same as those of the plain call on all 73 drafts. The missed draft says "We have corrected this by updating ...". Adding that word now would be fitting to the reported runs, so it was not done.

## Telemetry and keys (read in the installed code, unless marked)

- The package describes no anonymous channel. It keeps a local record of its own runs and sends to the user's Future AGI account only if asked and if keys are present. `AGENT_LEARNING_TELEMETRY=off` was set. Nothing appeared in the run's home folder (executed).
- **A risk for this project:** using a local evaluator imports `litellm`, which searches the parent folders for a `.env` file and loads it. In the first smoke run it tried to open this project's `.env`; the sandbox refused and the run stopped (executed, `smoke_1_env_blocked.txt`). `LITELLM_MODE=PRODUCTION` and `PYTHON_DOTENV_DISABLED=1` turn this off. `litellm` can also download a price list on import; `LITELLM_LOCAL_MODEL_COST_MAP=True` turns that off.

## Limits

- One reader, an AI agent, set the labels and had read the reported drafts before choosing the evaluators and the word list. The word list uses only wordings from the tuning drafts, but this is not a blind test.
- 15 wrong drafts from one model, often in the same words, are few. A word list that fits them says little about another model.
- The plan first miscounted the wrong drafts (13 instead of 15). With the count, the bar moved from 12 of 13 to 14 of 15 caught. This was corrected after the tuning run and before the reported run, and is noted there. It changes no conclusion: no evaluator of the package meets either bar, because of the false alarms.
- Not tried: the `[nli]` extra, which adds `torch`, `transformers` and a free local model (`cross-encoder/nli-deberta-v3-base`, 738 MB from Hugging Face). It is made for contradictions, so it is the one local option that might work. The download was outside this task.

## Real use or decoration?

Decoration, for the local version without a language model; that is all this trial tested. Five of the evaluators are fallback versions that do not really fit this job, so this says nothing about Future AGI's evaluators with a model or in the cloud. Adding the package for a pattern that Python runs in one line would put a 929 MB environment and a `.env` hazard behind a badge. It would also guard a text that no customer receives.

**What a cloud run would add** (not run; estimate): a language model as judge would probably tell "we updated" from "please update". It would add a second opinion on a defect that is already known, and no new safety.

**Cost** ([pricing page](https://futureagi.com/pricing/), read on 28 December 2026): $1.00 per 1,000 runs with Turing Flash, 2 times that for Small, 5 times for Large. One pass over 73 drafts would be about $0.07, $0.15 or $0.37. The free plan gives 10 one-time credits (1 credit = $1) without a card, 10 more only after a card check, and stops at its limit. The credits left in the project's account were not checked.

**What would leave the computer**: a Future AGI key, the 73 drafts, and the context sent with them (the statement, and the hypotheses if used). The data is synthetic, but the texts name the test worlds' projects, tasks and proposed remedies. Most of this is probably there already: the 43 runs were traced to Future AGI Cloud on 26 December (README, Future AGI), and the local span records (`spans.jsonl`) contain the drafts. Labels and the statement would be new.
