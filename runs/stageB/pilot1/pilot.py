"""The unchanged runner with two limits of this round, set from outside:

* the gate opens at most 2 copies at the same time (3 in the code), because the world
  auditor uses the machine too. It changes the speed only, not what is measured.
* at most 130 HTTP requests to the model: the daily stop is lowered in this process.

    PYTHONPATH=src .venv/bin/python runs/stageB/pilot1/pilot.py run --out ... (as `-m runner`)
"""
import json
import sys
from pathlib import Path

import gate
import runner.quota as quota
from runner.__main__ import LEDGER, main

ROUND, COPIES = 130, 2
START = Path(__file__).with_name("quota_start.json")

real = gate.CodeGate.__init__


def fewer_copies(self, lab, record=None, workers=COPIES):
    real(self, lab, record, workers=min(workers, COPIES))


gate.CodeGate.__init__ = fewer_copies
if not START.exists():
    ledger = quota.QuotaLedger(LEDGER)
    START.write_text(json.dumps({"used_before_the_round": ledger.used_today()}) + "\n")
quota.DAILY_STOP = min(quota.DAILY_STOP,
                       json.loads(START.read_text())["used_before_the_round"] + ROUND + 1)
print(f"round limit: {ROUND} requests, daily count must stay below {quota.DAILY_STOP}", flush=True)
sys.exit(main())
