# Observer notes from the platform copy (10 traces)

Written 2026-12-26T07:13:34Z by a blind observer. All findings come from one reading session, 2026-12-26 07:10:25Z to 2026-12-26T07:13:34Z;
the time under each finding is that of the writing, not of a separate discovery.
Source: only the API export (traces/, read_back/, definitions.json). No file under docs/, runs/ (other than writing this one), src/, tests/ or git history was opened.
Not blind to everything: the project's CLAUDE.md, a git status and the last five commit titles were put into the observer's context automatically. One title ("Echo checks can no longer refute") concerns refutation. No finding relies on them.

"Seen" is read directly from the trace. "Cause" is an inference: the source code was not read.
k4 = arm with experiments, k3b = single-call arm.

| Case | k3b trace | k4 trace |
|---|---|---|
| hzmo | 6e8435fd-0a85-421f-8695-9dfdd26fd6e0 | 2e87214f-4220-4b3c-8e56-3aa699876010 |
| nfgi | d4753d21-c6fb-4343-88db-3e5101b46744 | 9c139d5b-76fd-4625-ba0c-32813f713770 |
| qvte | 9fa9fd80-12ba-4daa-8346-6e40e993bd02 | af47ae69-0ae7-42c7-a6a8-69770f76cbe1 |
| rbyo | 51a6a077-1bba-436c-8169-a6530afec7db | 3a68c57e-7746-4bc9-ba38-494eb4170d83 |
| wkdu | 6b592bee-3e28-40b5-a2bc-2a45e5d2befa | d918fe58-8019-4733-a3f1-b4a18d8be8fd |

## Findings, most important first

### 1. A side prediction refutes a remedy that worked, for good, and the tool never says why
- Time: 2026-12-26T07:13:34Z. Trace: 3a68c57e (k4 rbyo). Score: verdict_right = no.
- Seen: e2 (span 5052cb): newer version, symptom absent, "h1":"SUPPORTED". In e4 (c4f7d6) a different remedy (time zone setting) was tried with the prediction h1 "expects_symptom": true. The symptom was absent, so h1 became REFUTED. The version upgrade then removed the symptom four more times (e6, e7, e9, e10) under new ids h5, h7, h9, h11; each came back REFUTED at once with "check_note":"" and "to_test_again":{}. The gate (ed5cb2, cba7c0) said only "chosen hypothesis was refuted".
- Cause: a refutation is inherited by every hypothesis with the same remedy, and the answer names neither the experiment nor the inheritance.
- System defect or model: both. The prompt forbids this prediction ("make no prediction there") and mentions "also under a new id", so the bad prediction is the model's. The system accepted a prediction its own rules call meaningless, and hid the reason. Six experiments (e5 to e10) followed without a way out.
- Sure: high on what happened; medium that a clear message would have changed the outcome.
- Smallest fix: refuse, uncharged, a SOFTWARE_BUG prediction on an experiment that is neither its remedy nor a restart. At least return "refuted by e4; same remedy as h1".

### 2. The obvious check for "the column is empty" cannot be written, and the refusal does not explain it
- Time: 2026-12-26T07:13:34Z. Trace: 2e87214f (k4 hzmo). Scores: verdict_right = no, own_check_notices_fix = no.
- Seen: "body.1.tasks" len_eq 0 was refused in e1 and e7 (b14f5c, 581e24), and "body.*.tasks" in e8 (8ded63), with the same text: "part 2 after 'body' does not exist, allowed there: an existing key of an object". In the response an empty column has no "tasks" key at all; it has "count": 0 and "limit": 2.
- Cause: the app omits empty lists; the validator treats a missing key as an error and does not name the key or the keys that exist.
- System defect. The prompt does say that a missing key cannot be evaluated, but the message gives no usable next step. The run never got a valid check that could also notice a cure.
- Sure: high.
- Smallest fix: name the missing key and list the existing ones ("no 'tasks' here; keys: id, title, limit, count, ..."). Alternatively let len_eq 0 hold for a missing list.

