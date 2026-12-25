"""Auditor: k3b and k4 on the same scripted proposals (fake toolbox and fake model)."""
import sys, json; sys.path[:0]=["src","tests"]
from arm_support.fake_llm import FakeLLM, reply
from arm_support.fake_toolbox import FakeToolbox, demo_case
from arms import k3b, k4
from core import BudgetExceeded
from runner.policy import POLICIES
def go(name, arm, replies, **k):
    p=POLICIES[name]; t=FakeToolbox(demo_case(),experiments=p.experiments,proposals=2,investigates=p.experiments>0,form_repairs=p.form_repairs,**k)
    l=FakeLLM(t,replies,p.llm_calls); end="returned"
    try: arm.run(t.case,t,l)
    except BudgetExceeded as e: end="cap"
    except IndexError: end="wants more replies"
    print(f"  {name}: {end}, model calls {len(l.requests)}, proposals {t.budget.proposals}, accepted {t.accepted and t.accepted.verdict.value}, experiments {t.budget.experiments}, tools offered {sorted({len(r['tools']) for r in l.requests})}")
    return t,l
H=lambda i,v,a:{"id":i,"statement":"s","implies":v,"remedy":{"actions":[a]}}
B=H("h1","SOFTWARE_BUG",{"kind":"VERSION","value":"1.1.0"}); C=H("h2","MISCONFIGURATION",{"kind":"SERVER_SETTING","name":"service.example","value":"false"})
G={"verdict":"SOFTWARE_BUG","hypotheses":[B,C],"chosen_id":"h1","rival_id":"h2","draft_reply":"x"}
NP={"verdict":"NOT_PROVEN","draft_reply":"x"}; BAD={**G,"chosen_id":"h9"}
call=lambda *a:reply(calls=[("propose_verdict",x) for x in a])
CASES={"NOT_PROVEN as a call":[call(NP)],"NOT_PROVEN as text":[reply(json.dumps(NP)),call(NP)],
 "short NOT_PROVEN without draft":[call({"verdict":"NOT_PROVEN"})],
 "always malformed":[call(BAD)]*25,"text only":[reply("hm")]*25,
 "two in one reply":[call(BAD,BAD)]*25,"ids only (no hypotheses)":[call({"verdict":"SOFTWARE_BUG","chosen_id":"h1","rival_id":"h2"})]*25,
 "tries an experiment or a read":[reply(calls=[("read_state",{"path":"/user"})])]*25}
for n,r in CASES.items():
    print(n); go("k3b",k3b,list(r)); go("k4",k4,list(r))
