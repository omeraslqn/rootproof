# Our own scores on the ten traces of the first pilot (26 Dec 2026)

Made by `scripts/push_scores.py`. Annotation Scores with source `api`: our code computed them from
`../batch/`; Future AGI only stores them. No hosted evaluation, no judge model, no credit used by us
(the account page was not checked). Reporting only.

- `definitions.json`: the measures, written before the scores of this file set were computed.
  **They were not written blind:** the runs and their verdicts were known (`../NOTES.md`).
- `definitions_1.json`, `scores_1.json`: first version. `evidence_complete` compared the log lines
  with model calls, but the log has one line per HTTP request, so two runs with a repeated request
  (k4 hzmo, k4 rbyo) got "no". The code was corrected after seeing this; the words did not change.
  Nothing of this version was stored on the server (HTTP 404).
- `definitions_2.json`, `scores_2.json`: same values as the final ones; only the read-back request was wrong.
- `scores.json`: final values with the raw record of each. `read_back/`: what the server returned.
- `traces/`: the ten traces as JSON, saved before any score was added. The cloud deletes traces after 14 days.
- `http.jsonl`: every request and answer. Keys, names and e-mail addresses are removed.
- **Changed after saving (26 Dec):** in `http.jsonl`, `read_back/` and `traces/` the identifiers of the
  platform account (annotator, organization, project, queue, queue item) were replaced with neutral
  text such as `[annotator]`, by `mask_ids.py`, which checked that nothing else changed. The script now
  does this on saving. The commit bf2772c still holds the original values.
  It is not the only one with an account identifier: another cloud project id stood in
  `runs/stage0/smoke_trace_20261224T140154Z.json` in 37 commits before it was masked there too
  (`runs/stage0/mask_ids.py`).
- Version 1 of the measures. Its text for `evidence_complete` says "model calls" while the code counts
  HTTP requests; the same text stands in the label on the platform. The measure that matters is the
  request, because a missing failed attempt would be missing evidence too; version 2 says so.
  Version 2 also ignores proposals sent after the allowance was used up. It gives the same 50 values
  (`../scores_v2/`), so nothing was sent again. `define` and `score` refuse this folder now.

The case-qvte defect was found in the local records, not by a trace or by these scores.

Created on the platform: five labels `rootproof_*`, 50 scores. The server put
them into the default annotation queue of the project; whether it created that queue now was not checked.
