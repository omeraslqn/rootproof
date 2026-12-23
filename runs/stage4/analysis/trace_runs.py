"""Print a compact, line-numbered trace of finished runs from events.jsonl.

Usage: python3 trace_runs.py <arm> [<case> [<repeat>]]   Reads only.
"""
import glob, json, os, sys

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "main")
J = lambda v: json.dumps(v, ensure_ascii=False)


def act(a):
    if a.get("call"):
        return f"{a['call']['method']} {a['call']['path']} {J(a['call'].get('body'))}"
    return " ".join(str(x) for x in (a["kind"], a.get("name"), a.get("value")) if x)


def acts(actions):
    return " + ".join(act(a) for a in actions or []) or "-"


def cut(text, n=700):
    return text if len(text) <= n else text[:n] + f"...[{len(text)}]"


def show(folder):
    print("=" * 100, "\n" + os.path.basename(folder))
    last = None
    for line, raw in enumerate(open(folder + "/events.jsonl"), 1):
        e = json.loads(raw); t, d = e["type"], e["data"]
        if t in ("llm", "start", "gate_used", "trace", "end"):
            continue
        if t == "proposal":
            p = d.get("proposal") or d
            print(f"L{line} PROPOSAL {d.get('number')} {p.get('verdict')} chosen={p.get('chosen_id')} rival={p.get('rival_id')}"
                  + ("" if d.get("proposal") else " MALFORMED " + cut(J(d), 900)))
            for h in p.get("hypotheses") or []:
                print(f"     H {h.get('id')} {h.get('implies')} <{acts(h['remedy']['actions'])}> {h.get('statement')}")
            print("     DRAFT", d.get("unverified_draft_reply") or p.get("draft_reply"))
        elif t == "prediction":
            print(f"L{line} {d['experiment_id']} {d['tool']}: {cut(acts(d['actions']))}")
            for h in d["hypotheses"]:
                print(f"     H {h['id']} {h['implies']} <{cut(acts(h['remedy']['actions']))}> "
                      f"{cut(h['statement'], 260)}" + (f" replaces {h['replaces']}" if h.get("replaces") else ""))
            if d["predictions"]:
                print("     P", ", ".join(f"{p['hypothesis_id']}:{'present' if p['expects_symptom'] else 'gone'}" for p in d["predictions"]))
            if d.get("check") and d["check"] != last:
                last = d["check"]
                c = d["check"]
                print("     C", cut(c["description"], 200), "| steps", cut(acts([{"call": s, "kind": "x"} for s in c["steps"]])),
                      "| when", J([[w["step"], w["path"], w["op"], w["value"]] for w in c["present_when"]]))
            if d.get("malformed"):
                print("     MALFORMED", cut(J(d["malformed"]), 900))
        elif t == "experiment":
            r = d["result"]
            changes = (r.get("reads") or {}).get("data_changes")
            print(f"L{line}   -> symptom_present={r['symptom_present']} charged={r.get('charged')} "
                  f"actions={[x and x['status'] for x in r['action_responses']]} checks={[x['status'] for x in r['check_responses']]} "
                  f"status={r['hypothesis_status']}" + (f" ERR {cut(r['error'], 330)}" if r.get("error") else ""))
            if changes:
                print("     changes", cut(J(changes), 400))
        else:
            print(f"L{line} {t}: {cut(J(d), 2600 if t in ('proposal', 'gate', 'verdict', 'end') else 500)}")


if __name__ == "__main__":
    arm, case, rep = (sys.argv[1:] + ["", ""])[:3]
    for f in sorted(glob.glob(f"{MAIN}/{arm}_case-{case or '*'}_r{rep or '*'}_*")):
        show(f)
