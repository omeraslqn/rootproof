# Stage B, first live pilot: 10 of 10 runs finished (26 Dec 2026)

Five old worlds, arms k3b (C) and k4 (U), 1 repeat, router off, commit b9e11ed, no source change.
Numbers: `facts.txt` (made by `facts.py` from `batch/`). ÇALIŞTIRILDI unless marked otherwise.
Verdicts on old worlds are named here only as facts, not as evidence for a claim.

| world | C verdict | C requests / tokens | U verdict | U requests / tokens |
|---|---|---|---|---|
| case-qvte | SOFTWARE_BUG | 1 / 16,801 | NOT_PROVEN | 12 / 316,168 |
| case-hzmo | NOT_PROVEN | 2 / 27,666 | MISCONFIGURATION | 15 / 348,777 |
| case-wkdu | NOT_PROVEN | 3 / 54,171 | TWO_CAUSES | 12 / 400,212 |
| case-rbyo | SOFTWARE_BUG | 1 / 12,550 | SOFTWARE_BUG | 9 / 152,754 |
| case-nfgi | MISCONFIGURATION | 1 / 12,497 | MISCONFIGURATION | 5 / 92,237 |
| sum | | 8 / 123,685 | | 53 / 1,310,148 |

- Requests a run: C 1.6 (protocol: 4), U 10.6 (protocol: 15.1). Round: 61 of 130. Ledger 63 used, 416 left.
- Infrastructure errors that ended a run: 0. Gemini answered HTTP 503 three times (k4 hzmo twice,
  k4 rbyo once); the retries worked. No quota error. No run reached its call cap.
- Traces: 10/10 confirmed on the cloud by API with every span; k4 qvte only at the second check
  (the first failed on TLS). No trace was lost.
- Seed data unchanged 10/10, leaks 0/10.
- Copies at once: at most 2 (`copies_seen*.txt`, sampled every 0.5 s).
- POST/PUT actions in C's proposals with a filled body: 4/4 in the proposals the gate judged, 5/5
  with the malformed one. "Filled" is not "complete": the first body in wkdu left out fields, and
  the gate rejected it (DATA, project.position), besides GOAL and SYMPTOM_AFTER. The ruling is
  the arm auditor's.
- Malformed proposals: C 1 (wkdu, a hypothesis without `statement`; given back, then repaired),
  U 0. U had 9 experiment requests turned back or not evaluable, mostly missing or
  misplaced fields (`facts.txt`).

## Course of the round
- 25 Dec: not started, `futureagi.com` had expired (`trace_host.txt`, `preflight_20261225.txt`).
- 26 Dec 08:52: two runs, then TLS to the trace host failed and the batch stopped
  (`pilot_first_part.log`, script `pilot_first_part.py`).
- 08:59: resumed with the new waiting rule. This Mac's resolver kept returning parking addresses
  in turn with the right one; no run started, nothing was sent; stopped after 20 minutes
  (`pilot_waited_0859.log`, `trace_host_resume.txt`).
- 09:19: the coordinator reported that, with the user's approval, this Mac's Wi-Fi DNS was set to
  1.1.1.1 and 8.8.8.8. I did not make this change. It stays until somebody sets it back.
- 09:20-09:29: the other eight runs, without interruption (`pilot.log`, `traces.log`).
- The logs say "quota" for these stops because the check uses the runner's quota stop. No quota was hit.
- `pilot.py` is the unchanged runner with outside limits: 2 gate copies, 130 requests, the trace
  host check, a refusal of the two known parking addresses. TLS checking stayed on, no address was pinned.

## The U defect candidate (k4 case-qvte), from the records only
What happened (OKUNDU, `batch/k4_case-qvte*/events.jsonl`):
1. Complaint: the column is empty but says that the limit is exceeded. The model's check (e3):
   count = 0 and limit > 0 in one GET. That describes any empty column with a limit.
2. e5, the upgrade: the same GET gives the same numbers (count 0, limit 2) as before, so the check
   says "present". For k3b the gate accepted this upgrade.
3. e6, limit set to 0: the check says "absent", because it tests the very field that was changed.
4. From then on the code counts the check as valid, and e5 makes the right hypothesis REFUTED and
   the wrong one SUPPORTED. The gate rejected the wrong verdict (RULE, VERSION_ONLY, FACTS).

Answer: **both, and the first mistake is the model's.**
- Model: the prompt says to check the result the customer cares about, that steps may change state,
  and that the check must turn false once the problem is solved. After e3 and e5 `check_note` warned that
  the check "may be unable to notice a cure". The model kept it.
- Tool, contributing: a check counts as proven once it has said "present" on the untouched copy and
  "absent" in any experiment. An action that changes the field the check reads satisfies this
  by itself. Then the warning disappears and the wrong check refutes the right hypothesis.
- Prompt, contributing (TAHMİN): the case shows only the page's GET, which never shows the failure,
  and nothing says that a refused write has to be tried in the check.
- Not a single slip: in k4 case-hzmo the check was also only limit = 2 and count = 2. There it ended
  in an accepted verdict.

Nothing was fixed. Whether to change the rule or the prompt is the coordinator's decision; after a
change the protocol asks for a second pilot. This defect was found in the
local records, so it must not be presented as found by a trace or by a score. (An earlier version of
this file said the opposite; corrected on 26 Dec.) The same steps can be seen in the trace
99e8e4035098483e83757ef62bfc7c03. Our scores on the ten traces: `scores/README.md`.
