"""Round 8: the case that re8_faults.py labelled 'arm raises an LLMError itself' really used a RuntimeError. Here with the real class."""
src=open("/Users/user/devpost/runs/audit_stage3/tools/re8_faults.py").read().split('P("## arm or model at fault')[0]
exec(src)
from llm import LLMError, QuotaExceeded
from toolbox import RunAborted
chain("arm raises LLMError after a good answer",exc(LLMError("fake"))); chain("arm raises QuotaExceeded itself",exc(QuotaExceeded("fake"))); chain("arm raises RunAborted itself",exc(RunAborted("quota","fake")))
def twice(case,tools,llm):
    try: llm.chat([])
    except Exception: pass
    llm.chat([]); tools.propose_verdict(PROPOSAL)
chain("empty answer, then the arm asks again",twice,["empty"])
srv.shutdown()
