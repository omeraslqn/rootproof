# Triage of the 17 trace findings, second pilot (26 Dec 2026)

Source of the findings: `scores/platform_notlari.md` (committed in 757329f, not changed here). The local
records were opened after that commit. "Known" follows `docs/IKINCI_PILOT_IZ_YORDAMI.md` step 7: same cause
as something written down before the run, and doubtful cases count as known.
Records: `batch/<run>/events.jsonl` and `gate.jsonl`. Facts about them are OKUNDU; replays and tests are
ÇALIŞTIRILDI. Written by the builder of the tools, so the labels need an independent look.

## Result
| # | Finding | Verdict on it | Known before the run? | Action |
|---|---|---|---|---|
| 1 | Side prediction refutes a working remedy, no reason given | Prediction: model's choice, against the prompt. Missing reason: system defect | Refutation: known (B4). The silent message: close to `docs/analiz_k4.md` ("HYPOTHESIS iletisinin üç nedeni"), so known | Reason is stated now. The refutation stays |
| 2 | "Column is empty" refused three times, key not named | System defect (message). The refusal itself is intended | Known (B7, condition on a path that is not there) | Message fixed |
| 3 | Cure answered with "cannot be evaluated", charged | System defect | **Doubtful.** The rule was deliberate and written (prompt, `core/logic.py`); its effect on a cure was not written down. Nearest: B7. Counts as known | Fixed |
| 4 | Gate silent about k3b's useless check | Intended: the check is recorded, never judged | Known by design (`gate.py`, `_compare_arm_check`) | None; disclose |
| 5 | SYMPTOM_AFTER against the arm's own result | Narrow check: model. Silence of the gate: intended | Known (B2) | None; disclose |
| 6 | One change, two names | System defect, small | **New**, as far as found | Fixed |
| 7 | Rewording a known id turns the request back | Intended rule, strict | Known (B7) | None; disclose |
| 8 | HYPOTHESIS rejections use up proposals | Intended, in the prompt | Known (B12) | None (counting) |
| 9 | Experiment charged with a check known to be invalid | Intended charging; model ignored the note | Known (B2) | None (counting) |
| 10 | Repeats charged without a hint; `repeated` misleads | Repeats: model. Name: minor system defect | Repeats known (`docs/analiz_k4.md`, repeated experiments); the name is new and minor | None; disclose |
| 11 | "It fails or has no effect" | System defect in the gate's text | One message for two outcomes: not found in the list, minor. Unusable rivals are known (B12) | None (gate); disclose |
| 12 | Filtered page response missing from the case | System limit | Close to B6, so known | None: changes the input of every arm |
| 13 | Old results shortened and read again | Intended trade-off | Known (history shortening, `docs/devir/arac_kutusu.md`) | None |
| 14 | Reasoning tokens not in output tokens or cost | System defect in trace data | Known: the cause was written down on 23 Dec (`docs/arastirma/futureagi_yerel.md` line 43), now B18. Only the platform's too low cost was not written down | Fixed |
| 15 | Root span empty; refused tool calls "OK" | System defect in trace data | Root span attributes were documented (`docs/devir/arac_kutusu.md`); the status of refused calls is **new** | Fixed for refused calls; root span not |
| 16 | Tool schemas, settings, shortened text not in trace | System defect in trace data, minor | Not in the list: **new** | Fixed |
| 17 | Draft states an untested conclusion | Model's wording; the draft goes to nobody | Known by design (draft kept as unverified) | None |

What may be claimed as found by reading traces: 6, 15 (refused calls), 16, and the small points in 10 and 11.
None of them changed a verdict, as far as the records show. 1, 2 and 3 were seen again or are doubtful.

## Evidence
1. k4 rbyo. e2: upgrade, absent, h1 SUPPORTED. e4: `service.timezone=UTC`, prediction h1 "present", result absent,
   h1 REFUTED. e6, e7, e9, e10 repeat the upgrade under h5, h7, h9, h11: absent, REFUTED at once. Both proposals fail
   HYPOTHESIS. The prompt says "make no prediction there". Six experiments (e5 to e10) followed.
2. k4 hzmo e1, e7 (`body.1.tasks`) and e8 (`body.*.tasks`): turned back, not charged. The same missing key also
   stopped k4 hzmo in pilot 1 (e1) and in stage 4 (r1, r2, r3).
