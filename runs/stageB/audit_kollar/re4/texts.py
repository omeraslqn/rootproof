import json,hashlib,sys
from arms import k2,k3,k3b,k4
from toolbox import tool_definitions
from runner.policy import POLICIES
h=lambda x:hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()[:12]
for a in (k2,k3,k3b,k4): print(a.__name__,h(a.PROMPTS))
for d in tool_definitions(): print(d["function"]["name"],h(d))
print("policies",h(repr(POLICIES)))
