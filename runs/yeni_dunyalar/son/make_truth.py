"""Write the truth entries of all ten worlds (SECIM.md) in the scorer's schema.

    .venv/bin/python runs/yeni_dunyalar/son/make_truth.py
src/scorer/heldout_truth.json holds the worlds of the batch, truth_spare.json (here) the rest.
Bodies are read from a fresh copy, without the fields that only the server writes.
"""
import json
import re
import sys
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
from arms.k1 import CATEGORIES  # noqa: E402
from core.record import to_json  # noqa: E402
from core.types import Action  # noqa: E402
from scorer.truth import _world_problems, truth_problems  # noqa: E402
from toolbox.lab import SeededLab  # noqa: E402
from worlds.heldout import ALL, SPARE  # noqa: E402

BUG, SETTING, TWO, OPEN = "SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES", "NOT_PROVEN"
NEWER = Action.version("2.4.0")
UPGRADE = {"version": {"value": ["2.4.0"]}}
SERVER = {"created", "updated", "owner", "created_by", "max_permission", "is_unread", "reactions",
          "identifier", "index", "related_tasks", "attachments", "comment_count", "subscription"}


def main():
    worlds = {}
    for cid, w in ALL.items():
        with SeededLab(w) as lab, lab.fresh_copy() as copy:
            worlds[cid] = entry(cid, lab.refs, lambda p: {
                k: v for k, v in copy.request("GET", p).body.items() if k not in SERVER})
        worlds[cid]["inside_playbook"] = any(re.search(p, w.complaint, re.I) for p, _ in CATEGORIES)
    batch = {"schema": 2, "worlds": {c: v for c, v in worlds.items() if c not in SPARE}}
    spare = {"schema": 2, "worlds": {c: worlds[c] for c in SPARE}}
    problems = truth_problems(batch) + [p for c in SPARE for p in _world_problems(worlds[c])]
    for path, data in ((ROOT / "src/scorer/heldout_truth.json", batch), (HERE / "truth_spare.json", spare)):
        path.write_text(json.dumps(data, indent=1) + "\n")
    print("problems:", problems)
    print({c: (v["verdict"], v["inside_playbook"], v["root_cause"]) for c, v in worlds.items()})


def entry(cid, r, get):
    def world(verdict, cause, remedies, actions, fake=SETTING, rival=(BUG, (NEWER,))):
        return {"verdict": verdict, "inside_playbook": False, "root_cause": cause, "remedies": remedies,
                "fake": {"verdict": fake, "actions": to_json(actions),
                         "rival": {"verdict": rival[0], "actions": to_json(rival[1])}}}

    def post(path, **fields):
        return (Action.api("POST", path, {**get(path), **fields}),)

    def view(**fields):  # an accepted change of the board
        return {"api:/projects/{id}/views/{id}": {"path": [r["board"]], "body": fields}}

    def filters(**fields):
        return post("/filters/%d" % r["filter"], filters={**get("/filters/%d" % r["filter"])["filters"], **fields})

    if cid in ("case-hudp", "case-lmek"):
        fake = post(r["board"], default_bucket_id=r["home"])
        cause = "repeating-card-changes-column"
        return world(BUG, cause, [UPGRADE], fake) if cid == "case-hudp" else world(
            TWO, cause, [{**view(default_bucket_id=[0]), **UPGRADE}], fake)
    if cid == "case-ysoa":
        return world(SETTING, "default-column-setting", [view(default_bucket_id=[0, r["inbox"]])],
                     (Action.api("DELETE", "%s/buckets/%d" % (r["board"], r["cols"]["Waiting"])),))
    if cid == "case-cgia":
        return world(SETTING, "done-column-setting", [view(done_bucket_id=[r["cols"]["Shipped"]])],
                     post("/tasks/%d" % r["cards"][1], done=True))
    if cid == "case-abzg":
        return world(OPEN, "done-elsewhere-not-moved", [], (NEWER,), BUG,
                     (SETTING, post(r["board"], default_bucket_id=r["cols"]["Done"])))
    if cid == "case-wmgo":
        now = get("/filters/%d" % r["filter"])["filters"]
        need = {"filter": now["filter"], "filter_include_nulls": True}
        rest = [k for k in now if k not in need]  # unset options, sent back or left out
        options = [{**need, **{k: now[k] for k in kept}}
                   for n in range(len(rest) + 1) for kept in combinations(rest, n)]
        return world(SETTING, "undated-left-out-setting", [{"api:/filters/{id}": {
            "path": ["/filters/%d" % r["filter"]], "body": {"filters": options}}}],
            filters(filter=now["filter"] + " || done = false"))
    if cid == "case-qhtc":
        return world(BUG, "subtask-hidden-in-filter", [UPGRADE], filters(filter="done = false && priority >= 2"))
    if cid == "case-dmfo":
        return world(BUG, "subtask-hidden-in-filter", [UPGRADE], filters(filter_include_nulls=True))
    if cid == "case-jfwk":
        return world(OPEN, "month-end-overflow", [], (NEWER,), BUG,
                     (SETTING, (Action.server_setting("service.timezone", "America/New_York"),)))
    if cid == "case-tzwb":
        path = "/tasks/%d" % r["weekly"]
        text = get(path)["description"].replace('data-checked="true"', 'data-checked="false"').replace(' checked="checked"', "")
        return world(BUG, "checklist-not-reset", [UPGRADE], post(path, description=text))


if __name__ == "__main__":
    main()