3. k4 qvte e7: 412 before, 200 after the upgrade, `body.message` gone. Result null, charged. e8 and e9 did it again
   with the status alone. The verdict was accepted anyway. The older "cannot be evaluated" results in hzmo are another
   case: there the key was missing on the untouched copy.
4. `gate.jsonl`: k3b qvte, own check present before and after the accepted remedy; k3b hzmo, own check not evaluable
   ("no value at 'tasks'") before and after, in both proposals.
5. k4 wkdu: `body.1.identifier` contains "#": the arm's check present before, absent after; the gate still measured the symptom 3/3.
6. k4 wkdu e8, e11: `project[1].before[2]`; proposal 2: `project.position`.
7. Five requests turned back, none charged. In four of them a remedy had changed too, so accepting mere rewording would
   have helped only wkdu e3.
8. Five of six k4 rejections are HYPOTHESIS only. 9. hzmo e11. 10. rbyo e5 to e10.
11. k3b rbyo: the rival's `PUT /filters/1` answered 405, `failed actions [0]`. Every other gate check passed. The arm then gave up.
12. The case has the unfiltered response only; k4 read the page itself, k3b cannot.
14. `events.jsonl` of the ten runs: 16,673 output and 57,261 thinking tokens, as in the note. How they are billed was not checked.
17. `reply` events: `written_by: code`. The draft is stored as `unverified_draft_reply`.

## Fixes (src/toolbox, one sentence in src/arms/k4.py)
| Fix | What changes | What does not |
|---|---|---|
| 1 | Each experiment result has `refuted_by`, e.g. `{"h5": "e4: expected present, was absent"}`. The HYPOTHESIS message names the experiments and says that with this check a new id with the same verdict and the same steps in the same order is refuted too | Status, what may be proposed |
| 2 | The message names the missing key and says that a key left out of the answer cannot be tested, also not for being empty | Which checks are refused. No existing keys or values are listed |
| 3 | After a change, if every answer is 2xx and one readable condition is false, the symptom is absent although another field is gone. The echo rule applies to the readable part | Untouched copy: every condition must still work, so a slip in a path shows. A 4xx answer or no false condition: still null. Charging |
| 6 | An order entry in `data_changes` also has `stored_as`, the gate's name for the field | Old field name, so K1 and the echo rule read the same |

All of it is the arm's own record, its own request, or its own copy. Nothing names a cause or a remedy.

**Arm C (k3b): not touched.** It runs no experiments and has no ledger. Its prompts and the schema of `propose_verdict`
have the same hash as before (`8889c1ed6beb7c76`). None of the changed texts can reach it: messages about proposal
form are unchanged. All four fixes help only arms that experiment (U, and K1 which ignores the new fields).
That is even-handed in the sense that the defects existed only there, but it is one more change in favour of U and
has to be said beside any U - C number. Prompt and tool hashes of U changed: old runs cannot be pooled with new ones.

## Not fixed, to disclose
- A wrong side prediction still refutes a right explanation for as long as the check stays (1). Refusing such
  predictions or not counting them changes the refutation rule; wrong explanations are also caught this way (k4 nfgi e3).
  The clearer message may save experiments; it would not have rescued rbyo.
- Price of fix 3 (audit K15): a harmful action can get a wrong SUPPORTED. If it removes an entry that the check reads, one
  condition can become false and another unreadable. That is "absent" now and was null before; it can also refute the right
  explanation. A check with a single count could already do this (B3, B3b). In the audit the real gate rejected such a
  proposal (GOAL, SYMPTOM_AFTER, HEALTHY, DATA; `runs/stageB/audit_kollar/re5/attack_gate_vanish.txt`).
- "The list is empty" cannot be written when the application leaves the list out (2).
- The gate does not tell an arm that its own check is useless or narrower than the complaint (4, 5).
- Rewording under a used id costs a reply (7). HYPOTHESIS rejections, invalid checks and repeats are charged (8, 9, 10).
- The rival message covers both "refused" and "no effect" (11). The filtered page is missing from the case (12).
- The prompt shared by both arms still says that a condition on a missing key cannot be evaluated. After fix 3 that is
  stricter than the tool. It was left alone because C reads the same text.