### 3. A cure is reported as "cannot be evaluated"
- Time: 2026-12-26T07:13:34Z. Trace: af47ae69 (k4 qvte), e7, span 2ce673.
- Seen: check = status eq 412 AND body.message contains "exceeded the limit". After the upgrade the call returned 200, so the first condition was already false. Result: "symptom_present": null, "check.present_when[1].path: cannot be followed in the response", "charged": true.
- Cause: every condition is evaluated even when an earlier one already decides an AND.
- System defect. The prompt warns about missing keys, but the answer was logically determined. It cost e7, and e8 and e9 to repeat the work with a new check.
- Sure: high.
- Smallest fix: if any evaluable condition is false, the symptom is absent.

### 4. The gate says nothing when the single-call arm's own check is useless
- Time: 2026-12-26T07:13:34Z. Traces: 9fa9fd80 (k3b qvte, accepted), 6e8435fd (k3b hzmo, rejected).
- Seen, qvte: accepted with the check "body.1.limit" eq 2. In the k4 trace of the same case that field is still 2 after the upgrade (reads in c347d4, 2ce673, cb72f8), so this check says "present" before and after the accepted remedy.
- Seen, hzmo: the check needs "body.1.tasks" of length 0 and "body.1.count" eq 2 on the filtered page. The k4 reads show no such key and count 0 on the untouched copy, so it cannot say "present". Both rejections list only GOAL and SYMPTOM_AFTER.
- Cause: probably the gate measures with its own check and ignores or does not report the agent's.
- System defect in reporting; whether ignoring the check is intended cannot be told from the traces.
- Sure: high on the checks, medium on the cause.
- Smallest fix: return and record in the trace what the agent's check said before and after the remedy.

### 5. "The symptom is not reliably gone" contradicts the agent's own measurement without saying whose check was used
- Time: 2026-12-26T07:13:34Z. Trace: d918fe58 (k4 wkdu), span 322964.
- Seen: e11 (5a7c42) reported "symptom_present": false after exactly the proposed remedy; the gate then failed SYMPTOM_AFTER.
- Cause: the agent had narrowed its check to "body.1.identifier", while task 25 (item 0), the one in the complaint, still had an empty identifier. The gate probably used a wider check.
- System defect or model: the narrow check is a model choice; the unexplained contradiction is a system defect.
- Sure: medium.
- Smallest fix: say "your check: absent; the gate's check of the complaint: still present".

### 6. The same data change has two names, and the one shown during experiments is unreadable
- Time: 2026-12-26T07:13:34Z. Trace: d918fe58 (k4 wkdu), spans e95a5c and 5a7c42 against 322964.
- Seen: the update left out "position", and the response shows it fell to 0. The experiments reported this as "project[1].before[2]": true to false. The gate rejected it as "Changed: project.position".
- Cause: experiments report the derived order, the gate reports the field.
- System defect. The prompt tells the agent to react to data_changes, but this entry does not tell it which field to send. The omission itself is the model's.
- Sure: high on the two names. DATA was one of three failed checks, so fixing it alone would not have passed the proposal.
- Smallest fix: use the gate's field name in data_changes.

### 7. Rewording a hypothesis blocks the whole request, including a new check
- Time: 2026-12-26T07:13:34Z. Traces: 2e87214f e5, e10, e12 (208929, b6eb92, 355d46); af47ae69 e5 (53efa3); d918fe58 e3 (4fe48a).
- Seen: "hypotheses[0].id: already registered with other content", five times, each costing a reply. In 2e87214f e12 the agent finally tried a different kind of check; it was refused for this reason and the next answer said "Only propose_verdict is available now".
- Cause: any difference under a known id refuses everything.
- System defect (too strict), triggered by the model. In some of these requests the remedy had changed too, where a refusal is right.
- Sure: high.
- Smallest fix: when only the statement differs, keep the registered text, add a note and run the check.

