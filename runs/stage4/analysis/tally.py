"""Count what the experiments of K4 produced and how proposals were rejected.

Reads runs/stage4/main only; writes nothing. Usage: python3 tally.py
Counted by code: charged experiments, no result, repeats, gate codes, request bodies.
Labelled by hand: BLIND, i.e. which symptom checks cannot turn negative when the
problem is really solved. The reasons are in docs/analiz_k4.md.
"""
import glob, json, os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "..", "main")
RIGHT = {k: v["verdict"] for k, v in json.load(open(os.path.join(HERE, "../../../src/scorer/truth.json"))).items()}
S = lambda v: json.dumps(v, sort_keys=True)


def blind(case, check):
    """Hand label, by the shape of the conditions."""
    when = [(c["path"], c["op"], c["value"]) for c in check["present_when"]]
    filtered = "filter=" in check["steps"][0]["path"]
    if ("body", "not_contains", "Call the venue") in when:
        return "a title is never an item of a list of task objects: always present"
    if ("body.*.identifier", "not_contains", "WRF") in when:
        return "identifiers are 'WRF-25', never exactly 'WRF': always present"
    if case == "case-qvte":
        return "reads only count and limit; the refused move is not tested"
    if case == "case-hzmo" and filtered:
        return "reads the filtered column, where the finished cards never show"
    return ""


def events(folder):
    return [json.loads(l) for l in open(folder + "/events.jsonl")]


def name(folder):
    return os.path.basename(folder).rsplit("_", 1)[0]


def k4():
    total = {"won": Counter(), "lost": Counter()}
    print("run | charged = informative + no result + repeat + blind | unused | turned back (free) | first check blind | proposals")
    for folder in sorted(glob.glob(MAIN + "/k4_*")):
        case = os.path.basename(folder).split("_")[1]
        ev, seen, c, first, props, plan = events(folder), set(), Counter(), None, [], None
        for i, e in enumerate(ev, 1):
            d = e["data"]
            if e["type"] == "prediction":
                plan = d
            elif e["type"] == "experiment":
                r = d["result"]
                if not r["charged"]:
                    c["turned back"] += 1
                    continue
                c["charged"] += 1
                key = S([plan["actions"], plan["check"]["steps"], plan["check"]["present_when"]])
                if r["symptom_present"] is None:
                    kind = "no result"
                elif key in seen:
                    kind = "repeat"
                elif blind(case, plan["check"]):
                    kind = "blind"
                else:
                    kind = "informative"
                if r["symptom_present"] is not None:
                    seen.add(key)
                    if first is None and r["symptom_present"]:
                        first = bool(blind(case, plan["check"]))
                c[kind] += 1
            elif e["type"] == "proposal":
                props.append(((d.get("proposal") or {}).get("verdict") or f"malformed", i))
            elif e["type"] == "gate_feedback":
                f = d["feedback"]
                v, line = props[-1]
                props[-1] = f"L{line} {v}{' (right)' if v == RIGHT[case] else ''} -> {'ACCEPTED' if f['accepted'] else f['failed']}"
        end = ev[-1]["data"]
        assert c["charged"] == end["counts"]["experiments"], folder
        won = end["verdict"] == RIGHT[case]
        total["won" if won else "lost"].update(c)
        print(f"{name(folder)} {'WON ' if won else 'LOST'} | {c['charged']} = {c['informative']} + {c['no result']} + "
              f"{c['repeat']} + {c['blind']} | {10 - c['charged']} | {c['turned back']} | {first} | {'; '.join(props)}")
    for k, c in total.items():
        print(k, dict(c))


def gate_codes(arm):
    print(f"\n{arm}: failed checks as recorded by the gate (full list, not only what the arm was told)")
    for folder in sorted(glob.glob(f"{MAIN}/{arm}_*")):
        case = os.path.basename(folder).split("_")[1]
        for i, e in enumerate(events(folder), 1):
            if e["type"] == "gate":
                r = e["data"]["result"]
                print(f"{name(folder)}:L{i} {r['proposed']} ({'right' if r['proposed'] == RIGHT[case] else 'wrong'}) "
                      f"accepted={e['data']['accepted']} failed={[c['code'] for c in r['checks'] if not c['passed']]}")


def bodies():
    print("\nwriting calls in raw model answers, by tool_choice: is the request body filled?")
    count = Counter()

    def walk(o, key):
        if isinstance(o, dict):
            if o.get("method") not in (None, "GET") and "path" in o:
                b = o.get("body")
                count[key + ("empty {}" if b == {} else "missing" if b is None else "filled",)] += 1
            o = list(o.values())
        if isinstance(o, list):
            for v in o:
                walk(v, key)

    for f in sorted(glob.glob(MAIN + "/k[234]_*/llm.jsonl") + glob.glob(MAIN + "/../../probe_k4/k4_*/llm.jsonl")):
        arm = ("probe_" if "probe_k4" in f else "") + os.path.basename(os.path.dirname(f))[:2]
        for line in open(f):
            e = json.loads(line)
            r = e.get("response")
            if isinstance(r, dict) and r.get("choices"):
                for call in r["choices"][0]["message"].get("tool_calls") or []:
                    walk(json.loads(call["function"]["arguments"]), (arm, e["request"]["tool_choice"]))
    for k, n in sorted(count.items()):
        print(*k, n)


def statements():
    n = [0, 0]
    writes = 0
    for folder in glob.glob(MAIN + "/k4_*"):
        turned = [e["data"]["result"]["error"] for e in events(folder) if e["type"] == "experiment" and not e["data"]["result"]["charged"]]
        n[0] += sum("statement: missing" in t for t in turned)
        n[1] += sum("already registered with other content" in t for t in turned)
        writes += sum(s["method"] != "GET" for e in events(folder) if e["type"] == "prediction" and e["data"].get("check")
                      for s in e["data"]["check"]["steps"])
    print(f"\nK4 turned back: 'statement' missing {n[0]}, id reused with other content {n[1]}; "
          f"writing steps in any K4 symptom check: {writes}")


if __name__ == "__main__":
    k4()
    gate_codes("k4")
    gate_codes("k3")
    bodies()
    statements()
