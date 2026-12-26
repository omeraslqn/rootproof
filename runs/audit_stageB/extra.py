import json,runpy,io,contextlib
from collections import Counter
b=io.StringIO()
with contextlib.redirect_stdout(b): g=runpy.run_path('runs/audit_stageB/count.py')
runs,claim,rd=g['runs'],g['claim'],g['rd']; name=lambda x:x['d'].name.rsplit('_',1)[0]
by={x['d'].name:x for x in runs}
for k in('k4','k3b'):
    X=[x for x in runs if x['arm']==k and x['st']=='completed' and x['end']['decided_by']=='arm']
    J={'FORM','MEASUREMENT','HYPOTHESIS'}
    measured=lambda p:p['fb'] and not p['fb']['accepted'] and not set(p['fb']['failed'])<=J
    print(k,'completed runs: wrong claims rejected',sum(claim(x['case'],p)=='wrong' and not p['fb']['accepted'] for x in X for p in x['props']),'of them after measuring',sum(claim(x['case'],p)=='wrong' and bool(measured(p)) for x in X for p in x['props']),'in runs',len({name(x) for x in X for p in x['props'] if claim(x['case'],p)=='wrong'}),Counter(x['case'] for x in X if any(claim(x['case'],p)=='wrong' for p in x['props'])))
    print('   first claim wrong',Counter(x['case'] for x in X if x['props'] and claim(x['case'],x['props'][0])=='wrong'))
    print('   listed right claim made but run not right:',[(name(x),[(p['fb']['failed']) for p in x['props'] if claim(x['case'],p)=='right']) for x in X if any(claim(x['case'],p)=='right' for p in x['props']) and not any(p['fb']['accepted'] and claim(x['case'],p)=='right' for p in x['props'])])
    print('   own statement per right run used first proposal:',sum(claim(x['case'],x['props'][0])=='right' and x['props'][0]['fb']['accepted'] for x in X if x['props']))
    print('   tokens max per run',max(sum((r.get('tokens')or{}).get('total')or 0 for r in x['llm']) for x in X),'calls cap reached',sum(x['end']['llm']['cap_reached'] for x in X),'experiments',sum(x['end']['counts']['experiments'] for x in X),'at 10:',sum(x['end']['counts']['experiments']>=10 for x in X))
bad=[]
for x in runs:
    rt=x['start'].get('route')
    if x['arm']!='k1':
        t=by[rt['playbook_run']]
        dec=any(p['fb']['accepted'] and p['v'] in g['DEF'] for p in t['props'])
        if (t['case'],t['r'])!=(x['case'],x['r']) or t['arm']!='k1' or dec!=rt['playbook_decided'] or t['ev'][-1]['ts']>x['ev'][0]['ts'] or bool(x['llm'])==dec: bad.append(name(x))
print('router faults',bad)
tr=[]
for x in runs:
    if x['llm']:
        sp=x['end']['trace']['spans']; ok=sum(r['status']==200 for r in x['llm']); c=[t for t in rd(x['d']/'trace_checks.jsonl') if t['confirmed']]
        ids=len({t['trace_id'] for t in c}|{x['end']['trace']['trace_id']})
        calls=sum(len((r['response']['choices'][0]['message'].get('tool_calls')or[])) for r in x['llm'] if r['status']==200)
        tr.append((name(x),sum(s.startswith('llm') for s in sp)-ok,c[0]['spans_expected']-len(sp),any(c[0]['missing_spans'].values()),ids,calls-sum(s.startswith('tool') for s in sp)))
print('trace: model span gaps',[t for t in tr if t[1] or t[2] or t[3] or t[4]!=1]); print('tool calls without own span:',sum(t[5]>0 for t in tr),'runs,',sum(t[5] for t in tr),'calls',Counter(t[0][:3] for t in tr if t[5]>0))
acc=0;fail=[]
for x in runs:
    if x['end'].get('decided_by')!='arm': continue
    for e in x['ev']:
        if e['type']=='gate' and e['data']['accepted'] and e['data']['result']['proposed'] in g['DEF']:
            acc+=1; r=e['data']['result']; c={k['code']:k['passed'] for k in r['checks']}
            if not all(c.values()) or not c.get('DATA') or not c.get('HEALTHY') or r['changed_fields']: fail.append(name(x))
print('accepted definite',acc,'with DATA/HEALTHY not passed or unwanted fields',fail)
rep=[x for x in runs if x['llm']]; print('models',Counter((r['request']['model'],r['request'].get('reasoning_effort')) for x in rep for r in x['llm']),'temperature set',any('temperature' in r['request'] for x in rep for r in x['llm']))
import re
SYS=[json.dumps(x['llm'][0]['request']) for x in rep]; W=g['TR']
print('root cause names or docs path in requests',sum(any(w['root_cause'] in s for w in W.values()) or 'docs/' in s for s in SYS),'issue-number-like',sum(bool(re.search(r'issues?/\d+|#\d{3,}',s)) for s in SYS))