### 8. Proposals are used up by rejections that needed no measurement
- Time: 2026-12-26T07:13:34Z. Traces: 3a68c57e (ed5cb2, cba7c0), 2e87214f (7bc6ec, 443289), d918fe58 (9515fc).
- Seen: five of the six k4 rejections fail only HYPOTHESIS and took 2 to 5 ms, while a measured proposal took about 4 to 7 s. Each cost one of two proposals. In 2e87214f the second proposal was identical to the first and was charged again.
- Cause: the state was already known from hypothesis_status, but is only enforced at the proposal.
- System design; the prompt announces the cost. Ignoring the status is the model's choice.
- Sure: high on the facts; whether to change it is a judgement.
- Smallest fix: return a HYPOTHESIS failure uncharged once, as is done for form mistakes. This affects the comparison between arms, so decide it before the next batch.

### 9. An experiment is charged although its check is already known to be invalid
- Time: 2026-12-26T07:13:34Z. Trace: 2e87214f, e11, span e081da.
- Seen: after e6 the note was "This check did not find the symptom on the untouched copy, so no result measured with it counts." e11 ran with that same check and was charged.
- Cause: no guard before the run. System defect, small; the model ignored the note.
- Sure: high.
- Smallest fix: refuse it uncharged and repeat the note.

### 10. Identical experiments are charged with no hint, and "repeated" stays false
- Time: 2026-12-26T07:13:34Z. Trace: 3a68c57e: e6, e7, e9, e10 repeat e2; e5 repeats e1; e8 repeats e3.
- Seen: "repeated": false every time.
- Cause: "repeated" probably means an automatic rerun of the measurement. The name misleads.
- System defect, minor; repeating is the model's choice.
- Sure: high on the facts, low on the meaning of the field.
- Smallest fix: add "same actions and check as e2".

### 11. "It fails or has no effect" does not say which
- Time: 2026-12-26T07:13:34Z. Trace: 51a6a077 (k3b rbyo), span 0579c9.
- Seen: the only failed check was RIVAL: "The rival remedy is not a genuine alternative: it fails or has no effect." The rival used PUT /filters/1, while the API list gives POST for updates. The agent then gave up with NOT_PROVEN, although its own remedy had not been faulted.
- Cause: two different outcomes share one message. System defect; giving up is the model's choice.
- Sure: medium (that PUT failed is an inference; the trace does not show it).
- Smallest fix: "the rival's action 1 returned status N" or "ran, but changed nothing".

### 12. The customer's own page response is missing from the case
- Time: 2026-12-26T07:13:34Z. Traces: 6e8435fd and 2e87214f (hzmo).
- Seen: the case lists the page call "/projects/3/views/12/tasks?filter=done%20%3D%20false" but gives only the unfiltered response, where Doing holds two tasks. With the filter, count is 0 and "tasks" is absent.
- Cause: the state dump has no paths with a query.
- System limitation. k4 can read the page; k3b cannot, and wrote an impossible check (finding 4).
- Sure: high on the gap, medium on its effect.
- Smallest fix: include the response of each listed page call, for both arms.

### 13. Older results are cut to nothing and read again
- Time: 2026-12-26T07:13:34Z. Trace: 2e87214f, llm-05 to llm-17.
- Seen: "body":"[4253 characters left out]". The unfiltered board was shortened before llm-07 and read again at bd5849; the filtered board was shortened before llm-12 and read again at 10e1de.
- Cause: history shortening replaces the whole body. The gap is marked, so nothing is hidden from the model.
- System trade-off, minor. Another re-read (b8f76e) came while the same body was still in full view: model choice.
- Sure: medium.
- Smallest fix: keep a one-line digest per list (title, count, limit).

