"""Auditor: what differs between k3b and k4, and case words in fixed texts. Prints counts and words, no model."""
import sys, json, re, subprocess; sys.path[:0]=["src","tests"]
from arms import k3b,k4,common
from arm_support.case_files import load_cases
from toolbox import tool_definitions
from toolbox.leakscan import scan
import ast
texts=" ".join([*k3b.PROMPTS.values(),*k4.PROMPTS.values(),json.dumps(tool_definitions(),ensure_ascii=False)])
low=texts.lower()
cs=load_cases(); cs=cs.values() if isinstance(cs,dict) else cs
strings=set()
def walk(v):
    if isinstance(v,dict): [walk(x) for x in v.values()]
    elif isinstance(v,(list,tuple)): [walk(x) for x in v]
    elif isinstance(v,str) and len(v)>=4: strings.add(v)
for c in cs: walk(dict(c.state)); walk(list(c.customer_facts)); walk(c.complaint)
print("case strings found literally in prompts:",sorted(s for s in strings if s.lower() in low)[:40])
print("case ids / issue numbers:",re.findall(r"qvte|hzmo|wkdu|rbyo|nfgi|#\d+|issue",low))
print("complaint-domain words:",{w:len(re.findall(w,low)) for w in ("timezone","time zone","412","limit","identifier","doing","done_bucket","due_date","new_york","kanban","index")})
print("knowledge shared:",k3b.PROMPTS["system"].startswith(common.KNOWLEDGE) and k4.PROMPTS["system"].startswith(common.KNOWLEDGE))
print("scan without docs:",scan({**k3b.PROMPTS,**k4.PROMPTS},case_text=False))
old=subprocess.run(["git","show","dondurma-1:src/core/api_reference.py"],capture_output=True,text=True).stdout
print("API reference unchanged since dondurma-1:",old==open("src/core/api_reference.py").read())
