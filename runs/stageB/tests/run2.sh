#!/bin/zsh
# Affected tests in two parallel parts. No model is called.
cd "${0:A:h}/../../.."
export PYTHONPATH=src:tests
stamp=$(date -u +%Y%m%dT%H%M%SZ)
part() { .venv/bin/python -m pytest -q ${@:2} > runs/stageB/tests/$1_$stamp.txt 2>&1; echo "$1: $(tail -1 runs/stageB/tests/$1_$stamp.txt)"; }
part a tests/test_evidence.py tests/test_requests.py tests/test_arms_llm.py tests/test_arm_k1.py tests/test_core.py tests/test_llm.py tests/test_runner.py &
part b tests/test_toolbox.py tests/test_failed_measurements.py tests/test_reply.py &
wait
