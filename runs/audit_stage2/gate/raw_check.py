"""Recompute control checks of the claimed matrix from the raw probes, not from the gate's own results."""
import json,glob,collections,re
D='runs/stage2/matrix/20261223T151649Z'; n=0; bad=[]; names=collections.Counter(); reps=collections.Counter(); neg1=collections.Counter()
for f in sorted(glob.glob(D+'/*.jsonl')):
    cop={}; name=None; prop=None
    for l in open(f):
        e=json.loads(l); x=e['data']
        if e['type']=='trial': name=x['name']
        if e['type']=='gate_start': cop=collections.defaultdict(list); prop=x['proposal']
        if e['type']=='gate_copy' and x['trial'][:9]!='arm_check' and x['trial']!='recurs' and not x.get('clock'): cop[json.dumps(x['actions'],sort_keys=True)].append(x)
        if e['type']=='gate_result':
            n+=1; names[name,x['accepted']]+=1; ck={c['code']:c['passed'] for c in x['result']['checks']}
            if not cop: continue
            sy=lambda k:[c['probe']['symptom_present'] for c in k if c.get('probe')]
            def by(pred): return next((v for v in cop.values() if pred(v[0]['actions'])),[])
            base=by(lambda a:a==[]); rs=by(lambda a:[y['kind'] for y in a]==['RESTART']); ve=by(lambda a:[y['kind'] for y in a]==['VERSION'])
            for g in (base,rs,ve): reps[len(sy(g))]+=1
            if x['accepted']:
                h={y['id']:y for y in prop['hypotheses']}['h1' if prop['chosen_id']=='h1' else prop['chosen_id']]
                rem=sorted(h['remedy']['actions'],key=lambda a:a['kind']=='VERSION'); t=cop[json.dumps(rem,sort_keys=True)]
                pr=[c['probe'] for c in t]
                ok=len(sy(base))==len(sy(rs))==len(sy(ve))==len(pr)==3 and all(sy(base)+sy(rs)) and all(sy(ve))==(prop['verdict']!='SOFTWARE_BUG') and (any(sy(ve))==(prop['verdict']!='SOFTWARE_BUG')) and all(not p['symptom_present'] and p['goal_achieved'] and p['rule_intact'] and p['healthy_ok'] for p in pr)
                if not ok: bad.append((f,name))
print(n,'decisions; control sample sizes',dict(reps),'; accepted but raw probes disagree:',bad)
print('distinct accepted',len({k for k in names if k[1]}),'distinct rejected',len({k for k in names if not k[1]}))
