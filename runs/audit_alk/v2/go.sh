#!/bin/sh
# go.sh COPY OUTNAME SEED0 MODE...   network blocked except localhost, .env unreadable
R=/Users/user/devpost; C=$1; O=$2; shift 2
HOME=$(mktemp -d) PYTHONDONTWRITEBYTECODE=1 sandbox-exec -D ENV_FILE=$R/.env -f $R/alk_env/local_only.sb $R/build/evals_trial/env/bin/python $R/runs/audit_alk/v2/go.py $C $R/runs/audit_alk/v2/$O "$@"
