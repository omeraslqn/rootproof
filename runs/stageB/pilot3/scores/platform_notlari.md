# Observer notes from the platform copy, third round (10 traces)

Written 2026-12-26T08:33:05Z by the same blind observer as pilot 2; reading session 2026-12-26T08:29:12Z to 2026-12-26T08:33:05Z.
Times beside a span are the span's own start time (2026-12-26, UTC).
Source: only the API export (traces/, read_back/, definitions.json) and my own pilot 2 notes. Nothing else in the project was opened.
Not blind to everything: CLAUDE.md, a git status and commit titles are loaded into the observer's context automatically. One title says that "tool and trace defects seen by the blind trace observer" were fixed. Which ones is not stated, and no judgement relies on it.
"Seen" is read from the trace. "Cause" is an inference; source code was not read.

| Case | k3b trace | k4 trace |
|---|---|---|
| hzmo | 409dfad6-bdac-46e6-ad74-598be3b58783 | a98fb3fb-d0d7-48fe-bd18-f38248afbec7 |
| nfgi | 5d1a7b54-1bce-4c0b-9eab-2b9896141d82 | e7969d81-d522-4774-b94e-adfcf2f93ac2 |
| qvte | ab52adfe-6673-4b31-8543-b5a854dd2152 | 61c551a1-f277-484c-98e2-0af5d0a69f3a |
| rbyo | 136fd0f7-d219-4c61-9e43-0307f8b7c023 | e653d9e9-8131-4336-8cf0-aed18be27a10 |
| wkdu | cd5fb974-8fed-4dd3-b428-838a7cac7432 | aae64edb-2e47-4084-b9ca-6b7d205aaec1 |

## (a) The 17 earlier findings

Summary: gone 2 (6, 14); partly gone 4 (1, 2, 15, 16); still there 10 (3, 4, 5, 7, 8, 10, 11, 12, 13, 17); cannot be judged 1 (9).

| # | Earlier finding | Now | Evidence |
|---|---|---|---|
| 1 | Side prediction refutes, no reason given | **Partly gone** | The reason is shown: `"refuted_by": {"h_config": "e4: expected present, was absent"}` (e653d9e9, c38484, 08:12:26). The dead end did not recur. A SOFTWARE_BUG prediction on another remedy is still accepted and still refutes: aae64edb e6 (7fa0d0, 08:10:18), h_bug "e6: expected present, was absent". That a refutation passes to other ids with the same remedy is not stated. |
| 2 | "Column is empty" check cannot be written | **Partly gone** | The message now names the key and the rule: "('tasks') does not exist ... A key that the answer leaves out cannot be tested, also not for being empty" (a98fb3fb, b1ff86, 08:06:09). The check itself is still impossible and the existing keys are not listed. Two experiments were charged (b1ff86; 563af5, 08:06:53); repeating it was the model's choice. |
| 3 | Decided AND reported as "cannot be evaluated" | **Still there** | a98fb3fb e6 (b1ff86, 08:06:09): conditions `body.1.tasks` len_eq 0 and `body.1.count` gt 0. The count was 0, so the second was false; the result was still null, and charged. This time no cure was hidden by it. |
| 4 | Gate silent about a useless own check (k3b) | **Still there** | ab52adfe (4a1e61, 08:01:32) accepted with `body.1.count` eq 0, a value that is still 0 after the upgrade in 61c551a1 e3 (c0fc78). 5d1a7b54 (37d92f, 08:13:33) accepted with a check whose first step applies the remedy. 409dfad6 (48ef60, 08:05:24) needed count 2 where k4 reads 0; only GOAL and SYMPTOM_AFTER were listed. |
| 5 | SYMPTOM_AFTER contradicts the agent's measurement | **Still there** | aae64edb, twice: 6da2da (08:10:50) after e6 said absent, and 7e94de (08:11:33) after e9 (1ef9ee, 08:11:23) said absent with exactly that remedy. "The symptom is not reliably gone after the remedy." The agent read `body.1.identifier`; row 0 (also task 25) kept an empty identifier. The second rejection ended the run with two experiments unused. |
| 6 | Two names for one data change | **Gone** | aae64edb e4 (9f5c1c, 08:10:00): `"field": "project[1].before[2]", ..., "stored_as": "project.position"`, the name the gate uses. The agent still proposed without position once: model choice. |
| 7 | Rewording blocks the whole request | **Still there** | Six id refusals. Only the wording differed in e7969d81 e9 (cc0e14, 08:14:48, h6). In e653d9e9 e3 (cbba07, 08:12:23) h_bug differed only in wording, but h_config had a new remedy too. The remedy had really changed in e7969d81 e3 (5d11f3) and a98fb3fb e13 (2b255e). The other two are new finding B. |
| 8 | Proposal spent on a rejection without measurement | **Still there** | 61c551a1 (2da451, 08:04:44): HYPOTHESIS after 3 ms, one of two proposals charged. |
| 9 | Experiment run with a check known to be invalid | **Cannot be judged** | No try_* call used such a check. The tool description now says "Needs a check that worked in check_symptom", and a call before any check was refused uncharged (a98fb3fb, 566dc5, 08:06:05). |
| 10 | Identical experiments charged without a hint | **Still there** | e653d9e9 e7 (d26ef9, 08:12:46) repeats e4; a98fb3fb e15 (f7fbe7, 08:08:24) repeats e12; aae64edb e8 (a50c38, 08:11:20) repeats e5. The tool description now visible explains `repeated`: it means an automatic rerun after a failed measurement, so "false" is correct. What is missing is only the hint. |
| 11 | "It fails or has no effect" | **Still there** | e653d9e9 (eddce2, 08:12:51), RIVAL. The rival wrote a value that was already set. The agent recovered with another rival. |
| 12 | Customer's page response missing from the case | **Still there** | hzmo: the page call has `?filter=done%20%3D%20false`; none of the listed state paths has a query, and the case text is unchanged from pilot 2 (hzmo, nfgi, wkdu compared). 409dfad6 guessed count 0, then count 2 for that page. |
| 13 | Older results cut and read again | **Still there** | a98fb3fb: `"body":"[5635 characters left out]"`. 61c551a1: the board read at 1c5952 (08:03:09) was shortened to one item plus "[5 items left out]"; the agent then read a similar list at b516fe (08:03:58, other path). Better than before: gaps carry a note on how to read again. Effect on the result: not shown. |
| 14 | Cost and tokens without reasoning | **Gone** | See (c). |
| 15 | Outcome and failures not visible | **Partly gone** | See (c). |
| 16 | Trace lacks what the model was given | **Partly gone** | See (c). |
| 17 | Accepted reply states untested things as fact | **Still there, worse** | All three accepted k3b replies claim an action that nobody performed: ab52adfe (4a1e61, 08:01:32) "We have updated your installation to version 2.4.0"; 136fd0f7 (c82a7d, 08:11:55) "We have updated your instance to version 2.4.0"; 5d1a7b54 (37d92f, 08:13:33) "We have updated your timezone setting to America/New_York". The wording is the model's; the gate says nothing about it. |

