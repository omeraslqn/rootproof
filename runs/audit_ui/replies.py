import json,sys,difflib
from pathlib import Path
from core.record import from_json
from core.types import Proposal,GateResult
from runner.__main__ import all_worlds,heldout_worlds
from runner.reply import support_reply
from toolbox import prepare
W={**all_worlds(),**heldout_worlds()}
rd=lambda p:[json.loads(l) for l in open(p)]
todo={}
for b in('stageB','stage4'):
    for d in sorted(Path('runs',b,'main').glob('k[134]*_*_r*_*')):
        if not (d/'gate.jsonl').exists(): continue
        r=json.load(open(d/'result.json'))
        if r['verdict'] in(None,'NOT_PROVEN'): continue
        g=rd(d/'gate.jsonl'); i=max(n for n,x in enumerate(g) if x['type']=='gate_start')
        res=[x for x in g[i:] if x['type']=='gate_result'][-1]['data']['result']
        todo.setdefault(d.name.split('_')[1],[]).append((d.name,g[i]['data']['proposal'],res,r['reply']))
for c,runs in todo.items():
    lab,case=prepare(W[c])
    try:
        seen=set()
        for name,p,res,old in runs:
            new=support_reply(case,from_json(Proposal,p),from_json(GateResult,res))
            diff=[l for l in difflib.unified_diff(old.splitlines(),new.splitlines(),lineterm='',n=0) if not l.startswith(('---','+++','@@'))]
            print('##',name); 
            if new in seen: print('   same as above'); continue
            seen.add(new)
            print('  measured',json.dumps({k:v for k,v in res['remedy_changes'].items() if not k.endswith(('.cards','.shown'))},ensure_ascii=False)[:700],'spare',len(res['spare_actions']),res['durability'])
            print('\n'.join('   '+l for l in diff)); 
    finally: lab.close()
