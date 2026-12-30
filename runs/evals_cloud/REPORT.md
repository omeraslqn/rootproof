# Cloud evaluation of the agent's explanations: result

29 December 2026. Rule and labels were fixed before the first call (`PLAN.md`, `labels.json`).
Numbers: `comparison.txt`, made by `compare.py` from `results.jsonl` and `labels.json`.

## Result: not useful here

Future AGI's `groundedness` with `turing_flash` graded 16 explanations. All 16 calls were answered; none failed.

| | All 16 | Without the 2 borderline |
|---|---|---|
| Unsupported explanations that got Failed | **0 of 3** | 0 of 3 |
| Supported explanations that got Failed | 1 of 13 | 1 of 11 |
| Agrees with our labels | **12 of 16** | 10 of 14 |
| An evaluator that always says Passed | 13 of 16 | 11 of 14 |

The rule asked for at least 2 of the 3 unsupported and at most 2 false alarms. It caught none.
Nothing in the project changes: no verdict, score, threshold, label or prompt.

## The four disagreements

Read against the recorded experiments. This is our reading, not a neutral one.

- **hudp_r1** (label unsupported, cloud Passed). The explanation says the card moves to the *done* bucket.
  In e5 and e7 it is in To-Do and the Done bucket is empty. The cloud's own reason says "To-Do", so it
  describes the measurement correctly and misses that the explanation says something else. **Label looks right.**
- **ysoa_r1** (unsupported, Passed). The explanation blames the done bucket. In e12 and e15 the done bucket stayed at 6 and only the default bucket changed, and the card then landed in To-Do. The cloud's reason does not
  mention these experiments. **Label looks right.**
- **jfwk_r3** (unsupported, Passed). The cloud argues that the present repeat settings give a wrong date, so they
  are misconfigured. The wrong date is real (e4), but the only other setting tried gives 31 January again, two
  seconds later (e13). No setting was shown to be right. **Label looks right, but this is the most
  arguable of the three**: "misconfigured" is a vague word.
- **cgia_r2** (supported, Failed). The cloud says five experiments show that setting the bucket to 7 changes
  nothing. That is true of those five, where the card already lay in the column. It leaves out e12, where the card
  was moved out and back and then left the open list. **Label looks right, but the objection has a point**: the
  setting alone does not repair cards already there. Our written reason also leans on e13, which is a weak
  control (the card never left the column, and the version differed). The same claim got Passed in cgia_r1 and
  cgia_r3, on similar experiments.

No label or count was changed.

## Limits

- 16 items, only 3 of them negative; one template, one model, one pass, no repeat. No rate can be drawn.
- Labels are ours and not blind: the author knew the runs, the gate results and the causes.
- Contexts are long (18,000 to 75,000 characters). Shorter ones might do better; not tried.
- This says nothing about Future AGI's evaluators in general.
- Cost: the usage page showed 1 credit of 2,000 for call 1, and $0 (`CALL_1.md`). The 0.01 in `results.jsonl` is a
  cautious figure typed for that 1 credit, not a measured price. After call 16 the page showed 16 of 2,000 free credits used, a period total of $0 and no card (seen in the browser, 29 December).

## Why the result is not on our trace page

Fact: after call 1 the Evals tab was empty at four looks on 29 December. No answer carried
`skipped_step` (executed, `results.jsonl`), and the documented request was sent (`trace_eval`, `span_id`, name).

Read in the public platform source (commit 9b929de6, 22 December; the cloud may run other code):

- The call stores a waiting record. A job, by default every 10 seconds, turns it into an eval **only if the span
  exists in the PostgreSQL span table**. If it does not, the record waits and nobody is told
  (`tracer/utils/inline_evals.py`, `tfc/temporal/schedules/tracer.py`).
- That span table is marked deprecated. The current collector writes spans to ClickHouse, a different store
  (`tracer/models/observation_span.py`, `docs/CH25_MIGRATION.md`).
- A span outside the key's workspace is also dropped without a word in the answer.

**Guess, most likely:** our spans are only in the newer store, so the 16 results wait for spans that never come.
Other possible causes: a workspace mismatch, or a longer delay. We cannot tell them apart from outside.
The free check is to look at the page once more later. Sending again would not help.

## Can real evals be shown on our existing traces?

Probably yes, with an Eval Task made by hand. The docs name it as the way to get platform eval columns (read).
Not tried. Traces expire about 9 January.

1. Open the project, **Spans** view, **Evaluate > Add evaluators**.
2. Task Name: `verdict-arguments-json`. Run evaluations on: **Spans**.
3. **Add Evaluation**, search `is_json`, **Add**. Name: `verdict-json`. Map `text` to `input.value`. **Add Evaluation**.
4. Filters: Span Name is `tool-propose_verdict` (the filter exists in the source; its place on the cloud page is a guess).
5. When to run: **Historical data**, a time window that contains 26 December.
6. Data to evaluate: percentage of matching spans, **All**, **Custom limit**, Matching rows to process: **16**.
7. **Test on this row**, then **Create task**.

16 evaluations. List price for code checks is $0.50 per 1,000 (read), so about $0.01; at most about 16 credits (guess),
plus perhaps 1 for the test. The platform picks the 16 spans, from any arm.

**This is only for show.** All 73 such spans in our saved export already parse as JSON (executed), so every
result would be Passed, and our own code checks this anyway.
A `groundedness` task over the old spans would be worse: no span holds measurements and explanation apart, so the
model's own claims would support themselves, and the same evaluator missed all three wrong explanations here.

## Recommendation

Not worth it as a measurement; do the `is_json` task only if the organisers require visible evals, and then call it a format check.
