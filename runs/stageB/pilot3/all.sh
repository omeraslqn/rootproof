#!/bin/zsh
# Waits for the new quota day (11:00), then pilot 3, then the full test suite, one after the other.
cd "${0:A:h}/../../.."; P=runs/stageB/pilot3
while [ "$(date +%H%M)" -lt 1101 ]; do sleep 5; done
git rev-parse HEAD > $P/commit.txt; git status --short src tests scripts >> $P/commit.txt
PYTHONPATH=src .venv/bin/python $P/preflight.py > $P/preflight.txt 2>&1
grep -q "unknown trace: 404 None" $P/preflight.txt || { echo "preflight failed" >> $P/exit_codes.txt; exit 1; }
PYTHONPATH=src .venv/bin/python $P/pilot.py plan --out $P/batch --arms k3b k4 --cases case-qvte case-hzmo case-wkdu case-rbyo case-nfgi --repeats 1 --router off > $P/plan.txt 2>&1
$P/round.sh; echo "round.sh exit $?" >> $P/exit_codes.txt
runs/stageB/tests/full_run.sh
echo "everything ended"
