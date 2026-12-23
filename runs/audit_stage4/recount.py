"""Independent recount from raw files. Imports nothing from src/."""
import collections, hashlib, json, re, sys
from pathlib import Path
B = Path("runs/stage4/main")
TRUTH = {"case-qvte": "SOFTWARE_BUG", "case-hzmo": "MISCONFIGURATION", "case-wkdu": "TWO_CAUSES",
         "case-rbyo": "SOFTWARE_BUG", "case-nfgi": "MISCONFIGURATION"}
assert {k: v["verdict"] for k, v in json.load(open("src/scorer/truth.json")).items()} == TRUTH
DEF = {"SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES"}
rd = lambda p: [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []
dirs = sorted((p for p in B.iterdir() if p.is_dir() and re.match(r"k\d_", p.name)), key=lambda p: p.name.rsplit("_", 1)[1])
print("folders", len(dirs))
print("order", [d.name.rsplit("_",1)[0] for d in dirs] ==
      [f"k{a}_{c}_r{r}" for r in (1,2,3) for c in TRUTH for a in (1,2,3,4)])
def canon(action):   # normal form of an action
    c = action.get("call")
    body = c and c.get("body")
    path = c and "/" + c["path"].lstrip("/")
    return json.dumps([action["kind"], c and [c["method"], path, body], action.get("name"), action.get("value")], sort_keys=True)
def sig(h):
    return (h["implies"], tuple(sorted(canon(a) for a in h["remedy"]["actions"])))
T = collections.defaultdict(lambda: collections.Counter())
per = collections.defaultdict(list); start = collections.defaultdict(set); prev = None
wrongc, defc, refl, revl, reached, claims_by = [], collections.Counter(), [], [], [], {}
for d in dirs:
    arm, case, rep = d.name.split("_")[:3]
    ev, ga, ll, raw = (rd(d / f"{n}.jsonl") for n in ("events", "gate", "llm", "raw"))
    s, e = ev[0]["data"], ev[-1]
    assert e["type"] == "end"; e = e["data"]
    seqs = [x["seq"] for x in ev]; assert seqs == list(range(len(ev)))
    for f in ("commit","uncommitted_source","pid","pid_started","attempt","clock","probe"): start[f].add(str(s[f]))
    start["repeats"].add(str(s["repeats"])); start["engine"].add(s["frozen"]["engine_sha256"]); start["armsrc"].add(s["frozen"]["arm_sha256"])
    start["seed "+case].add(s["seed_sha256"]); start["case "+case].add(s["case_sha256"]); start["prompt "+arm].add(s["frozen"]["prompt_sha256"])
    start["policy "+arm].add(json.dumps(s["frozen"]["policy"]))
    if s["seed_sha256"] != e["seed_sha256_after"]: print("SEED CHANGED", d)
    # verdict: gated arms from gate.jsonl, K2 from the readable proposal
    props = [x for x in ev if x["type"] == "proposal"]
    fb = [x["data"]["feedback"] for x in ev if x["type"] == "gate_feedback"]
    if arm == "k2":
        verdict = next((p["data"]["proposal"]["verdict"] for p, f in zip(props, fb) if p["data"].get("proposal") and f["accepted"]), "NOT_PROVEN")
    else:
        res = [x["data"] for x in ga if x["type"] == "gate_result"]
        verdict = next((r["result"]["proposed"] for r in res if r["accepted"]), "NOT_PROVEN")
        for r in res:  # an accepted one must have every check passed
            allp = all(c["passed"] for c in r["result"]["checks"])
            if allp != r["accepted"]: print("ACCEPT/CHECK MISMATCH", d)
        T[arm]["gate_copies"] += sum(1 for x in ga if x["type"] == "gate_copy")
        T[arm]["gate_copies_reported"] += e["gate_copies"] or 0
    if verdict != e["verdict"] or verdict != json.load(open(d/"result.json"))["verdict"]: print("VERDICT MISMATCH", d, verdict, e["verdict"])
    ok = verdict == TRUTH[case]; T[arm]["right"] += ok; per[arm, case].append(verdict if not ok else "OK")
    if verdict in DEF: reached.append((d.name, verdict, "right" if ok else "WRONG"))
    T[arm]["wrong_reached"] += verdict in DEF and not ok
    # claims
    row = []
    for i, p in enumerate(props):
        q = p["data"].get("proposal"); v = q["verdict"] if isinstance(q, dict) else "malformed:" + str(p["data"].get("claimed_verdict"))
        g = [x for x in ev if x["type"] == "gate" and x["data"]["number"] == p["data"]["number"]]
        fails = [(c["code"], c["detail"][:110]) for x in g for c in x["data"]["result"]["checks"] if not c["passed"]]
        row.append((v, "acc" if i < len(fb) and fb[i]["accepted"] else "rej", fails))
        if v in DEF:
            T[arm]["definite"] += 1
            if v != TRUTH[case]: T[arm]["wrong_claims"] += 1; wrongc.append(f"{d.name}#{i+1}:{v}")
    T[arm]["refused_props"] += sum(1 for x in ev if x["type"] == "refused" and x["data"].get("tool") == "propose_verdict")
    claims_by[d.name] = row
    # refutations
    ids, st, pend = {}, {}, {}
    for n, x in enumerate(ev, 1):
        if x["type"] == "prediction": pend = x["data"]
        if x["type"] == "experiment":
            r = x["data"]["result"]; T[arm]["exp_events"] += 1
            T[arm]["exp_charged"] += r.get("charged") is not False
            for h in pend.get("hypotheses") or []:
                if h.get("id") and h["id"] not in ids and h["id"] in r["hypothesis_status"]:
                    k = sig(h)
                    if st.get(k) == "REFUTED": revl.append((arm, f"{d.name}:{n}"))
                    ids[h["id"]] = k; st.setdefault(k, "OPEN")
            if r["symptom_present"] is not None:
                for p in pend.get("predictions") or []:
                    k = ids[p["hypothesis_id"]]
                    if st[k] != "REFUTED":
                        st[k] = "SUPPORTED" if p["expects_symptom"] == r["symptom_present"] else "REFUTED"
                        if st[k] == "REFUTED": refl.append((arm, f"{d.name}:{n}"))
            for i, k in ids.items():
                if r["hypothesis_status"].get(i) != st[k]: print("STATUS DIFF", d.name, n, i, st[k], r["hypothesis_status"].get(i))
            pend = {}
    if e["counts"]["experiments"] > 10 or e["counts"]["proposals"] > 2: print("BUDGET", d)
    T[arm]["experiments"] += e["counts"]["experiments"]; T[arm]["reads"] += e["counts"]["reads"]; T[arm]["failed_meas"] += e["counts"]["failed_measurements"]
    T[arm]["raw_exp_copies"] += len({x["data"]["for"] for x in raw if x["type"] == "copy" and x["data"]["for"].startswith("e")})
    # model
    good = [x for x in ll if x.get("status") == 200]
    T[arm]["http"] += len(ll); T[arm]["llm200"] += len(good); T[arm]["tokens"] += sum(x["response"]["usage"]["total_tokens"] for x in good)
    T[arm]["calls_rep"] += e["llm"]["calls"]; T[arm]["http_rep"] += e["llm"].get("http_attempts", 0); T[arm]["tokens_rep"] += e["llm"].get("total", 0)
    T[arm]["seconds"] += e["seconds"]
    for x in ll: start["status "+str(x.get("status"))].add(arm); start["model"].add(x["request"]["model"]); start["effort"].add(str(x["request"].get("reasoning_effort")))
    if arm != "k1":
        tc = rd(d/"trace_checks.jsonl"); T[arm]["trace_ok"] += any(c["confirmed"] and c["target"]=="local" and c["trace_id"]==e["trace"]["trace_id"] and not c["missing_spans"] for c in tc)
        lines = [x for x in rd(d/"spans.jsonl")]; T[arm]["local_spans"] += len(lines); T[arm]["span_names"] += len(e["trace"]["spans"])
        T[arm]["trace_checks_lines"] += len(tc)
for k, v in sorted(start.items()): print(k, len(v), sorted(v)[:4])
for a in T: print(a, dict(T[a]))
for k, v in per.items(): print(*k, v)
print("reached"); [print("  ", *r) for r in reached]
print("wrong claims", len(wrongc)); [print("  ", w) for w in wrongc]
print("refuted", collections.Counter(a for a,_ in refl), "revived", collections.Counter(a for a,_ in revl))
json.dump({"refuted": refl, "revived": revl}, open("runs/audit_stage4/refutations.json", "w"), indent=1)
print("claims"); [print("  ", k, v) for k, v in claims_by.items() if k[:2] in ("k2","k3","k4")]
for f in sorted((B/"fakes").iterdir()):
    g = [x["data"] for x in rd(f/"gate.jsonl") if x["type"] == "gate_result"]
    print("fake", f.name, [(r["accepted"], [c["code"] for c in r["result"]["checks"] if not c["passed"]]) for r in g])
