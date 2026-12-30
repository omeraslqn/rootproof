#!/bin/sh
# From a fresh clone to a working environment, in one command:
#
#     sh scripts/setup_judge.sh
#
# It follows the setup steps of README.md and alk_env/README.md with the same versions and checksums.
# Everything goes into .venv/, build/ and vendor/, which are not in git; `uv` keeps its downloads and,
# if needed, Python 3.12 in its usual folders. No sudo, no system setting, no key. Safe to run twice.
set -eu
cd "$(dirname "$0")/.."

stop() { echo "Setup stopped: $*" >&2; exit 1; }

# --- what this computer must have ---------------------------------------------------------
[ "$(uname -s) $(uname -m)" = "Darwin arm64" ] ||
  stop "this needs an Apple silicon Mac (found: $(uname -s) $(uname -m)). Without one, use the GitHub path in alk_env/README.md."
xcode-select -p >/dev/null 2>&1 && /usr/bin/clang --version >/dev/null 2>&1 ||
  stop "the Xcode command line tools are missing. Install them with: xcode-select --install"
git rev-parse HEAD >/dev/null 2>&1 ||
  stop "this folder is not a git clone. Every run records its commit, so use git clone, not the ZIP download."

# --- uv: yours, or the version we used -----------------------------------------------------
if ! uv=$(command -v uv); then
  version=0.13.10
  sum=e419bf07533bdbf48795fc793601c834dd79db57a8c49ce8e25cfe3a8639958d
  name=uv-aarch64-apple-darwin
  uv=$PWD/build/uv-$version/$name/uv
  if [ ! -x "$uv" ]; then
    echo "== uv was not found; fetching $version into build/"
    mkdir -p "build/uv-$version"
    archive=build/uv-$version/$name.tar.gz
    curl -fsSL --retry 3 -o "$archive" "https://github.com/astral-sh/uv/releases/download/$version/$name.tar.gz" ||
      stop "uv could not be downloaded. Check the connection and run this again."
    echo "$sum  $archive" | shasum -a 256 -c - >/dev/null ||
      stop "$archive is not the expected file. Delete it and run this again."
    rm -rf "build/uv-$version/new" && mkdir "build/uv-$version/new" &&
      tar -xzf "$archive" -C "build/uv-$version/new" &&
      mv "build/uv-$version/new/$name" "build/uv-$version/$name" || # whole, or not there at all
      stop "$archive could not be unpacked. Delete build/uv-$version and run this again."
  fi
fi

# --- two virtual environments: the product, and the Agent Learning Kit --------------------
packages() { # folder, list of versions
  echo "== Python packages of $2 into $1 (several minutes the first time on a slow line)"
  [ -x "$1/bin/python" ] || "$uv" venv --quiet --python 3.12 "$1" ||
    stop "$1 could not be made. If the folder exists but is damaged, delete it and run this again."
  "$1/bin/python" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' ||
    stop "$1 does not hold a working Python 3.12. Delete it and run this again."
  "$uv" pip install --python "$1/bin/python" -r "$2" ||
    stop "the packages of $2 could not be installed. Check the connection and run this again."
}
packages .venv runs/stage0/pip_freeze.txt
packages build/evals_trial/env alk_env/requirements.txt

# --- the application under test ------------------------------------------------------------
echo "== Vikunja 2.3.0 and 2.4.0 into vendor/ (90 MB the first time)"
sh scripts/get_vikunja.sh || stop "Vikunja could not be fetched; the reason is above."

# --- does it run here? ---------------------------------------------------------------------
echo "== Starting both versions once, with the fixed clock"
PYTHONPATH=src .venv/bin/python - <<'END' || stop "the check above failed, so the environment would not work on this Mac."
import sys
from vikunja_env.env import VERSIONS, start

for version in VERSIONS:
    with start(version, clock_start=1_700_000_000) as copy:  # 14 November 2023
        created = copy.register("setup", "only-for-this-check")["created"]
    if not created.startswith("2023-11-14"):
        sys.exit(f"Vikunja {version} runs, but the fixed clock does not work: it says {created}.")
    print(f"Vikunja {version}: runs, and the fixed clock works")
END

echo "
Ready. Now try:
  build/evals_trial/env/bin/python alk_env/run.py --agent good"
