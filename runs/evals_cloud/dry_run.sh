#!/bin/sh
# Dry run with the network blocked and .env unreadable.
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd)
exec env -i PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  sandbox-exec -D ENV_FILE="$root/.env" -f "$root/runs/evals_trial/offline.sb" \
  "$root/build/evals_trial/env/bin/python" "$here/cloud_eval.py"
