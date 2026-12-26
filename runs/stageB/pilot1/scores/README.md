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

The case-qvte defect was found in the local records, not by a trace or by these scores.

Created on the platform: five labels `rootproof_*`, 50 scores. The server put
them into the default annotation queue of the project; whether it created that queue now was not checked.
