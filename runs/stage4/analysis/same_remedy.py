"""Were rejected K4 proposals identical (remedy and rival) to proposals the gate accepted elsewhere?
Compares records only; no gate is run. Usage: python3 same_remedy.py"""
import glob, json, os
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "main")


def proposals(run):
    folder = glob.glob(f"{MAIN}/{run}_*")[0]
    out, last = {}, None
    for i, l in enumerate(open(folder + "/events.jsonl"), 1):
        e = json.loads(l)
        if e["type"] == "proposal" and e["data"].get("proposal"):
            p = e["data"]["proposal"]
            by = {h["id"]: h["remedy"]["actions"] for h in p["hypotheses"]}
            last = i
            out[i] = {"verdict": p["verdict"], "remedy": by[p["chosen_id"]], "rival": by[p["rival_id"]]}
        if e["type"] == "gate" and last:
            out[last]["accepted"] = e["data"]["accepted"]
    return out


PAIRS = [("k4_case-nfgi_r2", "k1_case-nfgi_r1"), ("k4_case-nfgi_r3", "k1_case-nfgi_r1"), ("k4_case-rbyo_r3", "k3_case-rbyo_r2")]
for lost, won in PAIRS:
    (at, good), = [(i, p) for i, p in proposals(won).items() if p["accepted"]]
    for i, p in proposals(lost).items():
        print(f"{lost}:L{i} accepted={p['accepted']} vs {won}:L{at} accepted=True | same verdict {p['verdict'] == good['verdict']}, "
              f"same remedy {p['remedy'] == good['remedy']}, same rival {p['rival'] == good['rival']}")
