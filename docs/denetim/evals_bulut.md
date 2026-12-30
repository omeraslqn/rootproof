# Audit: prepared cloud evaluation (`runs/evals_cloud/`), 29 December 2026

Auditor did not prepare the work. Nothing was sent, `.env` was not opened, nothing was fixed.
Own records: `runs/audit_evals_cloud/` (`rebuild.py`, `rebuild.txt`, `digest.py`, `digest.txt`).
Labels: **executed** = I ran it, **read** = read in code or official docs, **guess** = neither.

## 1. Dry run and send path

- executed: with network and `.env` blocked (both blocks tested) the payload rebuilds byte for byte;
  sha256 `cd87eb12dddc32a7...` equals `payload.sha256`. The maker's files were not rewritten.
- read: only `--send` reaches the network code. Fixed https URL of Future AGI, no redirects, no proxy or
  `.netrc`, refuses to send if `.env` names another server. The payload hash is checked before the keys are read.
- executed, fake server and fake keys, 34 cases: HTTP 302/400/401/402/403/404/408/409/429/500/502/503,
  time-out, connection error, empty object and non-JSON all stop after one call; no retry. With 59
  earlier calls one more goes out, with 60 none. No fake key in the log, output or error text.
- **Finding A, must fix** (executed): a 200 answer without a grade does not stop the script.
  `output: null`, a missing output, `output: "error"`, `failure: true` and `"status": false` beside a
  result all count as good: 16 of 16 calls were made and each item was marked done. PLAN.md says it
  stops "at the first answer that is not a graded 200". `problem()` must accept only Passed or Failed.
- **Finding B, must fix** (executed): if `evaluations[0]` is null or text, `problem()` raises
  AttributeError before the answer is recorded. It stops, but the possibly charged answer is lost.
- Minor (executed): `--limit -1` sends 15 items. The cap of 60 still holds.
- Minor (read): only the payload hash is enforced. Labels and PLAN are listed in `before_send.sha256` but not
  checked, and the folder is not committed. Commit it before sending, so the order is provable.
- read: after a time-out a rerun uses the same `Idempotency-Key`; docs: a completed request is replayed
  without a new charge, an unfinished one gives 409.

## 2. What would leave the computer

- executed: 16 bodies, 830,486 bytes in the file. Each has: template name, model name, evaluation name
  (contains the project name), the id of an existing span, the agent's one-sentence explanation, and
  the context: synthetic complaint, versions, synthetic installation state, server settings, the
  agent's reads, its changes, check steps and server answers. Headers: the two keys (needed) and the hash.
- executed: no e-mail address, user name, home path, IP address, key-like text, gate or hypothesis words.
  The only person is the synthetic user of the test installation. The maker's scan also found no `docs/` line.
- executed: the case facts of all 16 are already in the traces exported on 26 December.
- The "hash key" is sha256 of the body itself (recomputed, 16 of 16). It reveals nothing beyond the body. Harmless.
- Size (executed, characters): experiments 522k (answers 331k, other reads 145k), facts 170k, reads 31k.
  Not all is needed: repeated identical answers are about 63k. This is a cost and quality point, not a privacy one.

## 3. Format and cost against the official docs (read, 29 December)

- Endpoint, the six body fields, `groundedness` with required `output` and `context`, and `turing_flash`
  match. Unknown fields are rejected; none is sent.
- Not verified: that the result shows on our trace page, that this account may run it, the account's plan
  and remaining credits. The input size limit of Turing Flash was not found in the docs. The largest context
  is 75,271 characters, the first item 52,074, so a good first call does not prove that the largest fits. A too large
  input is refused and not charged (read).
- Contradiction is real: the price list says $1.00 per 1,000 Flash runs; the evaluation FAQ says credits are
  "calculated from the evaluator model's token cost plus a per-run platform fee". No token price for Turing is published.
- List price: $0.001 for 1 call, $0.016 for 16.
- Upper bound (**guess**, stated assumptions): 2.5 characters per token, so at most about 31,000 input tokens
  a call and 335,000 in all; 4,000 output tokens a call; $5 / $25 per million tokens, chosen high; plus
  the fee. **1 call: $0.26. 16 calls: $3.30.** All 60 calls: about $15.
