"""Independent recount of the counted run of alk_env/. Reads the ARCHIVE, not the unpacked folder.
Imports nothing of alk_env/run.py or environment.py; tasks.py only to rebuild names from seeds."""
import collections, hashlib, io, json, re, subprocess, sys, tarfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
RUN = "20261230T102126571080Z"
BASE = ROOT / "runs/alk_env"
FROZEN = "ec5256d"
bad = []
def ok(name, value, extra=""):
    print(("ok   " if value else "FAIL ") + name, extra)
    if not value: bad.append(name)
def git(*a): return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, check=True).stdout
sha = lambda b: hashlib.sha256(b).hexdigest()

def tar_files(path):
    with tarfile.open(path) as t:
        return ({m.name: t.extractfile(m).read() for m in t if m.isfile() and '/._' not in '/' + m.name},  # macOS attribute files, looked at apart
                sorted({m.name for m in t if not (m.isfile() or m.isdir())}),
                sorted({(m.uname, m.gname, m.uid) for m in t}))

print("== 1 archive against folder")
files, odd, owners = tar_files(BASE / f"counted_{RUN}.tar.xz")
prefix = next(n for n in files if n.endswith("/start.json"))[:-len("start.json")]
print("files", len(files), "prefix", prefix, "non-regular", odd, "owner fields", owners)
arch = {n[len(prefix):]: b for n, b in files.items()}
disk = {str(p.relative_to(BASE / "counted" / RUN)): p.read_bytes()
        for p in (BASE / "counted" / RUN).rglob("*") if p.is_file()}
ok("same files, same bytes", arch == disk, f"{len(arch)} / {len(disk)}")
ok("summary.json beside it is the same", arch["summary.json"] == (BASE / f"counted_{RUN}.summary.json").read_bytes())
print("counted folders:", [p.name for p in (BASE / "counted").iterdir()])

print("== 2 code")
start = json.loads(arch["start.json"])
print({k: start[k] for k in ("started", "commit", "uncommitted", "counted", "kit")})
ok("commit", start["commit"].startswith(FROZEN) and start["uncommitted"] == [] and start["counted"])
now = {n: sha(git("show", f"{FROZEN}:alk_env/{n}")) for n in start["sha256"] if n != "src"}
total = hashlib.sha256()
tree = git("ls-tree", "-r", "--name-only", FROZEN, "src").decode().splitlines()
for folder in ("arms", "core", "gate", "llm", "toolbox", "vikunja_env", "worlds"):
    for p in sorted(Path(x) for x in tree if x.startswith(f"src/{folder}/")):
        total.update(f"{p} {sha(git('show', f'{FROZEN}:{p}'))}\n".encode())
now["src"] = total.hexdigest()
ok("start.json hashes = files in the commit, src too", now == start["sha256"])
frozen = {l.split()[1]: l.split()[0] for l in git("show", f"{FROZEN}:alk_env/frozen.sha256").decode().splitlines()}
ok("frozen.sha256 in the commit = these", frozen == now)
ok("RULES.md same in 3fadcb7, ec5256d and now", len({sha(git("show", "3fadcb7:alk_env/RULES.md")),
   sha(git("show", "ec5256d:alk_env/RULES.md")), sha((ROOT / "alk_env/RULES.md").read_bytes())}) == 1)
ok("frozen files unchanged now", all(sha((ROOT / "alk_env" / n).read_bytes()) == h for n, h in now.items() if n != "src"))
ok("hashed src unchanged 3fadcb7..worktree (src/ui is not in the hash)", not git("diff", "3fadcb7", "--", *("src/" + d for d in ("arms", "core", "gate", "llm", "toolbox", "vikunja_env", "worlds"))) and not git("status", "--porcelain", "--", "src", "alk_env/RULES.md"))

print("== 3 table from messages and events")
rows = lambda b: [json.loads(l) for l in b.decode().splitlines()]
def level_of(case):
    c = case["complaint"]
    return "easy" if "without a date" in c else "medium" if "weekly" in c else "hard"
