import json,glob,re
for f in sorted(glob.glob('runs/pilot/k*/')):
    print('=====',f)
    ev=[json.loads(l) for l in open(f+'events.jsonl')]
    if 'k4' in f:
      for e in ev:
        d=e['data'];t=e['type']
        if t=='llm': print('LLM',d['turn'],d.get('tokens'),d.get('tool_calls'),d.get('finish_reason'),d.get('error','')[:60])
        elif t=='experiment':
            r=d['result']; print('   EXP',d['tool'],'present',r['symptom_present'],'err',r['error'],'charged',r['charged'],r['hypothesis_status'],[c['status'] for c in r['check_responses']])
        elif t=='prediction': print('   PRED',('MALFORMED ' + json.dumps(d['malformed'])[:900]) if 'malformed' in d else [c['path']+'|'+c['op']+'|'+json.dumps(c['value'])[:60] for c in (d['check'] or {}).get('present_when',[])], [a for a in d['actions']][:3])
        elif t=='read': print('   READ',d['path'],d['response']['status'])
        elif t=='start': print('seed',d['seed_sha256'],'uncommitted',d['uncommitted_source'],d['commit'],'frozen',list(d['frozen']))
        else: print('  ',t,json.dumps(d)[:900])
    L=[json.loads(l) for l in open(f+'llm.jsonl')]
    prev=None
    for r in L:
        est=len(json.dumps(r['request']).encode())//3+4000
        print('  http',r['started_at'][11:19],r['status'],r['duration_s'],'est',est,'real',r['tokens'].get('total'),'in est ratio',round((est-4000)/r['tokens']['input'],2) if r['tokens'] else None,'req_tc',r['request'].get('tool_choice'))
    msgs=[m for m in L[-1]['request']['messages'] if m['role']=='assistant']
    print('  assistant msgs in last request',len(msgs),'with signature',sum('thought_signature' in json.dumps(m) for m in msgs))
    print('  spans',sum(1 for _ in open(f+'spans.jsonl')),'files',{p.split('/')[-1]:len(open(p).read()) for p in glob.glob(f+'*')})
