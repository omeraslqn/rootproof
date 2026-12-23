"""Leak scan of all fixed text of the LLM arms, room and repo copies, plus K2 = K3."""
import sys,json; from pathlib import Path
S=Path(sys.argv[1]); sys.path[:0]=[str(S/'src')]
from toolbox.leakscan import scan, notes; from toolbox import tool_definitions
from arms import k2,k3,k4,common
import re
for a in(k2,k3,k4): print(a.__name__,'leaks',sorted(set(scan(dict(a.PROMPTS),case_text=False,docs=notes()))))
print('tools leaks',sorted(set(scan(tool_definitions(),case_text=False,docs=notes()))))
print('k2==k3',k2.PROMPTS==k3.PROMPTS,'shared start',k4.PROMPTS['system'].startswith(common.KNOWLEDGE))
t=json.dumps([k2.PROMPTS,k4.PROMPTS,tool_definitions()])
print('words of the cases found:',[w for w in('2.3.0','2.4.0','WRF','Warehouse','Doing','New York','timezone','UTC','Call the venue','10004','412','2672','2725','3181','case-') if w in t])
r=common.compact({'items':['x'*70]*300,'budget_left':1})
print('second shortening:',json.loads(common.shorten(r,1800))['items'][-1],'shown',sum(i[0]=='x' for i in json.loads(common.shorten(r,1800))['items']))
