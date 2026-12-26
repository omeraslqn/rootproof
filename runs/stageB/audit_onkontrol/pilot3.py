import json
from pathlib import Path
from collections import Counter
from runner.batch import *
from runner.batch import _frozen
from runner.policy import POLICIES
from llm.client import DEFAULT_REASONING_EFFORT, GEMINI_MODEL
import runner.quota as q
o=Path('runs/stageB/pilot3/batch'); k=attempts(o)
print('slots',len(k),'attempts',sum(map(len,k.values())),Counter(r['status'] for v in k.values() for r in v),Counter(s.arm for s in k))
print('commits',Counter((r['start']['commit'][:7],r['start']['uncommitted_source']) for v in k.values() for r in v))
print('trace',sum(trace_confirmed(r['folder']) for v in k.values() for r in v),Counter(r['start']['trace_target'] for v in k.values() for r in v))
print('http in llm.jsonl',sum(len(read_events(r['folder']/'llm.jsonl')) for v in k.values() for r in v))
L=[json.loads(l) for l in open('runs/stage3/quota/gemini-3.5-flash-lite.jsonl')]
print('ledger by day',Counter(e['day'] for e in L if e['kind']=='attempt'))
print('ledger today by batch',Counter(e['run'].split('/')[0] for e in L if e['kind']=='attempt' and e['day']=='2026-12-26'))
print('offsets',[(e['day'],e['count']) for e in L if e['kind']=='offset'])
s=Settings(Path('x'),None); s.model={"provider":"gemini","name":GEMINI_MODEL,"reasoning_effort":DEFAULT_REASONING_EFFORT}
print('model',s.model,'limits',q.CALLS_PER_MINUTE,q.TOKENS_PER_MINUTE,q.DAILY_STOP)
f=json.load(open(o/'frozen.json'))
for a in ('k1','k3b','k4'):
    now=to_json(_frozen(load_arm(a),POLICIES[a],s)); print(a,'same as pilot3',now==f['arms'].get(a),{x:now[x][:12] for x in ('prompt_sha256','arm_sha256','engine_sha256')},now['policy'])
from runner.__main__ import heldout_worlds
S=slots(('k1','k3b','k4'),heldout_worlds(),3); print('slots',len(S),Counter(x.arm for x in S),'arm order',[x.arm for x in S[:4]],'repeat order',[x.repeat for x in S[::24]])
c=Counter()
for v in k.values():
  for r in v:
    if r['start']['arm']!='k3b': continue
    for e in read_events(r['folder']/'events.jsonl'): c[e['type']]+=1
print('C events',dict(c))
