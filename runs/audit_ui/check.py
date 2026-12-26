"""Independent recount of every shown recording from the raw files (no ui.view helper used for the truth side)."""
import json,sys
from collections import Counter
from pathlib import Path
D=json.load(open(sys.argv[1]))
def rd(p): return [json.loads(l) for l in open(p)] if Path(p).exists() else []
bad=Counter(); n=Counter(); notes=[]
def cmp(run,what,shown,raw):
    n[what]+=1
    if shown!=raw: bad[what]+=1; notes.append((run,what,shown,raw))
for name,s in D.items():
    fs=[None if f=='None' else Path(f) for f in s['_f']]
    evs=[rd(f/'events.jsonl') if f else [] for f in fs]; ends=[next((e['data'] for e in reversed(v) if e['type']=='end'),None) for v in evs]
    last=ends[1] or ends[0]; o=s['outcome']; u=s['usage']
    cmp(name,'verdict',o['verdict'],last['verdict'])
    cmp(name,'reply',o['reply'],json.load(open((fs[1] or fs[0])/'result.json'))['reply'])
    E=[e for e in ends if e]
    cmp(name,'seconds',u['seconds'],round(sum(e['seconds'] for e in E),1))
    llm=[e for v in evs for e in v if e['type']=='llm']
    cmp(name,'model_calls',u['model_calls'],len(llm))
    cmp(name,'tokens',u['tokens'],sum((e['data'].get('tokens') or {}).get('total') or 0 for e in llm))
    raw_exp=[(('agent' if v is evs[1] else 'playbook'),e) for v in evs for e in v if e['type']=='experiment']
    sh_exp=[i for i in s['items'] if i['kind']=='experiment']
    cmp(name,'experiment steps',len(sh_exp),len(raw_exp))
    ran=0
    for i,(st,e) in zip(sh_exp,raw_exp):
        r=e['data']['result']; back='Nothing was run' in (r['error'] or ''); ran+=not back
        want='turned_back' if back else 'unclear' if r['symptom_present'] is None else 'present' if r['symptom_present'] else 'absent'
        cmp(name,'experiment status',(i['stage'],i['status']),(st,want))
    cmp(name,'experiments',u['experiments'],ran)
    gc=[g for f in fs if f for g in rd(f/'gate.jsonl') if g['type']=='gate_copy']
    cmp(name,'gate copies',u['gate_copies'],len(gc))
    gr=[e for v in evs for e in v if e['type']=='gate']; fb=[e for v in evs for e in v if e['type']=='gate_feedback' ]
    shg=[i for i in s['items'] if i['kind']=='gate']
    rawg=[]
    for v in evs:
        cur=None;prop=None
        for e in v:
            if e['type']=='proposal': prop=e['data'];cur=None
            if e['type']=='gate':cur=e['data']
            if e['type']=='gate_feedback':
                f=e['data']['feedback']
                p=(prop.get('proposal') or {}).get('verdict') or prop.get('claimed_verdict')
                if cur and cur['result']['checks'] or not f['accepted']: rawg.append((f['accepted'],[(c['code'],c['passed']) for c in cur['result']['checks']] if cur else []))
    cmp(name,'gate rounds',[(i['status']=='accepted',[(c['code'],c['passed']) for c in i['checks']]) for i in shg],rawg)
    # order in time
    for st in('playbook','agent'):
        at=[i['at'] for i in s['items'] if i['stage']==st and i['at'] is not None]; cmp(name,'order',at,sorted(at))
    ev=o['evidence']
    if ev:
        acc=next(e['data'] for v in evs for e in v if e['type']=='gate' and e['data']['accepted'])
        gf=next(f for f,v in zip(fs,evs) if f and any(e['type']=='gate' and e['data']['accepted'] for e in v))
        cs=[g['data'] for g in rd(gf/'gate.jsonl') if g['type']=='gate_copy']
        cmp(name,'n checks',(ev['checks'],all(c['passed'] for c in acc['result']['checks'])),(len(acc['result']['checks']),True))
        for col,tr in(('Untouched','baseline'),('With the fix','remedy'),('Rival fix','rival'),('Updated only','version'),('Restarted only','restart')):
            c=next((c for c in ev['columns'] if col.lower() in c['name'].lower()),None)
            ps=[x['probe'] for x in cs if x['trial']==tr and x.get('probe') and not x.get('clock')]
            if c is None: cmp(name,'column '+col,None,None if not ps else 'missing'); continue
            r=(len(ps),sum(p['symptom_present'] for p in ps),sum(p['goal_achieved'] for p in ps),sum(p['healthy_ok'] for p in ps))
            if not ps: notes.append((name,'column by equal action',c['name'],[x['trial'] for x in cs][:0])); continue
            cmp(name,'column '+col,(c['copies'],c['problem'],c['goal'],c['healthy']),r)
    t=s['trace']; rt=last.get('trace') or {}
    if t:
        ch=rd(fs[1]/'trace_checks.jsonl'); cmp(name,'trace',(t['id'],t['spans'],t['confirmed'],t['target']),(rt['trace_id'],len(rt['spans']),any(c['confirmed'] for c in ch),rt['target']))
    else: cmp(name,'no trace',(rt or {}).get('trace_id'),None)
    if any(e['data'].get('error') for e in llm): notes.append((name,'llm error',0,0))
print(dict(n)); print('MISMATCH',dict(bad))
for x in notes[:60]: print(str(x)[:600])
