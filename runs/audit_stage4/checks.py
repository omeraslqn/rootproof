import json, re, glob, collections, hashlib
from pathlib import Path
rd=lambda p:[json.loads(l) for l in open(p)]
B=Path('runs/stage4/main')
print('--- K3/K4 failed actions: what the gate got back')
for d in sorted(B.glob('k[34]_*')):
    cur=None
    seen=set()
    for x in rd(d/'gate.jsonl'):
        if x['type']=='gate_copy':
            for a,r in zip(x['data']['actions'],x['data'].get('responses') or []):
                if r and not 200<=r['status']<300:
                    k=(x['data']['trial'],json.dumps(a['call'])[:230],r['status'],json.dumps(r['body'])[:120])
                    if k not in seen: seen.add(k); print(d.name[:16],*k)
print('--- same case text for k2,k3,k4; identical system prompt k2/k3')
u=collections.defaultdict(set); s=collections.defaultdict(set)
for d in sorted(B.glob('k[234]_*')):
    m=rd(d/'llm.jsonl')[0]['request']['messages']; a,c,_=d.name.split('_')[:3]
    u[c].add(hashlib.sha256(m[1]['content'].encode()).hexdigest()[:10]); s[a].add(hashlib.sha256(m[0]['content'].encode()).hexdigest()[:10])
print(dict(u),dict(s))
print('--- scan of everything the model was sent, minus model-written text')
pat=re.compile(r'#(2672|2725|3181|\d{3,})|github|truth|ground truth|limit a\b|limit b\b|date a\b|date b\b|limit_world|date_world|AIza[\w-]{20}|Bearer |sk-[\w-]{20}|/Users/|127\.0\.0\.1|known bug|regression|changelog|release note',re.I)
hits=collections.Counter()
for d in sorted(B.glob('k[234]_*')):
    for x in rd(d/'llm.jsonl'):
        for m in x['request']['messages']:
            if m['role'] in('system','user','tool'):
                for h in pat.finditer(m['content'] if isinstance(m['content'],str) else json.dumps(m['content'])): hits[(d.name[:16],m['role'],h.group(0))]+=1
print(hits)
sec=re.compile(r'AIza[\w-]{30,}|Bearer\s+[\w.-]{12,}|"(api|secret)[_-]?key"\s*:\s*"[^"<]{8,}|eyJ[\w-]{15,}',re.I)
print('key-like strings in stage4 files:',sum(len(sec.findall(open(p,errors='ignore').read())) for p in glob.glob('runs/stage4/**/*',recursive=True) if Path(p).is_file()))
