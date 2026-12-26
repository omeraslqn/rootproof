cd /Users/user/devpost; O=runs/stageB/audit_kollar/re4; PY=.venv/bin/python; export PYTHONPATH=src:tests
$PY -m pytest -q -p no:cacheprovider tests/test_toolbox.py tests/test_failed_measurements.py > $O/tests_b.txt 2>&1 &
$PY -m pytest -q -p no:cacheprovider tests/test_evidence.py tests/test_requests.py tests/test_arms_llm.py tests/test_arm_k1.py tests/test_core.py tests/test_runner.py > $O/tests_a.txt 2>&1 &
wait
$PY $O/k1_check.py > $O/k1_check.txt 2>&1
for n in attack_gate attack_gate2 attack_gate3; do $PY $O/$n.py $O > $O/$n.txt 2>&1; done
echo done > $O/done
