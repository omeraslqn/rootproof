#!/bin/zsh
# Replays, tests, attacks and the K1 check for the triage fixes, at most 4 copies at a time. No model.
cd "${0:A:h}/../../.."
T=runs/stageB/triage
for p in pilot1 pilot2; do PYTHONPATH=src .venv/bin/python $T/$p/replay.py > $T/$p/replay.log 2>&1 & done; wait
for p in pilot1 pilot2; do .venv/bin/python $T/compare.py $p > $T/$p/compare.txt 2>&1; done
runs/stageB/tests/run_triage.sh
export PYTHONPATH=src:tests
.venv/bin/python runs/stageB/audit_kollar/attack_ledger.py > $T/attacks/attack_ledger.txt 2>&1
.venv/bin/python runs/stageB/audit_kollar/re2/attack2.py > $T/attacks/attack2.txt 2>&1
.venv/bin/python $T/attacks/attack_gate.py > $T/attacks/attack_gate.txt 2>&1; echo "attack_gate exit $?"
.venv/bin/python $T/attacks/k1_check.py > $T/attacks/k1_check6.txt 2>&1; echo "k1 exit $?"
date
