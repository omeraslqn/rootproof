import json,sys,tempfile
from pathlib import Path
from types import SimpleNamespace as N
from concurrent.futures import ThreadPoolExecutor
from runner.__main__ import all_worlds
from toolbox import prepare, ArmToolbox, tool_definitions
from core import Budget, RunRecord, BudgetExceeded
from arms import k4
from runner.quota import TOKENS_PER_MINUTE
from runner.llm import OUTPUT_ALLOWANCE
lab,case=prepare(all_worlds()["case-wkdu"])
path=max(case.state,key=lambda p:len(json.dumps(case.state[p])))
class LLM:
    tool_definitions=tool_definitions()
    def __init__(s,t,w): s.t,s.w,s.left,s.big=t,w,25,[]
    @property
    def calls_left(s): return s.left
    def chat(s,m,tools=None,tool_choice=None):
        if not s.left: raise BudgetExceeded("cap")
        s.left-=1
        s.big.append(len(json.dumps({"messages":m,"tools":tools}).encode())//3+OUTPUT_ALLOWANCE)
        c=[N(id=f"c{s.left}_{i}",name="read_state",arguments={"path":path},raw_arguments=json.dumps({"path":path})) for i in range(s.w)]
        return N(message={"role":"assistant","content":"","tool_calls":[{"id":x.id,"type":"function","function":{"name":x.name,"arguments":x.raw_arguments}} for x in c]},text="",tool_calls=c)
    def run_tool(s,c): return json.dumps(s.t.call(c.name,c.arguments),ensure_ascii=False)
def go(w):
    d=Path(tempfile.mkdtemp())
    t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(10,2),events=RunRecord(d/"e"),raw=RunRecord(d/"r"))
    l=LLM(t,w)
    try: k4.run(case,t,l)
    except BudgetExceeded: pass
    return w,len(l.big),max(l.big),max(l.big)<=TOKENS_PER_MINUTE
with ThreadPoolExecutor(3) as p:
    for r in p.map(go,(17,25,40,60,100)): print(*r)
lab.close()
