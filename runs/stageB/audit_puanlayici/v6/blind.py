"""What the real commands print for routed batches that differ only in what the arms and the gate said.
Arms, model client and gate are stand-ins; runner, records and copies are real."""
import contextlib, io, itertools, json, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
import runner.__main__ as M, runner.batch as RB
from runner.batch import Settings, Arm, attempts
from core import Action, CheckCode, GateCheck, GateResult, Hypothesis, Proposal, Remedy, Verdict
from toolbox import EnvironmentFault
CASES = ["case-rbyo", "case-nfgi"]
def P(v):
    a = {Verdict.SOFTWARE_BUG: Action.version("2.4.0")}.get(v, Action.server_setting("service.timezone", "UTC")); o = Verdict.MISCONFIGURATION if v is Verdict.SOFTWARE_BUG else Verdict.SOFTWARE_BUG
    b = Action.server_setting("service.enabletotp", "false") if v is Verdict.SOFTWARE_BUG else Action.version("2.4.0")
    return Proposal(v, (Hypothesis("h1", "one", v, Remedy((a,))), Hypothesis("h2", "two", o, Remedy((b,)))), "h1", "h2")
BUG, SET, NP = P(Verdict.SOFTWARE_BUG), P(Verdict.MISCONFIGURATION), Proposal(Verdict.NOT_PROVEN)
now = {}
class Gate:
    def evaluate(s, case, p, ledger):
        w = now["how"]
        if w == "fault": raise EnvironmentFault("SECRET copy broke")
        if w == "gatebug": raise RuntimeError("SECRET gate bug")
        if w == "measure": return GateResult(p.verdict, (GateCheck(CheckCode.MEASUREMENT, False),))
        return GateResult(p.verdict, (GateCheck(CheckCode.GOAL, w == "ok"),))
def act(what, tools, calls=None):
    p, now["how"] = {"bug": (BUG, "ok"), "set": (SET, "ok"), "np": (NP, "ok"), "rej": (BUG, "no"), "none": (None, "ok"), "fault": (BUG, "fault"), "gatebug": (BUG, "gatebug"), "measure": (BUG, "measure"), "armbug": (None, "x")}[what]
    if what == "armbug": raise RuntimeError("SECRET arm bug")
    if p: tools.propose_verdict(p); 
    if what in ("rej", "measure"): 
        with contextlib.suppress(Exception): tools.propose_verdict(SET)
class Client:
    def __init__(s, cap): s.cap, s.turns, s.calls, s.input_tokens, s.output_tokens, s.thinking_tokens, s.total_tokens = cap, now["calls"], now["calls"], 0, 0, 0, 0
def commands(plan, seq=("run", "run", "plan", "traces"), calls=3):
    """plan: slot -> outcome, by (arm, case, repeat)"""
    now["calls"] = calls; out = Path(tempfile.mkdtemp())/"batch"; done = {}
    def arm(name):
        def run(case, tools, llm):
            k = (name, case.case_id); done[k] = done.get(k, 0) + 1; act(plan(name, case.case_id, done[k]), tools)
        return Arm(name, run, {}, "s")
    arms = {n: arm(n) for n in ("k1", "k4", "k3b")}
    st = Settings(out, lambda l, r: Gate(), lambda run, cap, log: Client(cap), None, None, {"name": "x"}, all_arms=arms)
    M._environment = dict; M._settings = lambda *a: st; M.load_arm = arms.get; M.trace_target = lambda e: SimpleNamespace(name="none")
    M.QuotaLedger = lambda p: SimpleNamespace(used_today=lambda: sum((r["end"] or {}).get("llm", {}).get("http_requests", 0) for rs in attempts(out).values() for r in rs), reserved=lambda: 0)
    M.check_trace = lambda *a, **k: {"confirmed": False, "target": "none", "last_status": 404}
    shown = []
    for c in seq:
        retry = c == "retry"; w = ["run" if retry else c, "--out", str(out)]
        if c != "traces": w += ["--arms", "k1", "k4", "k3b", "--cases", *CASES, "--repeats", "2"] + (["--no-trace-server"] if c != "plan" else []) + (["--retry-failed"] if retry else [])
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc = M.main(w)
        shown.append((c, rc, o.getvalue().replace(str(out), "OUT"), e.getvalue().replace(str(out), "OUT")))
    return shown, out
def show(n, g, w): print("OK  " if g == w else "DIFF", n, "" if g == w else f"| {g} | {w}")
base, _ = commands(lambda a, c, r: "none"); print("".join(f"--- {c} rc={rc}\n{o}{e}" for c, rc, o, e in base))
for t in ("np", "rej"):
    for u, k in itertools.product(("bug", "set", "np", "rej", "none", "armbug"), repeat=2):
        got, out = commands(lambda a, c, r: t if a == "k1" else u if a == "k4" else k); 
        if got != base: show(f"T={t} U={u} C={k}", got, base); break
    else: show(f"T={t}: 36 pairs of outcomes of U and C print the same", 1, 1)
mixed, out = commands(lambda a, c, r: "none" if a == "k1" else ("bug", "rej", "np", "set")[(r + (c == CASES[0]) + (a == "k4")) % 4]); show("mixed worlds and arms", mixed, base)
dec, _ = commands(lambda a, c, r: "bug"); slots = lambda s: [l for x in s for l in x[2].splitlines() if l.startswith("slot")]
show("playbook decided everything: per-slot lines", slots(dec), slots(base)); print("INFO what differs:", [(a, b) for x, y in zip(dec, base) for a, b in zip(x[2].splitlines(), y[2].splitlines()) if a != b])
bad = [w for s in (base, dec, mixed) for x in s for w in ("SOFTWARE", "MISCONF", "NOT_PROVEN", "k4_", "k1_", "k3b_", "case-", "accepted", "rejected", "decided by") if w in x[2] + x[3]]
show("telling words", bad, [])
for b in ("fault", "measure", "gatebug"):
    for who in ("k1", "k4"):
        got, _ = commands(lambda a, c, r: b if a == who and (c, r) == (CASES[1], 1) else "none", seq=("run", "run", "retry")); print(f"INFO breakdown {b} in {who}:"); print("".join(f"   [{c} rc={rc}] " + "; ".join(l for l in (o + e).splitlines() if not l.endswith("finished") and "traces" not in l and "requests" not in l) + "\n" for c, rc, o, e in got)); show("  no detail", "SECRET" in str(got), False)
