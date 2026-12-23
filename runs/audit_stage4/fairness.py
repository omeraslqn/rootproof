import json, collections, re, glob
from pathlib import Path
B=Path('runs/stage4/main'); rd=lambda p:[json.loads(l) for l in open(p)]
print('== K3 rejected for RIVAL/ACTIONS/FORM: every check the gate ran')
for d in sorted(B.glob('k3_*')):
    for x in rd(d/'gate.jsonl'):
        if x['type']=='gate_result': print(d.name[:16],x['data']['result']['proposed'],x['data']['accepted'],[(c['code'],'ok' if c['passed'] else 'NO') for c in x['data']['result']['checks']])
print('== empty bodies in API actions the model wrote (raw responses)')
E=collections.defaultdict(collections.Counter)
def walk(n):
    if isinstance(n,dict):
        if n.get('kind')=='API':
            b=(n.get('call') or {}).get('body') if isinstance(n.get('call'),dict) else None
            yield 'empty' if not b else 'full'
        for v in n.values(): yield from walk(v)
    elif isinstance(n,list):
        for v in n: yield from walk(v)
for d in sorted(B.glob('k[234]_*')):
    for x in rd(d/'llm.jsonl'):
        if x['status']!=200: continue
        for t in x['response']['choices'][0]['message'].get('tool_calls') or []:
            a=t['function']['arguments']
            try:a=json.loads(a) if isinstance(a,str) else a
            except ValueError: E[d.name[:2]]['badjson']+=1; continue
            for k in walk(a): E[d.name[:2]][t['function']['name']+' '+k]+=1
print({k:dict(v) for k,v in E.items()})
print('== K4: refuted explanations that carry the TRUE verdict; K4 uncharged requests')
T={"case-qvte":"SOFTWARE_BUG","case-hzmo":"MISCONFIGURATION","case-wkdu":"TWO_CAUSES","case-rbyo":"SOFTWARE_BUG","case-nfgi":"MISCONFIGURATION"}
ref=json.load(open('runs/audit_stage4/refutations.json'))
tot=0; later=[]
for d in sorted(B.glob('k4_*')):
    ev=rd(d/'events.jsonl'); hyp={}; last={}
    un=sum(1 for x in ev if x['type']=='experiment' and x['data']['result'].get('charged') is False)
    c=d.name.split('_')[1]; p={}
    cured=[]
    for x in ev:
        if x['type']=='prediction':
            p=x['data']
            for h in p.get('hypotheses') or []: hyp.setdefault(h['id'],h)
        if x['type']=='experiment':
            r=x['data']['result']; last=r['hypothesis_status'] or last
            if r['symptom_present'] is False: cured.append((r['experiment_id'],[ (a['kind'],(a['call'] or {}).get('path')) for a in r['actions']]))
    rf=sorted({(hyp[i]['implies'],json.dumps(hyp[i]['remedy'],sort_keys=True)) for i,s in last.items() if s=='REFUTED' and i in hyp})
    t=[1 for v,_ in rf if v==T[c]]; tot+=len(t)
    print(d.name[:16],'uncharged',un,'refuted distinct',len(rf),'with true verdict',len(t),'experiments where symptom vanished',len(cured),cured[:6])
print('refuted with true verdict',tot)
print('== order of durations / gaps'); 
prev=None
for d in sorted(B.glob('k*_*'),key=lambda p:p.name.rsplit('_',1)[1]):
    ev=rd(d/'events.jsonl'); a,b=ev[0]['ts'],ev[-1]['ts']
    from datetime import datetime as D
    a,b=D.fromisoformat(a),D.fromisoformat(b)
    if prev and (a-prev).total_seconds()>30: print('gap before',d.name,(a-prev).total_seconds())
    if (b-a).total_seconds()>300: print('long',d.name,(b-a).total_seconds(),collections.Counter(str(x['status']) for x in rd(d/'llm.jsonl')))
    prev=b
t=re.compile(r'AIza[\w-]{30,}|Bearer\s+[\w.-]{12,}')
print('case-sensitive key shapes',sum(len(t.findall(open(p,errors='ignore').read())) for p in glob.glob('runs/stage4/**/*.*',recursive=True) if Path(p).is_file()))
