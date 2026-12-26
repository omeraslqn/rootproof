"""Which limits does a saved-filter board of 2.3.0 refuse, by number of tasks and columns?
One copy at a time. A refused move changes nothing; an accepted one is undone."""
import json
from trap import read_setup
from trap.world import make_world
from vikunja_env import start
from worlds import limit_worlds as w
for n, extra in ((5, 0), (9, 0), (16, 0), (9, 1), (9, 3)):
    world = make_world(read_setup({"cause": "bug", "limit": 1, "tasks": [f"task {i}" for i in range(n)]}))
    with start("2.3.0", config=dict(world.config), clock_start=world.clock_start) as app:
        refs = world.seed(app)
        for i in range(extra):
            w.call(app, "PUT", refs["board"] + "/buckets", {"title": f"More {i}"})
        first = w.read_board(app, refs)
        got = {}
        for limit in range(1, 12):
            w._set_limit(app, refs["board"], refs["column"], limit)
            card = refs["cards"][0]
            got[limit] = w._move(app, refs["board"], refs["column"], card).status
            if got[limit] == 200:
                w._place(app, refs["board"], next(c["id"] for c in first if c["title"] == "To-Do"), card)
        print(json.dumps({"tasks": n, "extra columns": extra, "shown": {c["title"]: [len(c["cards"]), c["count"]] for c in first},
                          "status by limit": got}), flush=True)
