import sys
sys.path[:0] = [sys.argv[1] + "/src"]
from pathlib import Path
from trap import read_setup, run
for i, (c, l, n) in enumerate((("bug", 2, 11), ("setting", 2, 11), ("bug", 4, 12), ("setting", 1, 5), ("setting", 5, 16))):
    r = run(read_setup({"cause": c, "limit": l, "tasks": [f"Job {chr(97 + j)}" for j in range(n)]}), Path(sys.argv[2]) / str(i), lambda s: None)
    print(c, l, n, "->", r["outcome"], r["verdict"], flush=True)