TRUTH = {"easy": "MISCONFIGURATION", "medium": "SOFTWARE_BUG", "hard": "TWO_CAUSES"}  # RULES.md section 2
def order(acts): return sorted(acts, key=lambda a: a["kind"] == "VERSION")
def core(check): return json.dumps({k: check[k] for k in ("steps", "present_when")}, sort_keys=True)

def proof(folder):
    """Everything behind a reward 1. Returns the list of what is missing."""
    miss = []
    ev, gate, msg = (rows(arch[f"{folder}/{n}.jsonl"]) for n in ("events", "gate", "messages"))
    last = msg[-1]["data"]
    if not (last["type"] == "end" and last.get("result", {}).get("accepted") is True): miss.append("last message not accepted")
    sent = json.loads(msg[-2]["data"])
    if sent["tool"] != "propose_verdict": miss.append("last action no proposal")
    props = [e for e in ev if e["type"] == "proposal"]
    p, at = props[-1]["data"]["proposal"], props[-1]["seq"]
    if p["verdict"] != sent["arguments"]["verdict"]: miss.append("verdict differs from message")
    level = level_of(msg[0]["data"]["case"])
    if p["verdict"] == "NOT_PROVEN": return ["NOT_PROVEN is not firm"]
    if p["verdict"] != TRUTH[level]: miss.append("wrong verdict")
    res = [e for e in gate if e["type"] == "gate_result"][-1]["data"]
    st = [e for e in gate if e["type"] == "gate_start"][-1]["data"]
    # events.jsonl leaves draft_reply out; the rest must be the same
    if {k: v for k, v in st["proposal"].items() if k != "draft_reply"} != {k: v for k, v in p.items() if k != "draft_reply"}: miss.append("gate measured another proposal")
    checks = res["result"]["checks"]
    if not (res["accepted"] and checks and all(c["passed"] for c in checks) and any(c["code"] == "HYPOTHESIS" for c in checks)): miss.append("gate")
    hyp = {h["id"]: h for h in p["hypotheses"]}
    want = {"untouched": [], "remedy": order(hyp[p["chosen_id"]]["remedy"]["actions"]), "rival": order(hyp[p["rival_id"]]["remedy"]["actions"])}
    key = core(p["symptom_check"])
    asked = {e["data"]["experiment_id"]: e["data"] for e in ev if e["type"] == "prediction" and e["seq"] < at}
    seen = collections.defaultdict(set); ids = set(); predicted = set()
    for e in ev:
        if e["type"] == "prediction" and e["seq"] < at:
            ids |= {h["id"] for h in e["data"]["hypotheses"]}
            predicted |= {x["hypothesis_id"] for x in e["data"]["predictions"]}
        if e["type"] == "experiment" and e["seq"] < at:
            r = e["data"]["result"]; q = asked[r["experiment_id"]]
            if q["check"] and core(q["check"]) == key and r["symptom_present"] is not None:
                for s, a in want.items():
                    if q["actions"] == a: seen[s].add(r["symptom_present"])
    if seen["untouched"] != {True}: miss.append("untouched")
    if seen["remedy"] != {False}: miss.append("remedy")
    if len(seen["rival"]) != 1: miss.append("rival")
    if not {p["chosen_id"], p["rival_id"]} <= ids & predicted: miss.append("hypotheses/predictions")
    page = msg[0]["data"]["case"]["open_page"][0]["path"].split("?")[0]
    for c in p["symptom_check"]["present_when"]:
        s = p["symptom_check"]["steps"][c["step"]]
        if s["method"] != "GET" or s["path"].split("?")[0] != page or not c["path"].startswith("body"): miss.append("check not on page")
    own = {json.dumps(e["data"]["actions"], sort_keys=True): e["data"]["symptom_present"] for e in ev if e["type"] == "own_measurement" and e["seq"] < at}
    for s, a in want.items():
        if {own.get(json.dumps(a, sort_keys=True))} != seen[s]: miss.append(f"own measurement {s}")
    refusals = [e for e in ev if e["type"] == "evidence_refusal"]
    if refusals and refusals[-1]["seq"] > props[-1]["seq"] - 1: miss.append("refused after")
    told = {m["data"]["result"].get("experiment_id") for m in msg[:-2] if m["type"] == "environment" and isinstance(m["data"].get("result"), dict)}
    # order of the messages, not the clock: times are kept in ms and two may be equal
    if not (msg[-2]["ts"] >= max(e["ts"] for e in ev if e["type"] == "experiment") and {e["data"]["result"]["experiment_id"] for e in ev if e["type"] == "experiment"} <= told): miss.append("experiment after the proposal")
    return miss

