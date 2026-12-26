import json,sys
D=json.load(open(sys.argv[1]))
for part in sys.argv[2:]:
    n=next(k for k in D if part in k); s=D[n]; o=s['outcome']
    print('=====',n)
    for i in s['items']:
        print(f"[{i['stage']}/{i['kind']}/{i['status']}] {i['title']}\n    => {i['result']}"+(f"\n    NOTE {i['note']}" if i['note'] else ''))
        for l in i['lines']:
            if l['label'] not in('Time','Predicted before') : print('      -',l['label'],':',l['text'][:230],l.get('badge',''))
        for c in i.get('checks') or []: 
            if not c['passed']: print('      X',c['code'],c['text'],'|',c['detail'][:250])
    print('OUT',{k:v for k,v in o.items() if k not in('evidence','reply','open')}); 
    if o.get('evidence'): print(json.dumps({k:v for k,v in o['evidence'].items() if k not in('before','after','listings')},ensure_ascii=False,indent=1)[:3500])
    if o.get('open'): print(json.dumps(o['open'],ensure_ascii=False,indent=1)[:2500])
    print('REPLY',o['reply']); print(s['trace'])
