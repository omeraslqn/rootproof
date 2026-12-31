# Trial with our Gemini model

Written on 30 December 2026, before any model request in this environment. Labels: **read** (in a record), **guess**.

## What it is

Until now only programs without a model have played here. This trial lets a model play as an outside agent: `gemini-3.5-flash-lite`, reasoning effort `medium`, the model and settings of our product agent. The adapter is `gemini_agent.py`.

**What it is not.**
- It is not a counted run of [RULES.md](RULES.md) and changes nothing there.
- It gives no new accuracy figure for RootProof. Its counts are not mixed with those of stage 4 or stage B.
- **The tasks are not new to us.** They are three known test worlds. Our model agent was tried on all three before (right in 3 of 3, 3 of 3 and 2 of 3 runs), and we chose the tasks partly because of those results (RULES.md, section 2). So a good result here is no surprise and says nothing about other problems.
- Three rounds are few. We name counts, not rates.

## What the model gets

- The environment's instructions, case, limits, tools and results, unshortened.
- One added text, `FORMAT` in the adapter: call the tools as functions, one at a time; each call is passed on as a line and answered. No other hint. The prompt of our product agent and the playbook are not used. The environment's instructions do hold our agent's general knowledge and method of proof; every outside agent gets them.

The adapter corrects nothing. Several calls in one reply are all sent, in order, one step each. Text without a call is sent as it is; the environment runs it if it is an action and otherwise calls it unreadable. Broken arguments are sent broken.

Limit: 35 requests per task, repeated ones included. The model is not told this number.

## Order

1. **Practice:** one round on seed 0, only to see that the connection works. It is reported apart and never added to the trial.
2. **Repairs, if needed:** only defects of the connection. Never the text given to the model, the model settings, the limits or the environment. Each repair is listed below with its reason. After a repair, practice may be repeated; every practice round is reported.
3. **Trial:** 3 rounds, each with a new random seed, one after another. It is run **once** and reported whatever comes out. It follows whatever the result of the practice is, unless the connection cannot be repaired; then that is reported. If the trial is interrupted, it is not started again: finished tasks are reported, the others are not measured.

There is no pass threshold.

## What is counted

For the practice and the trial separately:

| Count | Where it stands |
|---|---|
| Passes, per task and per round (a round passes only with all three) | `summary.json`, `end.json` of each task |
| Firm wrong verdicts proposed: every `propose_verdict` with a firm verdict that is not the right one, also if it was sent back. How many of them the gate accepted is given apart | `messages.jsonl` of each task |
| Proposals the gate refused: `accepted` is false and `failed` is neither `EVIDENCE`, `FORM` nor `MEASUREMENT`. Those three are given apart | `messages.jsonl` |
| Requests and tokens, repeated requests included | `end.json` of the adapter |
| Voids (a copy broke down; the environment repeats the task once with a new seed) | `summary.json` |
| Tasks not measured, with the reason | `end.json` of the adapter |

**Not measured is not a wrong answer.** If the quota runs out, the service fails, the time runs out while waiting for it, or the adapter itself breaks, the adapter ends without an answer. The environment then writes `fail` with the reason "the agent has ended" or "no answer in time", and its `Passed: no` does not know the difference. The adapter's record does: `"measured": false`. A task with the reason "no answer in time" is not measured, whatever the adapter's record says. Such a task is reported as **not measured**, and its round as incomplete. It is not repeated.

These count as a **fail**, because the model caused them (`"measured": true`): the 35 requests are used up and the model gave at least 25 replies (the limit of our product agent); the conversation is too long for one request; a reply that cannot be read or passed on; a request that the service refuses although it accepts a harmless one. If the 35 requests are used up with fewer than 25 replies, or if the harmless request gets no clear answer, the task is not measured.

Passes are given out of all 9 tasks, with the number not measured beside them.

## Requests

Recorded runs of our product agent on the same worlds (read, `http_requests` or `http_attempts` in `result.json`):

