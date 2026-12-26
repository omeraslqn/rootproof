"""Independent count of the stage B main run. Written before the totals were opened, from the
wording of docs/ASAMA_B_PROTOKOL.md version 7. Imports nothing from src/."""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
B=Path(sys.argv[1] if len(sys.argv)>1 else 'runs/stageB/main')
TR=json.load(open('src/scorer/heldout_truth.json'))['worlds']
RUL=json.load(open('runs/stageB/rulings.json'))
DEF={'MISCONFIGURATION','SOFTWARE_BUG','TWO_CAUSES'}
rd=lambda p:[json.loads(l) for l in open(p)] if p.exists() else []
def comp(a):
    if a['kind']=='VERSION': return 'version'
    if a['kind']=='SERVER_SETTING': return 'server:'+a['name']
    return a['call']['path'].split('?')[0].rstrip('/')
def fits(a,al):
    if a['kind']!='API':
        v=(a['value'] or '').strip(); v=v[1:] if a['kind']=='VERSION' and v[:1]=='v' else v
        return v in al['value']
    c=a['call']; b=c.get('body') or {}
    same=lambda x,y:type(x) is type(y) and x==y or (not isinstance(x,bool) and not isinstance(y,bool) and x==y)
    return ('path' not in al or c['path'].split('?')[0].rstrip('/') in al['path']) and \
      ('method' not in al or c['method'] in al['method']) and \
      all(k in b and any(same(b[k],v) for v in vs) for k,vs in al.get('body',{}).items())
def listed(case,acts):
    """Every action fits a part of one accepted remedy, and every part of it is used."""
    for rem in TR[case]['remedies']:
        used=set(); ok=bool(acts)
        for a in acts:
            hit=[p for p,al in rem.items() if (p.startswith('api:'))==(a['kind']=='API')
                 and (a['kind']=='API' or p==comp(a)) and fits(a,al)]
            if not hit: ok=False;break
            used|=set(hit)
        if ok and used==set(rem): return True
    return False
runs=[]
for d in sorted(B.glob('*_r*_*')):
    if not d.is_dir(): continue
    arm,case,r,stamp=d.name.rsplit('_',3); ev=rd(d/'events.jsonl'); llm=rd(d/'llm.jsonl')
    end=ev[-1]['data'] if ev[-1]['type']=='end' else None
    props=[]
    for e in ev:
        if e['type']=='proposal':
            p=e['data'].get('proposal') or {}; v=p.get('verdict') if isinstance(p,dict) else None
            hs=(p.get('hypotheses') or []) if isinstance(p,dict) else []
            ch=next((h for h in hs if h.get('id')==p.get('chosen_id')),None)
            props.append(dict(n=e['data'].get('number'),v=v,acts=(ch or {}).get('remedy',{}).get('actions',[]) if v in DEF and ch else [],fb=None))
        if e['type']=='gate_feedback' and props: props[-1]['fb']=e['data']['feedback']
    runs.append(dict(d=d,arm=arm,case=case,r=int(r[1:]),ev=ev,end=end,st=end['status'] if end else 'crashed',props=props,llm=llm,start=ev[0]['data']))
def claim(case,p):
    if p['v'] not in DEF: return 'none'
    if p['v']!=TR[case]['verdict']: return 'wrong'
    return 'right' if listed(case,p['acts']) else 'offlist'
def one(arm,c,r):
    ok=[x for x in runs if (x['arm'],x['case'],x['r'])==(arm,c,r) and x['st']=='completed']
    assert len(ok)<=1,('two completed',arm,c,r); return ok[0] if ok else None
def reached(x):
    """What reached the user, by the gate's own record of this run or of the shared table run."""
    if x['end'].get('decided_by')=='playbook':
        x=next(y for y in runs if y['d'].name==x['end']['playbook_run'])
    acc=[p for p in x['props'] if p['fb'] and p['fb']['accepted']]
    return next(((claim(x['case'],p),p) for p in acc if p['v'] in DEF),('none',None))
A={'T':'k1','U':'k4','C':'k3b'}; cases=list(TR); firm=[c for c in cases if TR[c]['verdict'] in DEF]; np=[c for c in cases if c not in firm]
def right(a,c,r):
    x=one(A[a],c,r)
    if x is None or one('k1',c,r) is None: return None
    k=reached(x)[0]
    return k=='right' if c in firm else k=='none'
