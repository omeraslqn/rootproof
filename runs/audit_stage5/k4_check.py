"""Own look at K4 (no src, no tally.py): did the symptom check still say 'present' after a real cure?"""
import json, glob, re
from pathlib import Path
B=Path('runs/stage4/main'); rd=lambda p:[json.loads(l) for l in open(p)]
T={"qvte":"SOFTWARE_BUG","hzmo":"MISCONFIGURATION","wkdu":"TWO_CAUSES","rbyo":"SOFTWARE_BUG","nfgi":"MISCONFIGURATION"}
def cure(c,acts):  # does the set of actions contain the remedy the gate accepts in this world?
    v=any(a['kind']=='VERSION' and a['value']=='2.4.0' for a in acts); api=[a['call'] for a in acts if a['kind']=='API']
    if c in('qvte','rbyo'): return v
    if c=='nfgi': return any((k['body'] or {}).get('timezone')=='America/New_York' for k in api)
    if c=='hzmo': return any(re.search(r'/buckets/(8|10)/tasks$',k['path']) for k in api)
    if c=='wkdu': return v and any((k['body'] or {}).get('identifier')=='WRF' for k in api)
tot=[0,0,0,0]; unused=[]
for d in sorted(B.glob('k4_*')):
    c=d.name.split('-')[1][:4]; ev=rd(d/'events.jsonl'); end=ev[-1]['data']; win=end['verdict']==T[c]
    n=end['counts']['experiments']; tot[0 if win else 1]+=n
    if not win: unused.append(10-n)
    chk=None; out=[]
    for i,x in enumerate(ev,1):
        if x['type']=='prediction': p=x['data']
        if x['type']=='experiment':
            r=x['data']['result']
            if p.get('check') and p['tool']=='check_symptom' and r['symptom_present'] is not None: chk=json.dumps(p['check']['present_when'])+' '+'|'.join(s['method']+' '+s['path'][:40] for s in p['check']['steps'])
            if r['actions'] and cure(c,r['actions']) and r['symptom_present'] is not None: out.append((f'L{i}','STILL PRESENT' if r['symptom_present'] else 'gone'))
    props=[]
    for i,x in enumerate(ev,1):
        if x['type']=='proposal': v=(x['data'].get('proposal') or {}).get('verdict')
        if x['type']=='gate': props.append((f'L{i}',v,[(k['code'],k['detail'][:120]) for k in x['data']['result']['checks'] if not k['passed']]))
    st=[x for x in ev if x['type']=='experiment'][-1]['data']['result']['hypothesis_status']
    print('WIN ' if win else 'LOSS',d.name[8:15],'exp',n,'calls',end['llm']['calls'],'real cure tried:',out); print('    last check',(chk or '')[:330]); print('    proposals',props,'| right verdict proposed:',any(v==T[c] for _,v,_ in props)); 
    if not win: print('    status',st)
print('experiments wins/losses',tot[:2],'unused in losses',unused,sum(unused))
c={}
for d in B.glob('k4_*'):
    for x in rd(d/'llm.jsonl'): k=x['request'].get('tool_choice'); c[str(k)]=c.get(str(k),0)+1
print('k4 tool_choice',c)
n=sum(1 for d in B.glob('k4_*') for x in rd(d/'events.jsonl') if x['type']=='proposal' and x['data'].get('unverified_draft_reply')); print('k4 drafts',n)
