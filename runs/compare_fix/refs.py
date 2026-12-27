"""The ids that `seed` returns for each fixed world. One copy at a time."""
import json, sys
sys.path[:0] = ["src"]
from core.record import to_json
from runner.__main__ import all_worlds
from toolbox.lab import SeededLab
from worlds.heldout import ALL
out = {}
for name, world in {**all_worlds(), **ALL}.items():
    for attempt in range(4):
        try:
            with SeededLab(world) as lab:
                out[name] = to_json(dict(lab.refs))
            break
        except Exception as error:
            print(name, type(error).__name__, flush=True)
json.dump(out, open("runs/compare_fix/refs.json", "x"), indent=1)
print(len(out), "worlds")
