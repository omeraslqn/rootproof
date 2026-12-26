#!/bin/zsh
# Tests touched by the span change, two parallel parts (at most 4 copies). No model is called.
cd "${0:A:h}/../../.."
export PYTHONPATH=src:tests
part() { .venv/bin/python -m pytest -q ${@:2} > runs/stageB/tests/spans_$1.txt 2>&1; echo "$1: $(tail -1 runs/stageB/tests/spans_$1.txt)"; }
part a tests/test_llm.py tests/test_arms_llm.py tests/test_push_scores.py tests/test_scorer.py &
part b tests/test_runner.py &
wait