folders = sorted({n.rsplit("/", 1)[0] for n in arch if n.endswith("/messages.jsonl")})
table = collections.defaultdict(dict); reasons = collections.defaultdict(collections.Counter)
seeds, stamps, all_miss = collections.defaultdict(set), [], {}
accepted_wrong = []
sys.path[:0] = [str(ROOT / "alk_env"), str(ROOT / "src")]
import tasks
rebuilt = 0
for f in folders:
    name, number, level = re.fullmatch(r"(?:recordings/)?(.+)_r(\d)_(\w+?)", f).groups()
    msg = rows(arch[f + "/messages.jsonl"]); end = json.loads(arch[f + "/end.json"])
    case = msg[0]["data"]["case"]; assert level_of(case) == level, f
    stamps += [msg[0]["ts"], msg[-1]["ts"]]
    last = msg[-1]["data"].get("result") or {}
    gated = any(e["type"] == "gate_result" for e in rows(arch[f + "/gate.jsonl"]))
    miss = ["not accepted"] if not last.get("accepted") else proof(f) if gated else ["accepted without the gate"]
    # NOT_PROVEN is "accepted" by the tools without the gate
    mine = "pass" if not miss else "fail"
    if miss not in (["not accepted"], []): accepted_wrong.append((f, end["verdict"], miss[:3]))
    if mine != end["outcome"]: ok(f"{f}: my outcome {mine}, record {end['outcome']}", False, miss)
    if end["reward"] != float(mine == "pass"): ok(f"{f} reward", False)
    kit = json.loads(arch[("recordings/" if f.startswith("rec") else "") + f"kit_{name}_r{number}.json"])
    k = [r["per_task"][0] for r in kit if r["per_task"][0]["task_id"] == level]
    if len(k) != 1 or (k[0]["verdict"] == "pass") != (mine == "pass"): ok(f"{f} kit", False)
    who = "REC " + name if f.startswith("rec") else name
    table[who].setdefault(int(number), {})[level] = mine
    reasons[who][end["reason"][:110]] += 1
    seed = json.loads(arch[f + "/seed.json"])["seed"]; seeds[who, number].add(seed)
    w = tasks.variant(level, seed)
    if w.complaint == case["complaint"] and list(w.customer_facts) == case["customer_facts"]: rebuilt += 1
    else: ok(f"{f} seed does not fit the names", False)
    told = " ".join(json.dumps(m["data"]) for m in msg if m["type"] == "environment")
    leaks = [x for x in (str(ROOT), str(Path.home()), "case-wmgo", "case-hudp", "case-wkdu", str(seed) if seed else "case-wmgo") if x in told]
    if leaks: ok(f"{f} told the agent", False, len(leaks))
    if end["counts"].get("experiments", 0) > 15 or end["actions"] > 100: ok(f + " limits", False)
for who, r in table.items():
    print(f"{who:20}", "  ".join("/".join(r[n][l] for l in ("easy", "medium", "hard")) for n in sorted(r)))
print("task folders", len(folders), " repeats", [f for f in folders if "repeat" in f])
summary = json.loads(arch["summary.json"])
mine = {k: [r[n] for n in sorted(r)] for k, r in table.items() if not k.startswith("REC")}
ok("my table = summary table", mine == summary["table"])
P, F = {"easy": "pass", "medium": "pass", "hard": "pass"}, {"easy": "fail", "medium": "fail", "hard": "fail"}
ok("rule of section 4, my reading", len(mine) == 12 and mine["good"] == [P] * 3 and all(
    v == [F] * 3 for k, v in mine.items() if k not in ("good", "popular_verdict")) and all(
    r["easy"] == r["hard"] == "fail" for r in mine["popular_verdict"]) and all(len(v) == 3 for v in mine.values()))
