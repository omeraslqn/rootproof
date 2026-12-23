"""Check each accepted gated reply against the gate's raw copies."""
import json, collections
from pathlib import Path
B=Path('runs/stage4/main'); rd=lambda p:[json.loads(l) for l in open(p)]
for d in sorted(B.glob('k[134]_*')):
    r=json.load(open(d/'result.json'))
    if r['verdict']=='NOT_PROVEN': continue
    g=rd(d/'gate.jsonl'); i=max(n for n,x in enumerate(g) if x['type']=='gate_start'); g=g[i:]
    res=[x for x in g if x['type']=='gate_result'][-1]['data']; assert res['accepted']
    ch=res['result']['checks']
    trials=collections.OrderedDict()
    for x in g:
        if x['type']=='gate_copy':
            q=x['data']; p=q.get('probe')
            trials.setdefault(q['trial'],[]).append(('fail:'+str(q['measurement_failed'])[:40] if q.get('measurement_failed') or not p else ''.join('TF'[not p[k]] for k in('symptom_present','goal_achieved','rule_intact','healthy_ok'))))
    print(d.name[:16],r['verdict'],'dur',res['result']['durability'],'lasting',res['result']['lasting_remedy'],'spare',len(res['result']['spare_actions']),'unwanted',res['result']['changed_fields'],'allpass',all(c['passed'] for c in ch))
    print('   checks',[c['code'] for c in ch]); print('   sym/goal/rule/healthy',{k:v for k,v in trials.items()})
    print('   changes',json.dumps(res['result']['remedy_changes'])[:420])