## Repairs that pilot 3 has to show (all new except 14, which was known)
| # | Finding | Trace of pilot 2 | Change | Field to look at in a pilot 3 trace |
|---|---|---|---|---|
| 6 | One change, two names | d918fe58-8019-4733-a3f1-b4a18d8be8fd | `src/toolbox/tools.py`, `_changes` | Tool span, `output.value`: `reads.data_changes[].stored_as`. Only if a remedy moves the order of an object |
| 14 | Known, not new: reasoning tokens missing from output tokens and cost | all ten, e.g. 2e87214f-4220-4b3c-8e56-3aa699876010 | `src/llm/tracing.py`, `traced_chat` | LLM span: `gen_ai.usage.input_tokens` + `gen_ai.usage.output_tokens` = `gen_ai.usage.total_tokens`; the part stays in `gen_ai.usage.output_tokens.reasoning`. The platform's cost should rise |
| 15 | Refused or failed tool calls look OK | 2e87214f-4220-4b3c-8e56-3aa699876010 | `src/llm/tracing.py`, `tool_outcome`, `traced_tool` | Tool span: `tool.outcome` (ok, refused, failed, rejected), `tool.outcome_reason`, status ERROR for refused and failed; `error_count` of the trace |
| 16 | Tool schemas and request settings missing | all ten, e.g. d918fe58-8019-4733-a3f1-b4a18d8be8fd | `src/llm/tracing.py`, `traced_chat` | LLM span: `gen_ai.tool.definitions`, `gen_ai.request.parameters` |
| 10 | The name `repeated` misleads (minor) | 3a68c57e-7746-4bc9-ba38-494eb4170d83 | none | - |
| 11 | One message for "refused" and "no effect" (minor) | 51a6a077-1bba-436c-8169-a6530afec7db | none (gate) | - |

Until pilot 3 has run, the repair is shown only in local spans, not on the platform.

- A gate rejection stays status OK with `tool.outcome` = rejected: the tool worked and answered.
- Left as they are: complaint and outcome on the root span (15); shortened text and the notices an arm adds to a tool
  result (16). The next `input.value` shows what the model really got.
- Cost and output tokens on the platform are not comparable with pilots 1 and 2. `events.jsonl`, `result.json` and the
  counters keep visible and reasoning tokens apart, as before.
- **Same for all arms:** U, C, K2 and K3 share this code; K1 calls no model.
- **No byte sent to the model changes, and no arm behaves differently (ÇALIŞTIRILDI):** `runs/stageB/triage/spans/compare_requests.py`
  plays all 20 runs of both pilots with the tracing of c3e813c and with the present one, against a server on 127.0.0.1 that
  returns the recorded answers. Request bodies, tool calls, run notes, usage and span names are equal in 20 of 20
  (`compare_requests.txt`, with hashes). It compares the tracing only; the U prompt sentence of fix 1 is on both sides.
- In that replay k4 hzmo shows 8 refused calls, the number the observer counted, and the ten runs sum to 73,934 output
  tokens, 57,261 of them reasoning (`spans_summary.txt`). The span files (9 MB) were removed; the script writes them again.
- Account identifiers: none in the new attributes; a word search over the replayed spans found none. Not covered: an error text
  of the model service is recorded in the exception event as before, and could name a cloud project. The spans of both pilots hold no exception event and no long project number (searched).
- Tests: 175 + 90 passed (`runs/stageB/tests/spans_{a,b}.txt`).

## Checks (ÇALIŞTIRILDI, no model, script `runs/stageB/triage/all.sh`)
- Tests: 414 + 191 passed (`runs/stageB/tests/triage_{a,b}.txt`); scorer and score upload tests 74 passed (console only).
- Replay of both pilots, U runs only (`runs/stageB/triage/{pilot1,pilot2}/compare.txt`). Not a result: the model would have
  answered the new messages differently. Pilot 2: the only changed measurement is qvte e7, null -> absent; gate decisions are
  the same in all ten runs, only the rbyo message is longer. The changed status in pilot 1 qvte (e6, e7) comes from the earlier echo fix.
- Auditor's attacks: same outcomes, the gate still rejects all three with HYPOTHESIS (`runs/stageB/triage/attacks/`).
- K1 through the router on the five known worlds: same verdicts as before, 5/5 (`runs/stageB/k1_check6`).
- An unfinished first form of `refuted_by` listed every miss; it grew too long in the rbyo replay and was cut to the first one.
- Not tried: how the real model reacts to the new messages.