- Free plan: hard cap, no card charge (read). That this account is on it was not verified.
- Should fix: PLAN says to look at the charge after the first call but fixes no amount at which to stop.

## 4. Method

- executed: 24 runs, 16 with a definite proposal; the other 8 have only NOT_PROVEN (5) or no
  proposal (3). The rule is mechanical and no cloud result exists. The labels' texts and sequence numbers match the payload.
- executed: `output` equals the chosen hypothesis' statement in the raw events, 16 of 16; hypotheses, predictions
  and gate words are absent from the context, so the agent's claims do not support themselves.
- I checked all 16 labels against the raw events: **no disagreement**; 13 supported, 3 unsupported. The
  two marked borderline are borderline. My reading was not blind either: I saw the labels.
- Non-blindness is stated. The rule is fixed beforehand, "always Passed" (13 of 16) is stated beside it, and
  no result is claimed in advance.
- Size: a tool that fails items at random meets the rule at most about 5 times in 100 (calculated), so the
  rule is not empty. With three negatives it cannot give a rate, and PLAN says so. Honest at that size.

## 5. Flow back

- executed: nothing in `src/` or `tests/` names `evals_cloud` or `results.jsonl`. read: the script writes only in
  its own folder. No path to the agent, the gate or a verdict.

## 6. Side effects on existing traces

- read: each call logs an evaluation against an existing span; those spans carry no evaluation now
  (executed, saved copy). The local trace copies stay as they are.
- Reversible: **not verified**. The docs list deleting an evaluation configuration; I found nothing on
  deleting one logged result. Treat as not reversible until the traces expire (14 days on the free plan, read).
  What was sent cannot be called back.

## Leak tests

executed: `pytest -q tests -k leak`: 19 passed.

## Verdict

Data, format, labels and method are sound. The stop rule fails its own criterion (A), and one kind of bad answer
is not saved (B). Both are small changes in `problem()`; then test again with these cases.

**KALDI**

---

# Round 2: re-audit after the fixes, 29 December 2026

Offline only: network and `.env` blocked (both tested), fake server, fake keys, nothing sent, nothing fixed.
Own script and output: `runs/audit_evals_cloud/round2.py`, `round2.txt`. It runs the real command line; only the
results file is moved to a temporary folder. The maker's own test gives the same output as saved (executed).

1. **Stop rule: holds** (executed). 32 odd answers of mine, each as call 1 and again as call 3: always one call, then a
   stop. Only an exact Passed or Failed with HTTP 200 continues. Finding A of round 1 is closed.
2. **Raw answer first: holds** (executed). It was on disk in all 32 cases, before anything was read from it.
   Finding B is closed. Two very odd answers still crash afterwards (half a Unicode pair in `error`, a
   cost of 400 digits); the raw answer is saved and nothing more is sent.
3. **Commands: hold** (executed).
   - `--send-first` makes one call; after a grade a second run makes none. After a time-out a second run
     sends item 1 again, on the person's command, with the same `Idempotency-Key`.
   - `--send-rest` makes no call without a graded call 1, without a cost, or with 0, negative, nan, inf or text;
     $0.0313 is refused, $0.03125 allowed. It sends 15 different items, never item 1; run twice, it sends none.
   - Answer and typed cost disagree: the larger one counts and both are kept, without a warning on screen.
   - Rising cost: stops when the costs so far plus the largest one pass $0.50. With a cost that doubles each
     time it stopped after 9 more calls at $0.512. If answers carry no cost, a rise is **not** seen; PLAN.md says the rule is a projection.
   - `--send`, `--limit`, short forms and both modes together are refused.
4. **Payload unchanged** (executed): rebuilt byte for byte, `cd87eb12dddc32a7...`; labels unchanged too.
5. **PLAN.md is truthful** (executed / read): the commands, the $0.50 rule and the 0.87 and 1.45 length ratios match;
   the old hashes are those I recorded in round 1, the new ones match the files.