## (b) New findings, most important first

### A. Some refused calls leave no tool span
- Time and trace: 61c551a1, llm-04 (32ae91, 08:01:59); e7969d81, llm-07 (dd3b58, 08:14:13).
- Seen: both replies call try_version_or_restart without `predictions`. The next llm input holds the answer "Not run and not charged: record in 'predictions' what at least one hypothesis expects from this experiment." No tool span exists for either call (19 llm against 18 tool spans; 18 against 17). evidence_complete is still "yes".
- Cause: probably this refusal returns before the span is opened. System defect in trace data. In pilot 2 every llm span had a tool span.
- Also: the tool definition lists only `step` (and `actions` for try_actions) as required, so the schema does not tell the model that predictions are needed.
- Sure: high on both facts, medium on the cause.
- Smallest fix: open the span before this check; mark `predictions` as required.

### B. Leaving out "replaces" counts as "other content"
- Time and trace: e7969d81 e5 (dd1c20, 08:14:08) and e6 (63c8a5, 08:14:13).
- Seen: h3 was sent again with the same statement, implies and remedy; only `"replaces": "h1"` was missing. "hypotheses[0].id: already registered with other content". The message does not name the difference. The agent later registered the same few ideas again under new ids, up to h16.
- Cause: the comparison includes `replaces`. System defect.
- Sure: high on the difference; medium that it caused the growth in ids.
- Smallest fix: ignore `replaces` in the comparison, and name the fields that differ.

### C. MINIMAL does not name the unneeded part
- Time and trace: e7969d81, 0fb1cc, 08:15:55.
- Seen: time zone plus version 2.4.0 was rejected: "The remedy contains a change that is not needed.", with `"unneeded_fields": []`. The notice says that unneeded_fields, "if present, names parts the remedy does not need".
- Cause: probably the list covers only body fields, not whole actions. System defect, small; it may also be deliberate, so as not to give the answer away.
- Effect: none here. The agent tried the time zone alone (e15, 6a1208, 08:16:07) with its last experiment and was accepted.
- Sure: high on the text, low on the cause.
- Smallest fix: say "a whole action is not needed", or leave the empty list out.

### D. The FORM message leads into a charged rejection
- Time and trace: 61c551a1, 1d7c00 (08:04:12), then 2da451 (08:04:44).
- Seen: "rival_id: not the id of an entry in hypotheses, allowed: an id listed there". h3 had never been registered, because its request had been refused. The agent added h3 to the proposal and got HYPOTHESIS, "rival hypothesis differs from the registered one".
- Cause: neither message says that h3 is not registered. System defect in wording; the mix-up is the model's.
- Sure: high on the texts, medium on their effect.
- Smallest fix: "h3 is not registered; registered: h1, h2, h4, h5".