| Task | Requests in three runs | Records |
|---|---|---|
| easy | 9, 4, 4 | `runs/stageB/main/k4_case-wmgo_r*` |
| medium | 11, 16, 11 | `runs/stageB/main/k4_case-hudp_r*` |
| hard | 20, 14, 15 (with server errors) | `runs/stage4/main/k4_case-wkdu_r*` |

That is 104 for three rounds, about 35 for one. Here the evidence rule is stricter, more experiments are allowed and calls are sent one at a time, so we expect more: 35 to 70 for the practice and 100 to 220 for the trial (guess). The most possible is 105 and 315, together 420, without the repeats of void tasks.

The shared counter stops at 480 a day, of 500 free ones. A task starts only if 35 more requests still fit. The day changes at 11:00 Turkish time. Start the trial only if at least 315 are left.

## Commands

From the repository's folder, with everything committed. Do not run anything else that uses the key. Keep the lid open: `caffeinate` does not stop a closed laptop from sleeping.

```bash
# requests left today (no request is sent)
PYTHONPATH=src .venv/bin/python -m runner quota --status

# 1. practice
/usr/bin/caffeinate -i build/evals_trial/env/bin/python alk_env/run.py --agent-command "$PWD/.venv/bin/python $PWD/alk_env/gemini_agent.py" --seed 0

# 2. the trial, once
/usr/bin/caffeinate -i build/evals_trial/env/bin/python alk_env/run.py --agent-command "$PWD/.venv/bin/python $PWD/alk_env/gemini_agent.py" --rounds 3
```

## Records

- `runs/alk_env/dev/<time>/`: the environment's records, as for every trial. `agent_stderr.txt` in a task's folder ends with the adapter's `end.json`; its `record` names the folder below.
- `runs/alk_env/gemini/<time>/`: one folder per task, with `requests.jsonl` (every request and reply, without the key) and `end.json`. `"stopped_by": "killed"` means that the process was killed before it could write its end; that is not measured.

Nothing is sent to Future AGI.

## Repairs after the practice round

None so far.

## Practice round and start of the trial (written before the trial)

Practice, 30 December 2026, 09:17 Turkish time, seed 0, `runs/alk_env/dev/20261230T061722061863Z`: easy passed, medium passed, hard **not measured** (the model service answered HTTP 503 until the time ran out, after 11 replies). 41 requests, 7 of them answered with 503. The connection works; nothing was repaired and nothing was changed.

The trial starts at 11:02 Turkish time on the same day, when the new day of free requests has begun. The time was chosen because of the service, not because of the answers: 7 of 41 requests failed between 09:17 and 09:28, and in our counter the hour from 11:00 on 26 December had no failure in 91. If the computer is asleep at 11:02 and wakes after 11:30, the trial does not start by itself.

## Result of the trial

30 December 2026, 11:02 to 12:09, `runs/alk_env/dev/20261230T080203469468Z`: **4 of 9 tasks passed**, all 9 measured, no void. No round passed with all three tasks.

| Task | Round 1 | Round 2 | Round 3 |
|---|---|---|---|
| easy | pass | pass | pass |
| medium | fail | fail | pass |
| hard | fail | fail | fail |

In all five failures the model used up its three proposals. 167 requests (18 of them answered with HTTP 503), 149 replies, 9,138,607 tokens.

21 firm proposals: 4 accepted, 11 sent back by the evidence check (`EVIDENCE`), 6 by the gate (`HYPOTHESIS`). **10 of them named a wrong firm verdict** (9 on hard, 1 on medium), and **none of these was accepted**. On medium the right verdict was refused when the model's own recorded predictions contradicted it.

This trial was played on version 1 of the environment (commit `3727639`; the frozen files are those of the first counted run). In that version the six `HYPOTHESIS` refusals each cost a proposal, against the rules; version 2 repairs this. Whether the two medium tasks would have ended differently is unknown.