6. **Keys: fails** (executed). Finding C, must fix. `interpret()` puts the first 100 characters of the
   server's `error`, `error_code`, `skipped_step` or similar into the stop message.
   - If that text repeats a key, the whole key is **printed on the screen**: only the file is cleaned, not the message.
   - If the cut at 100 characters falls inside the key, the cleaning no longer finds it and **part of the key is
     saved** in the `answer` row of `results.jsonl`, a file meant to be kept.
   - It needs a server that repeats the key inside a 200 answer. That is unlikely (guess), but the script itself
     expects echoes, and the maker's test checks only the file and only a short key. Simplest fix: name only the field in the
     message, since the raw answer is already saved.

Notes, not blocking:
- A graded answer with a raw U+2028 or U+0085 character makes `results.jsonl` unreadable for the script
  (`splitlines()` cuts the row): the rest is not sent and no data is lost, but the run cannot go on. `split("\n")` avoids it.
- A typed cost far too small, such as 1e-320, is accepted; the script trusts the person.
- Still not verified: account plan and credits, input size limit, display on the trace, deletion of one logged result.
- The folder is still not committed; commit it before call 1.

Leak tests (executed): 19 passed, 1400 deselected.

**KALDI** (finding C only)

---

# Round 3: last fixes only, 29 December 2026

Offline (network and `.env` blocked, both tested), fake server and fake keys, nothing sent, nothing fixed.
Own script and output: `runs/audit_evals_cloud/round3.py`, `round3.txt`; it repeats all round 2 cases and adds 21 new
answers and 7 spending and cap cases.

- **Finding C is closed** (executed). Server text and both keys were put in every named field, in error objects, 401 and
  500 bodies, response headers, the HTTP reason and exception messages, as call 1 and mid-run. None of it reached the
  screen or the derived rows; the message names only the field or the exception type.
- **Redaction** (executed): whole keys are gone from the saved raw answer, also in nested JSON strings, as a JSON
  key and at the old 100-character cut. One exception: a key written letter by letter as `\uXXXX` is saved in that form
  and could be decoded. I know no usual JSON writer that does this to letters and digits (guess), so it is a note. Look
  through `results.jsonl` before committing it.
- **U+2028** no longer blocks: the rest was sent (executed). The two crashes noted in round 2 are gone too.
- **Spending** (executed): steady $0.03 completes at $0.48. A doubling cost now stops at $0.128, and one rising 10% a call at
  $0.368. Calls whose answer names no cost count at the largest known one. Cap: with 59 earlier calls one goes out, with 60 none.
- **Single jump** (executed): a call costing $2 is paid before it is seen, then the script stops, also on a rerun. The
  code cannot prevent this. **PLAN.md does not say it plainly**: it says only "it is a projection" and "output length is
  unknown". Its new sentence that the total "must stay within $0.50" reads like a guarantee beside that. Add one
  sentence before asking the user for approval, and renew the PLAN hash in `before_send.sha256`.
- If answers carry no cost, no rise is visible to the script at all; only the usage page shows it.
- `--send-first` and `--send-rest` limits: all round 2 results repeat (executed).
- Payload rebuilt byte for byte, `cd87eb12dddc32a7...`; labels unchanged; `before_send.sha256` matches the files (executed).
- Otherwise PLAN.md matches the code (read). The folder is still not committed; commit it before call 1.

Leak tests (executed): 19 passed, 1400 deselected.

**GEÇTİ**, with the PLAN.md sentence to be added before the approval request.

---

# Round 4: the finished evaluation and the texts about it, 29 December 2026

Offline; no call, no `.env`, nothing fixed. What was seen in the browser (16 of 2,000 free credits used, period total $0,
no card, nothing on the trace page of call 1 at four looks) is the coordinator's statement. I did not see it, and it is
**not verified** here.

## A. Results and report

- executed, my own count from `results.jsonl` and `labels.json`: 16 sent, 16 different, in payload order, 16 raw answers, 16
  grades, each equal to its raw answer, no stop. Unsupported that got Failed: 0 of 3. Supported that got Failed: 1 of 13.
  Agreement 12 of 16; always Passed 13. Without the borderline two: 0 of 3, 1 of 11, 10 of 14, 11 of 14. All as in REPORT.md.
