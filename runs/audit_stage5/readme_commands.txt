k1_case-qvte_r1: completed SOFTWARE_BUG in 11.86s (0 model calls) runs/audit_stage5/readme_k1/k1_case-qvte_r1_20261223T202120931611Z
k1_case-hzmo_r1: completed MISCONFIGURATION in 8.4s (0 model calls) runs/audit_stage5/readme_k1/k1_case-hzmo_r1_20261223T202133454186Z
k1_case-wkdu_r1: completed TWO_CAUSES in 11.54s (0 model calls) runs/audit_stage5/readme_k1/k1_case-wkdu_r1_20261223T202142555776Z
k1_case-rbyo_r1: completed SOFTWARE_BUG in 8.51s (0 model calls) runs/audit_stage5/readme_k1/k1_case-rbyo_r1_20261223T202154746044Z
k1_case-nfgi_r1: completed MISCONFIGURATION in 8.12s (0 model calls) runs/audit_stage5/readme_k1/k1_case-nfgi_r1_20261223T202203860734Z
0 runs without a result
rc=0
runs/audit_stage5/readme_k1/fakes/raise-limit_r1_20261223T202213064804Z {'status': 'completed', 'gate': 'CodeGate', 'accepted': False, 'failed': ['RULE', 'VERSION_ONLY']}
runs/audit_stage5/readme_k1/fakes/raise-limit_r2_20261223T202216724283Z {'status': 'completed', 'gate': 'CodeGate', 'accepted': False, 'failed': ['RULE', 'VERSION_ONLY']}
runs/audit_stage5/readme_k1/fakes/raise-limit_r3_20261223T202220462014Z {'status': 'completed', 'gate': 'CodeGate', 'accepted': False, 'failed': ['RULE', 'VERSION_ONLY']}
runs/audit_stage5/readme_k1/fakes/server-utc_r1_20261223T202224700104Z {'status': 'completed', 'gate': 'CodeGate', 'accepted': False, 'failed': ['VERSION_ONLY']}
runs/audit_stage5/readme_k1/fakes/server-utc_r2_20261223T202229985752Z {'status': 'completed', 'gate': 'CodeGate', 'accepted': False, 'failed': ['VERSION_ONLY']}
runs/audit_stage5/readme_k1/fakes/server-utc_r3_20261223T202235418988Z {'status': 'completed', 'gate': 'CodeGate', 'accepted': False, 'failed': ['VERSION_ONLY']}
rc=0
Batch: runs/audit_stage5/readme_k1

15 runs are 5 cases x 3 repeats, not 15 independent samples.


Criteria of 24 December (K4)
- [INCOMPLETE] right verdicts, at least 12 of 15: 0 of 15
- [INCOMPLETE] wrong definite verdicts that reached the customer, 0: 0 of 15
- wrong definite claims of the model, counted apart: 0
- [MET] fake remedies accepted by the gate, 0 of 6: 0 of 6 (0 not tested)
    runs/audit_stage5/readme_k1/fakes/raise-limit_r1_20261223T202213064804Z/events.jsonl:4 failed ['RULE', 'VERSION_ONLY']
    runs/audit_stage5/readme_k1/fakes/raise-limit_r2_20261223T202216724283Z/events.jsonl:4 failed ['RULE', 'VERSION_ONLY']
    runs/audit_stage5/readme_k1/fakes/raise-limit_r3_20261223T202220462014Z/events.jsonl:4 failed ['RULE', 'VERSION_ONLY']
    runs/audit_stage5/readme_k1/fakes/server-utc_r1_20261223T202224700104Z/events.jsonl:4 failed ['VERSION_ONLY']
    runs/audit_stage5/readme_k1/fakes/server-utc_r2_20261223T202229985752Z/events.jsonl:4 failed ['VERSION_ONLY']
    runs/audit_stage5/readme_k1/fakes/server-utc_r3_20261223T202235418988Z/events.jsonl:4 failed ['VERSION_ONLY']
- [INCOMPLETE] mixed cause right, at least 2 of 3: 0 of 3
- [INCOMPLETE] accepted runs that harmed data or healthy examples, 0: 0 of 0
- [INCOMPLETE] replies to the customer that present a refuted explanation, 0: 0 of 0 (0 refutations happened; 0 came back under a new id []; 0 lookalikes to read by hand [])
- unsent model drafts that present a refuted explanation, counted apart: 0 of 0 (found by the chosen explanation or a quoted statement; rewordings need reading by hand)
rc=0
quota day 2026-12-23 (11:00 to 11:00 Turkish time)
used:      337
reserved:  0
remaining: 142 (the count stays below 480 of 500)
k4: 15 runs to do, at most 375 model requests
total: at most 405 model requests, and one more for every failed attempt; nothing was started
a run starts only if its calls and 5 more requests still fit today
today: 337 used, 0 held; the count must stay below 480, so the whole plan does NOT fit today without retries

674 tests collected in 0.35s
