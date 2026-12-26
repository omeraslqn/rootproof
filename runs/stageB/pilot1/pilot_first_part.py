"""The unchanged runner with two limits of this round, set from outside:

* the gate opens at most 2 copies at the same time (3 in the code), because the world
  auditor uses the machine too. It changes the speed only, not what is measured.
* at most 130 HTTP requests to the model: the daily stop is lowered in this process.
* before every run the trace host must answer over verified TLS and must not be one of the
  parking addresses of 25 December; otherwise the batch stops as it does for a full quota.

    PYTHONPATH=src .venv/bin/python runs/stageB/pilot1/pilot.py run --out ... (as `-m runner`)
"""
import json
import socket
import sys
from pathlib import Path

import requests

import gate
import runner.quota as quota
from runner.__main__ import LEDGER, main

ROUND, COPIES = 130, 2
START = Path(__file__).with_name("quota_start.json")

real = gate.CodeGate.__init__


def fewer_copies(self, lab, record=None, workers=COPIES):
    real(self, lab, record, workers=min(workers, COPIES))


gate.CodeGate.__init__ = fewer_copies
HOST, PARKED = "api.futureagi.com", {"104.219.250.37", "203.161.32.252"}
reserve = quota.QuotaLedger.reserve


def reserve_if_host_is_right(self, run, calls):
    try:
        found = {a[4][0] for a in socket.getaddrinfo(HOST, 443, socket.AF_INET)}
        answer = requests.get(f"https://{HOST}/", timeout=10, allow_redirects=False).status_code
    except (OSError, requests.RequestException) as error:
        raise quota.DailyLimit(f"trace host: {type(error).__name__}") from error
    print(f"trace host {sorted(found)} answers {answer} over verified TLS", flush=True)
    if found & PARKED:
        raise quota.DailyLimit(f"trace host is parked: {sorted(found)}")
    reserve(self, run, calls)


quota.QuotaLedger.reserve = reserve_if_host_is_right
if not START.exists():
    ledger = quota.QuotaLedger(LEDGER)
    START.write_text(json.dumps({"used_before_the_round": ledger.used_today()}) + "\n")
quota.DAILY_STOP = min(quota.DAILY_STOP,
                       json.loads(START.read_text())["used_before_the_round"] + ROUND + 1)
print(f"round limit: {ROUND} requests, daily count must stay below {quota.DAILY_STOP}", flush=True)
sys.exit(main())
