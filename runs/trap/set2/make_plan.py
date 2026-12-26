"""Writes plan.json: 12 random setups (fixed seed), after the installation was last changed."""
import json, random
from pathlib import Path
WORDS = "order print call check paint move clean count draft sort poster table report cable garden budget ticket photo".split()
r, plan = random.Random(2), []
for _ in range(12):
    limit = r.randint(1, 5)
    names = set()
    size = r.randint(2 * limit + 1, 16)
    while len(names) < size:
        names.add(" ".join(r.sample(WORDS, r.randint(1, 4))))
    names = sorted(names); r.shuffle(names)
    plan.append({"about": "random", "setup": {"cause": r.choice(["bug", "setting"]), "limit": limit, "tasks": names}})
Path(__file__).with_name("plan.json").write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
