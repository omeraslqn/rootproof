"""Recompute published numbers from raw HTTP records, not from the stored results."""
import json,glob,collections
from pathlib import Path
R=Path('/Users/user/devpost/runs/stage1'); 
# --- index/date
D=R/'index_date/20261222T220652Z'; S=json.load(open(D/'summary.json')); bad=[];n=0;C=collections.OrderedDict();clocks=collections.defaultdict(set)
for s in S:
    if 'skipped' in s or 'error' in s: bad.append(('err',s.get('world'),s.get('cell'))); continue
    n+=1; f=D/s['world']/('rep%d'%s['rep'])/(s['cell']+'.jsonl'); rec=[json.loads(l) for l in open(f)]
    last=rec[-1]; 
    if {k:v for k,v in s.items() if k not in('world','rep','cell')}!={k:v for k,v in last.items() if k!='event'}: bad.append(('mismatch',str(f)))
    # raw: first list query after phase 'after'
    ph=None;hit=None;goal=[]
    for r in rec:
        if r.get('event')=='phase':
            ph=r['name']; clocks[s['world']].add((r['server_clock'] or '')[5:22])
        if 'path' in r and '/tasks?sort_by' in r['path'] and r['method']=='GET':
            if ph=='after' and hit is None: hit=r['response']
    if s['world'].startswith('index'):
        num=['#%d'%t['index'] if t.get('identifier','') in('','-%d'%t['index']) else t['identifier'] for t in hit]
        b=[x for x in num if x[0]=='#']; got=(len(hit),len(b),bool(b),s['goal'],(s.get('extra') or {}).get('new_tasks'),(s.get('extra') or {}).get('symptom_returned'))
        if (len(hit),b)!=(s['after']['rows'],s['after']['bare']): bad.append(('raw',str(f)))
    else:
        t=sorted(x['title'] for x in hit); got=('Call the venue' not in t,s['goal']['exact'],len(t))
        if t!=s['after']['listed'] or got[0]!=s['after']['symptom']: bad.append(('raw',str(f)))
    C.setdefault((s['world'],s['cell']),[]).append((got,s['healthy']))
print('index_date cells',n,'problems',bad)
for k,v in C.items(): print(k,'x%d'%len(v),'same' if len(set(map(str,v)))==1 else 'DIFF',v[0])
for k,v in clocks.items(): print(k,sorted(v)[:2],sorted(v)[-1])
jf=len(glob.glob(str(D/'*/rep*/*.jsonl'))); print('jsonl files',jf)
# --- limit
D=R/'limit/20261222T220522Z'; S=json.load(open(D/'summary.json')); bad=[];C=collections.OrderedDict()
for s in S:
    f=D/('%s_%s_r%d.json'%(s['world'],s['trial'],s['repeat'])); x=json.load(open(f)); rec=x.pop('records')
    if x!=s: bad.append(('mismatch',f.name))
    if 'error' in s: bad.append(('error',f.name)); continue
    mv=[r for r in rec if r['method']=='POST' and r['path'].endswith('/tasks') and '/buckets/' in r['path']]
    # probe: rule steps are consecutive moves; compare raw statuses of the tail
    st=[m['status'] for m in mv]; want=[s['after']['status']]+[q['status'] for q in s['limit_rule']['steps']]+s['healthy']['statuses']
    if st[-len(want):]!=want: bad.append(('raw moves',f.name,st,want))
    C.setdefault((s['world'],s['trial']),[]).append((s['probe']['symptom_present'],s['probe']['goal_achieved'],s['limit_rule']['refused_at'],s['probe']['rule_intact'],s['probe']['healthy_ok'],len(s['damaged_content']),s['column_rows_in_db_at_end']))
print('limit trials',len(S),'problems',bad)
for k,v in C.items(): print(k,'x%d'%len(v),'same' if len(set(v))==1 else 'DIFF',v[0])
B=json.load(open(D/'breaks.json')); print('breaks',len(B),sum(b['noticed'] for b in B),'alarms',sum(bool(b['alarms_without_change']) for b in B))
for d in ('20261222T215533Z','20261222T215742Z','20261222T220303Z','20261222T215334Z','20261222T215309Z'):
    p=R/'limit'/d/'summary.json'
    if p.exists(): q=json.load(open(p)); print(d,len(q),'errors',sum('error' in z for z in q))
    else: print(d,'no summary')
