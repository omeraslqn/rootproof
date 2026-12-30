# Cloud evaluation of the agent's explanations: plan

Written on 29 December 2026, before any cloud result exists. **Nothing has been sent.**
Changed the same day after the audit (see the end), also before any result.
Labels: *executed* = run here, *read* = read in the docs or source, *guess* = neither.

## Question

Is the explanation the agent gives supported by its own measurements?
The code gate checks predictions, rival and remedy. It does not check the explanation's words;
the README already says two right verdicts came with a wrong or missing explanation.
The verdict stays with the gate. This evaluation changes no verdict, score or threshold, and its
results are never given to the agent.

## Route: one REST call per explanation, attached to our existing trace

`POST https://api.futureagi.com/sdk/api/v1/new-eval/` with `trace_eval: true` and the `span_id` of
the recorded `propose_verdict` span of 26 December.

| Point | Status |
|---|---|
| The endpoint, its fields, and "logs the evaluation against the specified span_id" | read, docs |
| Such a call creates the same kind of record that an Eval Task creates (`EvalLogger`, `CustomEvalConfig`) | read, public platform source of 22 December, not the running cloud |
| The result shows up as an eval on our trace page | **guess**, check after the first call |
| The free plan may run `groundedness` | **guess** (the source unlocks it for free; the cloud was not asked) |

Why not a clicked Eval Task over the old traces: no recorded span holds only "measurements" and
"explanation". The nearest one holds the whole conversation, including the model's own claims, which
would then support themselves (executed: looked at the exported spans). The SDK is not used either:
its `trace_eval` ignores a given span and needs a newly opened one (read, SDK source).

## What is evaluated

- Runs: `runs/stageB/main/k4_*`, the agent that makes its own experiments. One item per run: the
  last definite verdict it proposed, accepted by the gate or not. 24 runs, 16 with a definite
  proposal, so **16 evaluations**. The rest proposed none and have no cause to judge.
- `output`: the `statement` of the chosen hypothesis, word for word (`events.jsonl`, `proposal`).
- `context`: the case facts as the agent received them (`llm.jsonl`, second message), its
  `read_state` answers, and every experiment that got a server answer before that proposal: changes
  made, check steps and condition, `symptom_present`, responses, reads.
- Left out of `context`: hypotheses, predictions, the model's description of its check, gate
  results, the drafted reply, and anything from the scorer or `docs/`.
- Template `groundedness` (Passed / Failed), model `turing_flash`, name `rootproof_explanation_grounded`.

## Cost and limits

- List price $1.00 per 1,000 Flash runs (read): 16 runs = **about $0.02**. The docs' FAQ also speaks
  of token cost plus a fee. The 16 requests hold about 0.83 MB, near 200,000 tokens (guess), so
  the charge could be higher. After the first item, look at the usage page.
- The remaining free credits of the account are unknown. No card, no top-up, no other model or service.
- At most 60 calls in all, counted by the script in `results.jsonl`, repeats included. No automatic retry.
- **Stop amount.** Call 1 runs alone. The other 15 are allowed only if the real cost of call 1 is known
  and 16 times that cost is at most **$0.50** (so call 1 may cost at most $0.03125). Repeated calls
  count too. The script enforces this:
  - if the answer carries a `cost` field (a guess, read as US dollars; the docs name none), the script uses it;
  - otherwise it sends nothing more until a person has read the charge on the platform and typed it
    with `--first-call-cost`. If both exist, the larger one counts;
  - zero is not a known cost. If the page shows no change, wait; if it still shows none, type the
    smallest amount the page can show.
  - Limit of this rule: it is a projection. The contexts are on average 0.87 times as long as the first
    (longest 1.45 times), so a price by input length should stay below it, but output length is unknown.
- It stops after the first answer that is not HTTP 200 with an explicit `Passed` or `Failed`: errors,
  time-out, `not_graded`, no output, `failure`, a false status, or a skipped step such as
  `not_attached_to_span`. The raw answer is saved before anything is read out of it.
- The traces expire about 9 January 2027 (14 days, read), and the attached results with them. Raw
  answers stay in `results.jsonl`.

## Comparison with hand labels

`labels.json`: 13 supported, 3 unsupported; 2 of the 13 are borderline. **The labels are not blind.**
Their author had seen the runs, the gate results, the README remark and the known causes. They were
made from the recorded measurements, before any cloud result.

Reported, whatever comes out:

1. Unsupported explanations that got Failed, out of 3. Supported ones that got Failed, out of 13.
2. The same without the 2 borderline items.
3. Next to it, an evaluator that always says Passed: 13 of 16 right.

Rule fixed now: the evaluator is called useful here only if it fails at least 2 of the 3 unsupported
and at most 2 of the 13 supported. Otherwise the report says it was not useful. Sixteen items with
three negatives show a tendency, not a rate. Labels, rule and payload are not changed after the
first result. Bad results, errors and disagreements are kept and reported.

## Steps

1. `sh runs/evals_cloud/dry_run.sh` rebuilds `payload.jsonl` with the network and `.env` blocked.
2. With the user's approval, from the project folder, call 1 alone:
   `build/evals_trial/env/bin/python runs/evals_cloud/cloud_eval.py --send-first`
3. Look at that trace on the platform. Does the result show as an eval? Read the charge on the usage page.
4. If it shows, send the other 15, with the charge of call 1 in US dollars in place of `USD`:
   `build/evals_trial/env/bin/python runs/evals_cloud/cloud_eval.py --send-rest --first-call-cost USD`

The script sends only the `payload.jsonl` that matches `payload.sha256`.

## Change after the audit, before any result

The audit (`docs/denetim/evals_bulut.md`) failed the first version of the script: a 200 answer without a
grade did not stop it, a malformed answer crashed it before the answer was saved, and no stop amount
was fixed. Changed: the stop rule, saving the raw answer first, the $0.50 rule, and the commands
(`--send --limit N` is gone). Not changed: payload, labels, question, and the rule for "useful".
`before_audit.sha256` holds the hashes of the first version, `before_send.sha256` those of this one.
Offline test with a fake server: `test_send.py`, output `test_send.txt` (first version:
`test_send_before_audit.txt`).
Round 2 of the audit, also before any result: messages name only the field and never server text, whole keys
are redacted before the raw answer is saved, a U+2028 in an answer no longer blocks the rest, and before
every call the spend so far plus the remaining calls at the largest known cost must stay within $0.50
(`before_round2.sha256`, `test_send_before_round2.txt` belong to the version before).

**Limit of the $0.50 rule:** a cost is known only after its call. One call that suddenly costs much more can therefore pass
$0.50; the script then stops, but that call is already paid. (Sentence added after audit round 3, before any result.)