print('folders',len(runs),Counter((x['arm'],x['st']) for x in runs)); print('missing',[(a,c,r) for a in A for c in cases for r in(1,2,3) if one(A[a],c,r) is None])
tab={a:{c:sum(right(a,c,r) is True for r in(1,2,3)) for c in cases} for a in A}
for a in A: print(a,'right',sum(tab[a].values()),'/24 | firm',sum(tab[a][c] for c in firm),'/18 | NOT_PROVEN',sum(tab[a][c] for c in np),'/6')
print('world      truth              in   T U C')
for c in cases: print(c,TR[c]['verdict'].ljust(18),'in ' if TR[c]['inside_playbook'] else 'out',*(tab[a][c] for a in A))
bad=[(x['d'].name,p['v'],claim(x['case'],p)) for x in runs for p in x['props'] if p['fb'] and p['fb']['accepted'] and claim(x['case'],p) in('wrong','offlist')]
print('accepted wrong/offlist in any attempt',bad)
for lead,base,mr,mw in(('U','T',8,3),('U','C',4,2),('C','T',8,3)):
    df={c:tab[lead][c]-tab[base][c] for c in firm}; ah=[c for c in firm if df[c]>=2]; be=[c for c in firm if df[c]<=-2]
    print(f'{lead}-{base}',sum(df.values()),'runs (need',mr,'); worlds ahead by 2+:',len(ah),'(need',mw,')',[(c,TR[c]['verdict']) for c in ah],'behind by 2+:',be,'causes ahead',len({TR[c]['root_cause'] for c in ah}))
print('always 2.4.0 on outside bugs',3*sum(TR[c]['verdict']=='SOFTWARE_BUG' and not TR[c]['inside_playbook'] for c in cases))
for a,k in A.items():
    X=[x for x in runs if x['arm']==k and x['end'] and x['end'].get('decided_by')!='playbook']
    P=[(x,p,claim(x['case'],p)) for x in X for p in x['props']]
    rej=[(x,p,c) for x,p,c in P if not(p['fb'] and p['fb']['accepted'])]
    print(a,'own runs',len(X),'proposals',len(P),Counter(c for _,_,c in P),'| rejected',Counter(c for _,_,c in rej),'| runs with a rejected wrong/offlist claim',len({x['d'].name for x,p,c in rej if c in('wrong','offlist')}))
    first=Counter(claim(x['case'],x['props'][0]) if x['props'] else 'no proposal' for x in X); print('   first proposals',first,'| rejection codes',Counter(str(f) for _,p,_ in rej for f in((p['fb'] or {}).get('failed') or ['?'])))
    L=[x for x in runs if x['arm']==k]
    print('   requests',sum(len(x['llm']) for x in L),'tokens',sum(((r.get('tokens') or {}).get('total') or 0) for x in L for r in x['llm']),'status',Counter(r['status'] for x in L for r in x['llm']))
print('router: decided',Counter((x['arm'],x['end'].get('decided_by')) for x in runs if x['end'] and x['arm']!='k1'))
hand=[(c,r) for c in cases for r in(1,2,3) if (k:=one('k1',c,r)) and reached(k)[1] is None]
print('handed over',len(hand),Counter(c for c,_ in hand),'table ended',Counter((one('k1',c,r)['end']['reason'][:50],len(one('k1',c,r)['props'])) for c,r in hand))
for a in 'UC': print('  after hand-over',a,Counter(('firm' if c in firm else 'NP',str(right(a,c,r))) for c,r in hand))
for a in 'UC':
    print('  NOT_PROVEN worlds, how it ended',a,Counter((x['end']['reason'][:60],any(p['v']=='NOT_PROVEN' and p['fb'] and p['fb']['accepted'] for p in x['props'])) for c in np for r in(1,2,3) if (x:=one(A[a],c,r))))
mod=[x for x in runs if x['llm']]
print('model runs',len(mod),'trace confirmed cloud',sum(any(t['confirmed'] and t['target']=='cloud' for t in rd(x['d']/'trace_checks.jsonl')) for x in mod))
print('seed changed',sum(x['end']['seed_sha256_after']!=x['start']['seed_sha256'] for x in runs if x['end']),'leak lists not empty',[(x['d'].name,x['end']['leaks']) for x in runs if x['end'] and x['end'].get('leaks')])
print('engine/commit',Counter((x['start']['frozen']['engine_sha256'][:12],x['start']['commit'][:7],x['start']['uncommitted_source']) for x in runs))
print('failed attempts',[(x['d'].name,x['st'],x['end'] and x['end']['reason'][:300],[p['v'] for p in x['props']]) for x in runs if x['st']!='completed'])
F=Counter();FA=[]
for d in sorted((B/'fakes').glob('*_r*_*')):
    e=rd(d/'events.jsonl'); s=e[0]['data']; n='new' if s['case_id'] in TR else 'old'; F[(n,e[-1]['data']['status'],e[-1]['data'].get('accepted'))]+=1
    if e[-1]['data'].get('accepted'): FA.append(d.name)
print('fakes',dict(F),'accepted',FA)