Records: packed in `runs/alk_env/dev.tar.xz` (the environment's) and `runs/alk_env/gemini.tar.xz` (the adapter's). `20261230T060700467142Z` and `20261230T060731044691Z` in the first archive are the auditor's tests of the adapter with a **fake** model, not results of Gemini.

## Second trial, on version 2 (written before it)

Reason: version 1 charged six refusals against its own rules, so its result is not quite the result of the rules as written. This is the only reason; the first result stays and is reported beside the second.

Everything above holds: same model, adapter text, limits and ways of counting. 3 rounds with new seeds, one after another, **once**, no practice round, not before 31 December 2026, 11:00 Turkish time, with at least 315 free requests left. The code is that of `ec5256d` (frozen files unchanged). Whatever comes out is reported, also if it is worse. There is no third trial of this model.

## Result of the second trial

31 December 2026, 12:36 to 13:44, `runs/alk_env/dev/20261231T093627982326Z`, commit `7900343` (frozen files as in `ec5256d`): **4 of 9 tasks passed, 4 failed, 1 not measured**, no void. No round passed with all three tasks; round 1 is incomplete.

| Task | Round 1 | Round 2 | Round 3 |
|---|---|---|---|
| easy | pass | pass | pass |
| medium | pass | fail | fail |
| hard | **not measured** | fail | fail |

Why the five others ended:

| Task | End | Counts as |
|---|---|---|
| hard, round 1 | The model service answered HTTP 503 until the time ran out: 16 requests, 11 replies. Until then one wrong firm verdict, sent back | not measured |
| medium, round 2 | All 35 requests used, 7 of them answered with 503; 28 replies | fail (at least 25 replies) |
| medium, round 3 | All 35 requests used, 8 of them answered with 503; 27 replies | fail (at least 25 replies) |
| hard, round 2 | Three proposals used up, all with a wrong firm verdict | fail |
| hard, round 3 | The model ended with `NOT_PROVEN` | fail |

The environment writes `fail` for the first three alike ("the agent has ended"); the adapter's `end.json` tells them apart, by the rule written before the first trial. In both medium tasks the model still had all three proposals. Without the 503 answers it would have had a few more replies; whether that would have changed anything is unknown.

187 requests (37 of them answered with HTTP 503), 150 replies, 8,617,528 tokens.

26 firm proposals: 4 accepted, 22 sent back by the evidence check (`EVIDENCE`), none refused by the gate (`HYPOTHESIS`). **7 of them named a wrong firm verdict** (all on hard), and **none of these was accepted**. 17 of the 22 cost no proposal. The other 5, all on hard, each cost one, as the rules say, because the model's check disagreed with the environment's measurement.

The repair of version 2 worked as intended: 6 proposals were refused because the model's own recorded predictions contradicted them, the reason that version 1 called `HYPOTHESIS`. They now came back as `EVIDENCE` and cost nothing. All 6 were on medium and named the right verdict.

### Both trials side by side

| | First (version 1) | Second (version 2) |
|---|---|---|
| Passed / failed / not measured, of 9 | 4 / 5 / 0 | 4 / 4 / 1 |
| easy, medium, hard passed, of 3 each | 3, 1, 0 | 3, 1, 0 |
| Rounds passed | 0 of 3 | 0 of 3 |
| Requests (answered with 503) | 167 (18) | 187 (37) |
| Replies | 149 | 150 |
| Tokens | 9,138,607 | 8,617,528 |
| Firm proposals: accepted / `EVIDENCE` / `HYPOTHESIS` | 4 / 11 / 6 | 4 / 22 / 0 |
| Wrong firm verdicts proposed (accepted) | 10 (0) | 7 (0) |

The trials differ in the version, but also in the seeds and in how often the service failed. So the table does not show what the new version changed in the model's results. There is no third trial of this model.

Records: packed in the same two archives as those of the first trial.