- executed: labels, payload, PLAN.md and the script are unchanged since `50127f5`, which came before call 1 (19.29 against
  19.31). The rule is applied as written: not useful. `compare.py` reproduces `comparison.txt`.
- executed: no redaction mark, no key-like text; the only long tokens are 16 evaluation ids and 16 run names.
- Disagreements, read against the raw events: I agree with all four readings. No label looks wrong. The
  report names the most arguable one and gives the evaluator its point on the supported one. Fair to both sides.
  - **One false detail** (executed): for ysoa_r1 the report says that in e9, e12 and e15 "only the default bucket changed".
    In e9 the view kind changed too and the columns were lost from the saved state. It is true of e12 and e15.
- The platform-source explanation for the missing result is marked read / guess in the report. I did not recheck the source.

## B. Texts

- Numbers in README match the report. <passage on internal drafts removed> The report link resolves; REPORT.md is still untracked, so it must be committed
  with the texts. English is simple. `docs/COMMITS.md` does not exist, so it could not be checked.
- No text left in README, `docs/teslim` or `src/ui` says that Future AGI's evaluators were never used. <passage on internal drafts removed>
- **An earlier failed trial is left out.** On 28 December the package's local evaluators were tried on 73 draft replies and not
  adopted (`runs/evals_trial/REPORT.md`). "One Future AGI evaluator tried" (README) is therefore false. <passage on internal drafts removed>
- **README says more than was seen**: "The answers did not show up on our trace pages". Only the page of call 1 was looked at.

<passage on internal drafts removed>

## Must fix, exact text

1. README.md, replace the start of the bullet, up to "supported by its own measurements.":
   > - **Future AGI evaluators tried, not used.** On 28 December we tried the local evaluators of its `agent-learning-kit` package, without a language model, on 73 draft replies. None met our bar: most flagged nearly every draft, right or wrong ([report](runs/evals_trial/REPORT.md)). On 29 December we asked its cloud evaluator `groundedness` (`turing_flash`) whether 16 of the agent's explanations were supported by its own measurements.
2. README.md, same bullet: "This is a small check of one evaluator with one model" becomes "This is a small check of one cloud evaluator with one
   model", and "The answers did not show up on our trace pages." becomes:
   > We looked at the trace page of the first answer; the answer did not show up there.
<passage on internal drafts removed>

5. REPORT.md, ysoa_r1: "In e9, e12 and e15 the done bucket stayed at 6 and only the default bucket changed, and the card then landed in To-Do." becomes:
   > In e12 and e15 the done bucket stayed at 6 and only the default bucket changed, and the card then landed in To-Do.
6. REPORT.md, Limits: "The usage after call 16 is not recorded here." becomes:
   > After call 16 the page showed 16 of 2,000 free credits used, a period total of $0 and no card (seen in the browser, 29 December).

   and "at three looks within minutes (`CALL_1.md`)" becomes "at four looks on 29 December".
7. CALL_1.md, last line "The other 15 were not sent." becomes:
   > When this was written the other 15 were not sent. They were sent later the same day: `REPORT.md`.

## Notes

- DURUM.md still says that the 15 calls wait for approval, and that the platform's evaluations are not used because they cost
  credits. Update it.
- <passage on internal drafts removed>

Leak tests: 19 passed, 1400 deselected (executed).

**KALDI**: the numbers and the report's conclusion hold; items 1 to 4 make public texts true, 5 to 7 correct the records.

---

# Round 5: corrections of round 4, 29 December 2026

- executed (`git diff`): items 1 to 7 are in place with the given text. In the public texts nothing else changed since round 4. Labels,
  payload, plan and script are unchanged since `50127f5`; `compare.py` still reproduces `comparison.txt`; form counts are right.
- executed: <passage on internal drafts removed> Both report links in README resolve locally.
  `runs/evals_cloud/REPORT.md` is still untracked: commit it with the texts, or the public link breaks.
- read: DURUM.md now agrees with the records. The 16 credits, $0 and the user's permission are the coordinator's
  statements; I did not see them.
- <passage on internal drafts removed>

Leak tests (executed): 19 passed, 1400 deselected.

**GEÇTİ**
