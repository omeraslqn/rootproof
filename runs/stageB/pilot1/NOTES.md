# Stage B, first live pilot: NOT STARTED (25 Dec 2026)

No model call was made and no run exists. Requests used by this round: 0 of 130
(ledger: 2 used today before it, 2 after it).

## Why
- ÇALIŞTIRILDI: the preflight could not reach the trace API (`preflight.txt`: SSLError).
  `curl` fails in the same way, so it is not our code.
- ÇALIŞTIRILDI (`trace_host.txt`, and queries at 22:52-22:53 local): whois gives the
  registration of `futureagi.com` an expiry of 2026-12-25 18:01 UTC (21:01 local), and a
  registry update at 18:09 UTC. `api.futureagi.com` then resolved to 104.219.250.37 and
  203.161.32.252, answered by name servers under `parity.domains`; neither completed TLS.
  One query in between gave 34.54.117.255, which answered HTTPS 302 with a valid certificate.
- TAHMİN: the domain expired and the registrar parked it. Only its owner can renew it.

The round needs every trace confirmed by API, which is impossible now. The exporter would
also send the keys to whatever the name points to. TLS fails there today, but a parking host
could get a valid certificate later. The name was not pinned to the old address and
certificate checks were not turned off.

## Preflight without model calls (ÇALIŞTIRILDI)
- `preflight.txt`: three keys present, target `cloud`, 5 tools, no leak in the k4 and k3b
  prompts, five old worlds seeded, no leak in their cases.
- `plan.txt`: k4 at most 125 calls, k3b at most 30, 155 together. That is above the cap of
  130, so the cap has to be enforced.
- No source file was changed. Not tested: the model API with the key, and the two limits below.

## Ready to start
`pilot.py` is the unchanged runner with two limits set from outside: at most 2 gate copies
(the CLI has 3 fixed in `src/runner/__main__.py:89`) and a daily stop 130 requests above
the count in `quota_start.json`. On another quota day, delete `quota_start.json` first.
Cheap first command, no quota: `PYTHONPATH=src .venv/bin/python runs/stageB/pilot1/preflight.py`;
go on only if the trace API line shows an HTTP status instead of an error. Then:

    PYTHONPATH=src .venv/bin/python runs/stageB/pilot1/pilot.py run --out runs/stageB/pilot1/batch \
      --arms k3b k4 --cases case-qvte case-hzmo case-wkdu case-rbyo case-nfgi --repeats 1 --router off

## Decision for the coordinator
1. Wait until the domain is back (costs nothing; the pilot is late).
2. Run now with `--no-trace-server`: arm data and C's bodies can be judged, but the spans stay
   in local files, are not Future AGI traces, and cannot serve as "found by a trace" evidence.
   The runner has no command that uploads them later.
Any other process that uses the cloud keys should also wait.
