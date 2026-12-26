"""The unchanged runner with two limits of this round, set from outside:

* the gate opens at most 2 copies at the same time (3 in the code), because the world
  auditor uses the machine too. It changes the speed only, not what is measured.
* at most 130 HTTP requests to the model: the daily stop is lowered in this process.
* before every run the trace host must answer over verified TLS and not from a parking
  address of 25 December. If not, it is asked again every minute for up to 20 minutes, and
  the runs go on after 3 good answers in a row; otherwise the batch stops as for a full quota.
* a parking address is refused for every connection of this process, also inside a run.
* no run starts between 10:45 and 11:00 local time (the quota day ends at 11:00).

    PYTHONPATH=src .venv/bin/python runs/stageB/pilot3/pilot.py run --out ... (as `-m runner`)
"""
import json
import socket
import sys
import time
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


resolve = socket.getaddrinfo


def refuse_parked(host, *args, **kwargs):
    found = resolve(host, *args, **kwargs)
    if host == HOST and PARKED & {a[4][0] for a in found}:
        raise socket.gaierror(f"{HOST} resolves to a parking address")
    return found


socket.getaddrinfo = refuse_parked


def host_is_right():
    try:
        with requests.get(f"https://{HOST}/", timeout=10, allow_redirects=False) as answer:
            print(time.strftime("%H:%M:%S"), "trace host answers", answer.status_code,
                  "over verified TLS", flush=True)
        return True
    except (OSError, requests.RequestException) as error:
        print(time.strftime("%H:%M:%S"), "trace host:", type(error).__name__, flush=True)
        return False


def reserve_if_host_is_right(self, run, calls):
    if not host_is_right():
        good, end = 0, time.monotonic() + 20 * 60
        while good < 3:
            if time.monotonic() > end:
                raise quota.DailyLimit("not the quota: the trace host was wrong for 20 minutes")
            time.sleep(60)
            good = good + 1 if host_is_right() else 0
    if "10:45" <= time.strftime("%H:%M") < "11:00":
        raise quota.DailyLimit("not the quota: too close to the end of the quota day")
    reserve(self, run, calls)


quota.QuotaLedger.reserve = reserve_if_host_is_right
if not START.exists():
    ledger = quota.QuotaLedger(LEDGER)
    START.write_text(json.dumps({"used_before_the_round": ledger.used_today()}) + "\n")
quota.DAILY_STOP = min(quota.DAILY_STOP,
                       json.loads(START.read_text())["used_before_the_round"] + ROUND + 1)
print(f"round limit: {ROUND} requests, daily count must stay below {quota.DAILY_STOP}", flush=True)
sys.exit(main())
