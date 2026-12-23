#!/bin/zsh
# Second pilot, not part of the 60 runs and not scored. Worlds, arms and order as in
# docs/pilot.md. One schema probe first; any failure or quota stop ends the script.
# At most 53 model calls. Run it again to continue; finished runs are skipped.
set -e
cd "${0:A:h}/../.."
export PYTHONPATH=src
OUT=runs/pilot2
if [[ ! -e $OUT/schema_ok ]]; then
  .venv/bin/python -m runner probe --out $OUT
  touch $OUT/schema_ok
fi
.venv/bin/python -m runner run --out $OUT --arms k2 k3 k4 --cases case-hzmo --repeats 1 --no-trace-server
.venv/bin/python -m runner run --out $OUT --arms k4 --cases case-wkdu --repeats 1 --no-trace-server
