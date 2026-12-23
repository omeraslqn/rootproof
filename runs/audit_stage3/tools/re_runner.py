"""Second audit: runner statuses with a stub model and scripted gates."""
import sys; sys.argv=["x"]
src=open("/Users/user/devpost/runs/audit_stage3/tools/runner_audit.py").read().split("# 429 in run 2")[0]
exec(src)
from dataclasses import replace
import runner.batch as rb
print("retry window start")
GATE={"seq":[]}
class CodeG:
    def evaluate(s,c,p,l):
        x=GATE["seq"].pop(0) if GATE["seq"] else True
        return GateResult(p.verdict,(GateCheck(CheckCode.MEASUREMENT if x is None else CheckCode.GOAL,bool(x)),))
FakeGate.evaluate=CodeG.evaluate
NP=Proposal(Verdict.NOT_PROVEN)
def last(out,arm):
    r=attempts(T/out)[Slot(arm,"case-rbyo",1)]; f=r[-1]["folder"]; j=json.load(open(f/"result.json"))
    return [x["status"] for x in r],j["verdict"],"reply" if j["reply"] else "no reply",j["reason"][:60]
def t(name,out,arm,run,seq=(),rep=(),**k):
    GATE["seq"]=list(seq); replies[:]=list(rep); d,_=go(out,arm,run,**k); print(name,"|",last(out,arm),"| quota_left",d)
def k3(case,tools,llm): llm.chat([]); tools.propose_verdict(PROPOSAL)
def two(case,tools,llm):
    llm.chat([])
    try:
        for _ in range(2): tools.propose_verdict(PROPOSAL)
    except BudgetExceeded: pass
def thenNP(case,tools,llm): llm.chat([]); tools.propose_verdict(PROPOSAL); tools.propose_verdict(NP)
def swallow_all(case,tools,llm):
    llm.chat([])
    for _ in range(4):
        try: tools.propose_verdict(PROPOSAL)
        except BaseException: pass
t("K3 unmeasured","g1","k3",k3,[None]); t("  rerun without flag","g1","k3",k3); t("  with --retry-failed","g1","k3",k3,retry_failed=True)
t("K4 unmeasured twice","g2","k4",two,[None,None]); t("K4 unmeasured then ok","g3","k4",two,[None,True]); t("K4 unmeasured then NOT_PROVEN","g4","k4",thenNP,[None]); t("K4 swallows aborts","g5","k4",swallow_all,[None,None,True,True])
def sw(case,tools,llm):
    try: llm.chat([])
    except Exception: pass
def swNP(case,tools,llm): sw(case,tools,llm); tools.propose_verdict(NP)
def swB(case,tools,llm):
    for _ in range(3):
        try: llm.chat([])
        except BaseException: pass
    tools.propose_verdict(NP)
def recover(case,tools,llm): sw(case,tools,llm); llm.chat([]); tools.propose_verdict(NP)
def big(case,tools,llm):
    try: llm.chat([{"role":"user","content":"x"*900000}])
    except Exception as e: print("   (arm swallowed",type(e).__name__,")")
    tools.propose_verdict(NP)
t("LLM 500 swallowed","h1","k4",sw,rep=[500]*3); t("LLM 500 then NOT_PROVEN","h2","k4",swNP,rep=[500]*3); t("429 swallowed + NOT_PROVEN","h3","k4",swB,rep=[429]); t("LLM error, then recovers","h4","k4",recover,rep=[500]*3)
t("prompt over the pace limit, swallowed","h5","k4",big)
def k2(case,tools,llm): llm.chat([]); tools.propose_verdict(replace(PROPOSAL,draft_reply="DRAFT OF THE MODEL"))
t("K2","i1","k2",k2); f=next((T/"i1").glob("k2*")); print({p.name:"DRAFT OF" in p.read_text() for p in f.iterdir()}); print(json.load(open(f/"result.json"))["reply"])
def rej(case,tools,llm): llm.chat([]); tools.propose_verdict(PROPOSAL); tools.propose_verdict(PROPOSAL)
t("K4 rejected twice","i2","k4",rej,[False,False]); print(json.load(open(next((T/"i2").glob("k4*"))/"result.json"))["reply"])
