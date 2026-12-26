"""Counts only; prints no id, cause, verdict of a named world or text."""
import json, re
from collections import Counter
from pathlib import Path
from scorer.truth import load_truth, load_rulings
from runner.__main__ import heldout_worlds, all_worlds
T=Path('src/scorer/heldout_truth.json')
raw=json.loads(T.read_text()); truth=load_truth(T); W=heldout_worlds()
print('top keys',sorted(raw) if len(raw)<8 else len(raw))
print('truth',len(truth),'worlds',len(W),'same ids',set(truth)==set(W),'overlap with old',len(set(W)&set(all_worlds())))
rows=raw.get('worlds',raw)
rows=list(rows.values()) if isinstance(rows,dict) else rows
print('fields',Counter(k for r in rows if isinstance(r,dict) for k in r))
for k in ('verdict','outside_playbook','outside','kind','in_playbook'):
    if any(isinstance(r,dict) and k in r for r in rows): print(k,Counter(str(r.get(k)) for r in rows))
print('root causes',len({r.get('root_cause') for r in rows}),'missing',sum(not r.get('root_cause') for r in rows))
for r in rows: pass
print('list lengths',{k:sorted(len(r[k]) for r in rows if isinstance(r.get(k),(list,dict))) for k in rows[0] if isinstance(rows[0][k],(list,dict))})
from core.world import World
d=World.__dataclass_fields__["facts"].default
print("facts declared",sum(w.facts is not d for w in W.values()),"of",len(W), "customer_facts",sum(bool(w.customer_facts) for w in W.values()),"| firm setting worlds with facts",sum(truth[c]["verdict"]=="MISCONFIGURATION" and w.facts is not d for c,w in W.items()))
print('probe present',sum(bool(getattr(w,'probe',None)) for w in W.values()))
o=[r for r in rows if not r['inside_playbook'] and r['verdict']!='NOT_PROVEN']
print('outside firm',Counter(r['verdict'] for r in o),'inside firm',sum(r['inside_playbook'] and r['verdict']!='NOT_PROVEN' for r in rows),'NOT_PROVEN inside flags',Counter(r['inside_playbook'] for r in rows if r['verdict']=='NOT_PROVEN'))
