import json
from pathlib import Path
from ui.view import build
fs=[Path(p).parent for p in """runs/pilot2/k4_case-wkdu_r1_20261223T172827504372Z/events.jsonl
runs/pilot/k4_case-hzmo_r1_20261223T074731997906Z/events.jsonl
runs/pilot/k4_case-hzmo_r1_20261223T074958331067Z/events.jsonl
runs/audit_stage3/arms/chain/faults/k4_case-wkdu_r2_20261223T070614356245Z/events.jsonl
runs/audit_stage3/arms/chain/faults/k4_case-qvte_r2_20261223T070020098070Z/events.jsonl
runs/audit_stage3/arms/chain/faults/k4_case-hzmo_r2_20261223T070252220199Z/events.jsonl
runs/audit_stage3/arms/chain/faults/k4_case-rbyo_r2_20261223T070809436840Z/events.jsonl
runs/audit_stage3/arms/chain/faults/k4_case-nfgi_r2_20261223T071007767498Z/events.jsonl""".split()]
fs+=[next(Path('runs/ui/live').glob('*dmfo/k1*'))]
fs+=list(Path('runs/stageB/main').glob('k3b*'))+list(Path('runs').glob('stage*/**/k1_*'))
n=0
for f in fs:
    end=json.loads((f/'events.jsonl').read_text().splitlines()[-1])
    e=end['data'] if end['type']=='end' else {}
    try: s=build(None,f) if f.name.startswith('k4') else build(f,None)
    except Exception as x: print('EXC',f,type(x).__name__,x); continue
    n+=1
    if e.get('status')!='completed':
        print('==',f,e.get('status'),e.get('reason'),e.get('verdict')); print('   outcome',s['outcome'],'trace',s['trace'])
        for i in s['items'][-4:]: print('    ',i['kind'],i['status'],i['title'],'=>',i['result'],i['lines'][-1:] )
print(n,'built')
