"""Auditor's own tests of the version 2 repairs. Kit Python. No model, records in a temporary folder."""
import sys, time, json, tempfile, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; S = Path(sys.argv[1]); PY = sys.executable
sys.path[:0] = [str(ROOT/"alk_env"), str(ROOT/"src")]
import run, connect, environment
bad = []
def ok(n, v, x=""):
    print("ok  " if v else "FAIL", n, x, flush=True); bad.extend([] if v else [n])
def cli(*a):
    p = subprocess.run([PY, str(ROOT/"alk_env/run.py"), *a], capture_output=True, text=True, cwd=S)
    return p.returncode, (p.stdout+p.stderr).strip().splitlines()
one = ["--agent-command", f"{PY} {S}/dies_after_one.py"]
for args in (["--rounds","0"],["--rounds","-1"],["--rounds","1.5"],["--parallel","0"]):
    c, t = cli(*one, *args); ok(f"cli {args}", c == 2 and "Passed" not in "".join(t), (c, t[-1]))
for args in (["--all","--seed","0"],["--all","--rounds","3"],["--all","--rounds","0"]):
    c, t = cli(*args); ok(f"cli {args}", c == 2, (c, t[-1]))
for f in ("quit_import.py:answer","nofunc.py:answer","missing.py:answer","quit.py:nothing"):
    c, t = cli("--agent-function", f"{S}/{f}"); ok(f"cli function {f}", c == 2, (c, t[-1][-90:]))
c, t = cli("--agent-function", f"{S}/quit.py:answer"); ok("function calls exit(0)", c == 1 and "Passed: no" in t, (c, t))
c, t = cli(*one); ok("process dies after one answer", c == 1 and "Passed: no" in t, (c, t))

for script, limit in (("flood.py",2),("drip.py",2),("slowlast.py",1)):
    a = connect.ProcessAgent([PY, str(S/script)], answer_s=limit); t0 = time.monotonic()
    try: a({"type":"task"}); r = "answered"
    except connect.AgentFailed as e: r = str(e)
    d = time.monotonic()-t0; a.stop(); ok(f"{script} answer limit {limit} s", r == "no answer in time" and d < limit+1, (r, round(d,2)))
a = connect.ProcessAgent([PY, str(S/"drip.py")], answer_s=60, task_s=2); t0=time.monotonic()
try: a({"type":"task"}); r="answered"
except connect.AgentFailed as e: r=str(e)
a.stop(); ok("task limit with endless output", r=="no answer in time" and time.monotonic()-t0<3, r)

T = {l: {"outcome":"pass","kit_verdict":"pass"} for l in run.LEVELS}
R = {"tasks": T}
ok("passed: normal", run.passed([R,R],2)); ok("passed: 0 rounds", not run.passed([],0))
ok("passed: missing round", not run.passed([R],2)); ok("passed: missing task", not run.passed([{"tasks":{"easy":T["easy"]}}],1))
for o,k in (("pass","fail"),("fail","pass"),("void","fail"),("pass",None)):
    ok(f"passed: ours {o} kit {k}", not run.passed([{"tasks":{**T,"hard":{"outcome":o,"kit_verdict":k}}}],1))

kit = run.Kit(); tmp = Path(tempfile.mkdtemp(prefix="v2-"))
def play(name, late=None, level="easy", die=False):
    inner = run.sample("good"); folder = tmp/name
    def policy(o):
        text = inner(o)
        if json.loads(text)["tool"] == "propose_verdict":
            env = next(iter(kit._slots.values()))
            if late is not None: env._started = time.monotonic() - (environment.TASK_S + late)
            if die: inner._process.kill(); inner._process.wait()
        return text
    end, res = kit.play(level, policy, folder, 7); inner.stop()
    gate = [json.loads(l)["type"] for l in open(folder/"gate.jsonl")] if (folder/"gate.jsonl").exists() else []
    own = sum(json.loads(l)["type"]=="own_measurement" for l in open(folder/"events.jsonl"))
    return end, res["per_task"][0]["verdict"], gate, own
for name, late, die, want, gated in (("in time",None,False,"pass",True),("60 s left",-60,False,"pass",True),
        ("0.5 s left",-0.5,False,"fail",None),("1 s late",1,False,"fail",False),("dies right after the winning proposal",None,True,"pass",True)):
    e, k, g, own = play(name.replace(" ","_"), late, die=die)
    ok(f"last step: {name}", e["outcome"]==want==k and (gated is None or bool(g)==gated) and (gated is not False or own==0), (e["outcome"], e["reason"], "kit", k, "gate rows", len(g), "own", own))
print("FAILED:", bad or "nothing")