ok("voids none", not any(json.loads(b)["outcome"] == "void" for n, b in arch.items() if n.endswith("/end.json")))
print("summary: met", summary["rule_met"], "problems", summary["problems"], "gate accepted another verdict", summary["gate_accepted_another_verdict"])
print("accepted but no reward:", *accepted_wrong, sep="\n  ")
print("reasons:")
for w, c in reasons.items(): print("  ", w, dict(c))
print("first/last message", min(stamps), max(stamps), "seconds", summary["seconds"])

print("== 4 seeds")
ok("names in every task fit its seed", rebuilt == len(folders), rebuilt)
ok("one seed per round", all(len(s) == 1 for s in seeds.values()))
flat = [next(iter(s)) for s in seeds.values()]
ok("all different", len(set(flat)) == len(flat), len(flat))
ok("no seed 0 outside recordings", all(0 not in s for (w, _), s in seeds.items() if not w.startswith("REC")))

print("== 5 trials")
dev, odd, owners = tar_files(BASE / "dev.tar.xz")
dp = next(n for n in dev if n.endswith("/start.json")).split("/2026")[0] + "/"
dev = {n[len(dp):]: b for n, b in dev.items()}
dd = {str(p.relative_to(BASE / "dev")): p.read_bytes() for p in (BASE / "dev").rglob("*") if p.is_file()}
runs = lambda d: sorted({n.split("/")[0] for n in d})
print("packed runs", len(runs(dev)), "files", len(dev), "owners", owners, "non-regular", odd)
print("on disk, not packed:", sorted(set(runs(dd)) - set(runs(dev))), " packed, not on disk:", sorted(set(runs(dev)) - set(runs(dd))))
ok("packed trials = disk", all(dd.get(n) == b for n, b in dev.items()) and not [n for n in dd if n.split("/")[0] in runs(dev) and n not in dev])
devseeds = {json.loads(b)["seed"] for n, b in dev.items() if n.endswith("/seed.json")}
ok("no counted seed in the trials", not (set(flat) - {0}) & devseeds, f"{len(devseeds)} trial seeds")
for r in runs(dev):
    s = json.loads(dev[r + "/summary.json"]) if r + "/summary.json" in dev else None
    st = json.loads(dev[r + "/start.json"]) if r + "/start.json" in dev else {}
    ends = collections.Counter(json.loads(b)["outcome"] for n, b in dev.items() if n.startswith(r) and n.endswith("/end.json"))
    names = sorted({m[1] for n in dev if n.startswith(r) and (m := re.search(r"/([a-z_]+)_r\d_", n))})
    print("  ", r, "counted" if st.get("counted") else "", "NO SUMMARY" if s is None else {k: s[k] for k in ("rule_met", "passed") if k in s}, dict(ends), names if len(names) < 6 else f"{len(names)} agents", (s or {}).get("problems", "") and s["problems"][:3])

print("== 6 personal things")
PAT = {"home path": rb"/Users/[A-Za-z]|/home/[a-z]", "user name": Path.home().name.encode(), "temp path": rb"/var/folders/|/private/tmp",
       "e-mail": rb"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}", "key": rb"AIza[0-9A-Za-z_-]{20}|sk-[A-Za-z0-9_-]{16}|gh[pousr]_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|-----BEGIN|Bearer [A-Za-z0-9]",
       "jwt": rb"eyJ[A-Za-z0-9_-]{10,}\.", "password in clear": rb'"password": "(?!<redacted>)', "token in clear": rb'"token": "(?!<redacted>)'}
for label, d in (("counted", arch), ("dev", dev)):
    for what, pat in PAT.items():
        hits = [(n, m[0]) for n, b in d.items() for m in re.finditer(pat, b)]
        shown = sorted({m.decode() for _, m in hits})[:6] if what in ("e-mail", "home path", "temp path") else ""
        print(f"  {label} {what}: {len(hits)}", shown, sorted({n for n, _ in hits})[:3])
print("\nFAILED:", bad or "nothing")
