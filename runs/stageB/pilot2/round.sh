#!/bin/zsh
# The second pilot, steps 2 to 4 of docs/IKINCI_PILOT_IZ_YORDAMI.md. Results go to files only;
# the one who runs this sees exit codes and request counts, no verdict and no score.
cd "${0:A:h}/../../.."; P=runs/stageB/pilot2; export PYTHONPATH=src
say() { echo "$(date +%H:%M:%S) $*" | tee -a $P/exit_codes.txt; }
.venv/bin/python $P/pilot.py run --out $P/batch --arms k3b k4 --cases case-qvte case-hzmo case-wkdu case-rbyo case-nfgi --repeats 1 --router off > $P/pilot.log 2>&1 &
run=$!
while kill -0 $run 2>/dev/null; do ps -axo ppid=,command= | grep "vikunja-v.* web$" | grep -vc "^ *1 "; sleep 0.5; done | sort -n | uniq -c > $P/copies_seen.txt
wait $run; code=$?; say "run exit $code"; [ $code = 0 ] || exit $code
.venv/bin/python $P/pilot.py traces --out $P/batch > $P/traces.log 2>&1; code=$?; say "traces exit $code"; [ $code = 0 ] || exit $code
.venv/bin/python scripts/push_scores.py push $P/batch --out $P/scores > $P/scores/push.log 2>&1; code=$?; say "push exit $code"; [ $code = 0 ] || exit $code
.venv/bin/python scripts/push_scores.py export $P/batch --out $P/scores > $P/scores/export.log 2>&1; say "export exit $?"