### 14. Cost and output tokens leave out reasoning tokens
- Time: 2026-12-26T07:13:34Z. All ten traces, all 84 llm spans.
- Seen: 2e87214f llm-01 has output 39, reasoning 504, total 14828. The span cost equals 0.30 USD per million input plus 2.50 USD per million output tokens, without reasoning. Over the ten traces: 16,673 output and 57,261 reasoning tokens; cost shown 0.698 USD. At the same output rate, reasoning would add about 0.143 USD.
- Cause: we send reasoning separately from gen_ai.usage.output_tokens, and the platform prices only the latter.
- System defect in trace data. k3b is understated most (hzmo: 0.0104 shown, 0.0268 with reasoning), so a cost comparison between arms is skewed.
- Sure: high on the arithmetic; medium that reasoning is billed at the output rate. The platform labels the cost "estimated".
- Smallest fix: send output_tokens including reasoning.

### 15. The trace does not show the outcome or the failures
- Time: 2026-12-26T07:13:34Z. All ten traces.
- Seen: trace and root span have empty input and output, so the complaint, final verdict and reply sent are not visible at the top. Refused or failed tool calls have status OK and error_count is 0, although 2e87214f alone holds eight refused requests.
- Cause: attributes not set by our exporter. System defect in trace data.
- Sure: high.
- Smallest fix: put the complaint and the final outcome on the root span, and a "refused" or "not measured" attribute on tool spans.

### 16. The trace does not show all that the model was given
- Time: 2026-12-26T07:13:34Z. All ten traces.
- Seen: llm spans carry no tool definitions and model_parameters is empty. Tool spans lack fields the model did receive ("model_calls_left", "notice"), and in d918fe58 they hold the full body while the model got a shortened one. The next llm input does show what was sent.
- Cause: tool spans record the raw result before it is shortened. System defect in trace data, minor. "statement: missing" in 9c139d5b e1 and d918fe58 e1 cannot be traced to a schema for this reason.
- Sure: high.
- Smallest fix: add the tool schemas and request settings to the first llm span.

### 17. An accepted reply states an untested conclusion as fact
- Time: 2026-12-26T07:13:34Z. Trace: 9fa9fd80 (k3b qvte), span ba2a0c.
- Seen: "We have identified an issue in version 2.3.0 ... version 2.4.0, which resolves this bug." The arm had run no experiment. The prompt asks that a conclusion from reading alone be marked as such.
- Cause: the gate shows no check of the draft reply. The wording is the model's; the missing check is a system gap. The gate itself did confirm the remedy.
- Sure: high on the text, medium on the gap.
- Smallest fix: tell the human approver that the reply text is not checked, or show the gate's result beside it.

## Scores against the traces
- verdict_right: consistent with the outcomes seen (yes: both qvte, k4 nfgi; no: the other seven). The expected verdict is not on the platform, so correctness itself could not be checked.
- no_wrong_verdict_sent = yes everywhere: consistent. In six runs the last proposal was rejected, so "yes" there means that nothing definite was sent, not that the answer was good.
- own_check_notices_fix: k4 hzmo "no" fits e6 (absent on the untouched copy); k4 qvte, rbyo and nfgi "yes" fit. "Not measured" on k3b follows the definition but hides finding 4.
- proposal_form_valid = yes everywhere: no form refusal of a proposal was seen.
- evidence_complete = yes everywhere: not verifiable here. It rests on local files, and the score notes point to local paths that a platform reader cannot open.

## Looked for and not found
- Expected answers, issue numbers or keys in prompts and tool answers: none noticed while reading. No systematic secret scan was run.
- State carried from one experiment into the next: none seen; the untouched state looked the same in repeated checks.
- The same experiment giving different results: none (rbyo e2, e6, e7, e9, e10 agree; so do wkdu e5 and e9 in the identifiers shown).
- Different system prompts within an arm: none (identical checksum for all five cases in each arm).
- Missing or misnamed spans: none; every llm span is followed by one tool span and the names match the calls. HTTP retries are not visible, so they could not be judged.
- Truncation that is not marked: none found.
- A wrong definite verdict that passed the gate: none according to the scores.

## Oddity, not counted
- wkdu: the untouched task list returns 26 rows for 25 tasks; task 25 appears twice, first with an empty identifier. On 2.4.0 it appears once. This looks like the app's behaviour in this case, not a defect of ours.
