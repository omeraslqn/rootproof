#!/bin/sh
# Repeat the trial: no network, .env unreadable, empty environment, own home folder.
# usage: run.sh smoke | run.sh tuning | run.sh reported
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
work="$root/build/evals_trial"
mkdir -p "$work/home"
cd "$work/home"
exec env -i PATH=/usr/bin:/bin HOME="$work/home" TMPDIR="$work/home" PYTHONDONTWRITEBYTECODE=1 \
  AGENT_LEARNING_TELEMETRY=off LITELLM_MODE=PRODUCTION PYTHON_DOTENV_DISABLED=1 LITELLM_LOCAL_MODEL_COST_MAP=True \
  sandbox-exec -D ENV_FILE="$root/.env" -f "$here/offline.sb" \
  "$work/env/bin/python" "$here/trial.py" "$1"
