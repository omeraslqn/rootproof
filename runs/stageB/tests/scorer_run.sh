#!/bin/zsh
# Scorer tests in two parallel parts. No model and no application is started.
cd "${0:A:h}/../../.."
export PYTHONPATH=src:tests
stamp=$(date -u +%Y%m%dT%H%M%SZ)
part() { .venv/bin/python -m pytest -q ${@:2} > runs/stageB/tests/scorer_$1_$stamp.txt 2>&1; echo "$1 $stamp: $(tail -1 runs/stageB/tests/scorer_$1_$stamp.txt)"; }
part a tests/test_scorer.py &
part b tests/test_scorer_protocol.py &
wait
