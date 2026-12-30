"""Plays agents of ours.py through the kit, in a COPY of alk_env. usage: go.py COPY OUT SEED0 MODE..."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
copy, out, seed0, *modes = sys.argv[1:]
sys.path[:0] = [copy + "/alk_env", copy + "/src"]
import run
from connect import ProcessAgent
import os
os.environ["AUDIT_AGENTS"] = copy + "/alk_env/agents"
here, out = Path(__file__).resolve().parent, Path(out).resolve()
kit = run.Kit()
def one(job):
    n, m = job
    lines = []
    folder = out / m; folder.mkdir(parents=True)
    try:
        r = run.play_round(kit, m, lambda: ProcessAgent([sys.executable, "-B", str(here / "ours.py"), m], ["AUDIT_AGENTS"]), folder, 1, int(seed0) + n, lines.append)
        (folder / "round.json").write_text(json.dumps(r, indent=1))
    except Exception as e:
        lines.append(f"{m}: HARNESS {type(e).__name__}: {e}")
    print("\n".join(lines), flush=True)
with ThreadPoolExecutor(2) as pool:
    list(pool.map(one, enumerate(modes)))