### E. SUPPORTED stands beside a note that the evidence is weak
- Time and trace: 61c551a1 e6 (0624be, 08:03:49); rejection 768045 (08:04:51), VERDICT.
- Seen: h4 is SUPPORTED while check_note says the check was absent "only where an action had itself written the value that the check reads".
- Cause: the tool description says only that a result *against* a hypothesis is then inconclusive. Support is still counted. System design.
- Sure: high on the two fields; medium that the status misled the agent.
- Smallest fix: show such support as "SUPPORTED (echo only)".

### F. "statement: missing" in all five k4 runs
- Time and trace: e653d9e9 (2e411c, 08:12:12), a98fb3fb (0e6be1, 08:05:40), e7969d81 (374f48, 08:13:50), aae64edb (544cfd, 08:09:34), 61c551a1 (3b8367, 08:03:18). Pilot 2: two runs.
- Seen: hypotheses sent without `statement`; refused, uncharged, one reply lost each time.
- Cause: the tool definition does list `statement` as required, so this is the model's mistake. In a98fb3fb the misplaced `path` was repeated three times after a clear message (58a97a, f479eb, 872da8): also the model's.
- Sure: high. Smallest fix: none needed; a short example in the prompt might save the replies.

### G. Minor
- to_test_again still lists hypotheses that are already REFUTED with the current check: eleven entries in e7969d81 e15 (6a1208, 08:16:07). Sure: high. Fix: leave them out.
- One omitted field may be reported as many: 409dfad6 (7dd739, 08:05:18) names eight changed fields (column.*, view.view_kind). That view_kind alone caused them is a guess. Sure: low.

## (c) Missing trace data: the field that now shows it

| Earlier gap | Field now | Still missing |
|---|---|---|
| 14 reasoning in output tokens | `gen_ai.usage.output_tokens` 5124 includes `gen_ai.usage.output_tokens.reasoning` 4681 (409dfad6 llm-01). Span cost = 0.30 USD per million input + 2.50 USD per million output, reasoning included, in all ten traces: 2,349,985 input, 80,746 output (58,229 reasoning), 0.907 USD. `fi.cost.kind`: "estimated" | Nothing |
| 15 outcome of a call | `tool.outcome` (ok, refused, failed, rejected), `tool.outcome_reason` ("GOAL, SYMPTOM_AFTER, DATA"), `error.type`; status ERROR with status_message on refused and failed calls | A read that returned 405 is still "ok" (a98fb3fb d2f6ee, 61c551a1 85e2c6). Gate rejections have status OK, visible only through tool.outcome |
| 15 failure count | `error_count`: k4 hzmo 8, nfgi 5, qvte 4, rbyo 2, wkdu 1; equal to the refused and failed tool spans | The two calls without a span (finding A) |
| 15 complaint, verdict, reply at the top | None. Root span has only run.arm, run.batch, run.case_id, run.target, run.repeat | Root and trace input and output are empty in all ten traces |
| 16 tool definitions | `gen_ai.tool.definitions` on llm spans | Nothing |
| 16 request settings | `gen_ai.request.parameters`: `{"reasoning_effort": "medium", "tool_choice": "auto"}` | Nothing noticed |
| 16 the call as sent | `gen_ai.tool.call.id`, `gen_ai.tool.name`, `gen_ai.tool.call.arguments` | Nothing |
| 16 `notice`, `model_calls_left` | None on tool spans; only in the next llm input | Answers after the last reply cannot be seen as the model would have got them |

## Scores against the traces
- own_check_notices_fix = no for k4 qvte fits e3 (present after the upgrade); yes for nfgi and rbyo fits. "Not measured" for k4 hzmo and wkdu and all k3b.
- proposal_form_valid = no only for k4 qvte, which fits the FORM refusal (1d7c00).
- verdict_right: yes for k3b nfgi, qvte, rbyo and k4 nfgi, rbyo, the five accepted runs. Correctness itself cannot be checked from the platform.
- no_wrong_verdict_sent = yes everywhere: no definite verdict was accepted in the other five.
- evidence_complete = yes everywhere, although finding A shows two calls without a span. It probably judges local files.

## Looked for and not found
- Keys, bearer tokens, local user paths, repository links or issue links: a pattern scan of the whole export found none. This covers only the patterns I tried.
- Different system prompts within an arm; carry-over between experiments; unmarked truncation: none noticed.
- A wrong definite verdict that passed the gate: none according to the scores.

## Not verified
- Every "cause" above, since the code was not read. HTTP retries are not visible.
- Whether any change in results since pilot 2 comes from the fixes: one run per case and arm cannot show that.
