import json,glob,os
def a(x): return x['value'] if x['kind']!='API' else x['call']['method'][:4]+x['call']['path']+json.dumps({k:v for k,v in (x['call'].get('body')or{}).items() if k in('done_bucket_id','default_bucket_id','filters','limit','repeat_after','repeat_mode','task_id','done')})[:110]
for d in sorted(glob.glob('runs/stageB/main/k4_*')):
    ev=[json.loads(l) for l in open(d+'/events.jsonl')]
    if ev[-1]['data']['decided_by']=='playbook': continue
    print('##',os.path.basename(d)[:15],ev[-1]['data']['verdict'])
    for e in ev:
        if e['type']=='experiment':
            r=e['data']['result']
            print('  ',e['data']['tool'],r['experiment_id'],'paid' if r['charged'] else 'free','present' if r['symptom_present'] else 'ABSENT' if r['symptom_present'] is False else 'null',[a(x) for x in r['actions']],r['hypothesis_status'],(r['error'] or '')[:110])
        if e['type']=='gate_feedback': print('   == gate',e['data']['feedback']['accepted'],e['data']['feedback']['failed'])
