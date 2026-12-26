#!/bin/zsh
# Waits for the trace host (verified TLS, 3 good answers in a row, at most 20 minutes), then exports.
cd "${0:A:h}/../../.."; O=runs/stageB/main_scores; good=0
for i in {1..20}; do
  code=$(curl -sS -o /dev/null -m 10 -w "%{http_code} %{remote_ip}" https://api.futureagi.com/ 2>/dev/null)
  echo "$(date +%H:%M:%S) $code" >> $O/host_wait.log
  [[ $code == 302* ]] && good=$((good+1)) || good=0
  [ $good = 3 ] && break
  sleep 60
done
[ $good = 3 ] || { echo "host not back"; exit 1; }
.venv/bin/python scripts/push_scores.py export runs/stageB/main --out $O --truth src/scorer/heldout_truth.json > $O/export_rest.log 2>&1; echo "export exit $?"
