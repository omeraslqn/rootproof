"""Replay every distinct definite proposal that the gate accepted in stage 4."""
import sys,glob,json,time; sys.path[:0]=['src','scripts']
from pathlib import Path
from core import read_record, RunRecord
from core.record import from_json
from core.types import Proposal
from gate import CodeGate
from verify_gate import WORLDS
from toolbox.lab import SeededLab
from toolbox.case import build_case
seen={}
for d in sorted(glob.glob('runs/stage4/main/k*')):
    f=Path(d)/'gate.jsonl'
    if not f.exists(): continue
    for e in read_record(f):
        if e['type']=='gate_start': start=e['data']['proposal']
        if e['type']=='gate_result' and e['data']['accepted'] and start['verdict']!='NOT_PROVEN':
            hs=start['hypotheses']; case=next(w for w in WORLDS if WORLDS[w].case_id==Path(d).name[3:12])
            seen.setdefault((case,start['verdict'],json.dumps([h['remedy'] for h in hs])),(Path(d).name,start))
out=Path('runs/stage2/facts/replay_stage4'); out.mkdir(parents=True,exist_ok=True)
bad=0
for w in WORLDS:
    mine=[v for k,v in seen.items() if k[0]==w]
    if not mine: continue
    with SeededLab(WORLDS[w]) as lab, RunRecord(out/f'{w}_{int(time.time())}.jsonl') as rec:
        case=build_case(lab)
        for name,p in mine:
            r=CodeGate(lab,rec,4).evaluate(case,from_json(Proposal,p),None)
            bad+=not r.accepted
            print(w,name,p['verdict'],'ACCEPT' if r.accepted else 'reject',[c.code.value for c in r.checks if not c.passed],flush=True)
print('DONE',len(seen),'distinct,',bad,'not accepted now')
