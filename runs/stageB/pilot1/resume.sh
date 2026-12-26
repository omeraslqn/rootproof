#!/bin/zsh
# The rest of the round; finished runs are skipped.
cd "${0:A:h}/../../.."; P=runs/stageB/pilot1; export PYTHONPATH=src
.venv/bin/python $P/pilot.py run --out $P/batch --arms k3b k4 --cases case-qvte case-hzmo case-wkdu case-rbyo case-nfgi --repeats 1 --router off > $P/pilot.log 2>&1 &
run=$!
while kill -0 $run 2>/dev/null; do ps -axo ppid=,command= | grep "vikunja-v.* web$" | grep -vc "^ *1 "; sleep 0.5; done | sort -n | uniq -c > $P/copies_seen.txt
wait $run; echo "exit $?" >> $P/pilot.log
