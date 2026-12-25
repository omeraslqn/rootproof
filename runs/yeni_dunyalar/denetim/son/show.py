import json,sys,collections
g=collections.OrderedDict()
for l in open('/Users/user/devpost/runs/yeni_dunyalar/denetim/son/son.log'):
    try:d=json.loads(l)
    except Exception: print(l.strip()); continue
    g.setdefault((d['case'],d['name'],d['verdict'][:7] if 'verdict' in d else 'ERR'),[]).append((d['ok'],d.get('accepted'),tuple(d.get('failed',[])),d.get('mfail'),d.get('error','')[-200:]))
for k,v in g.items(): print('XX' if not all(x[0] for x in v) else '  ',*k,len(v),'acc',sum(bool(x[1]) for x in v),sorted({x[2] for x in v}),'MF' if any(x[3] for x in v) else '',v[0][4])
