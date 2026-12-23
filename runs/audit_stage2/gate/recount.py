import json,glob,os,collections
for d in sorted(glob.glob('runs/stage2/matrix/*')):
    c=collections.Counter(); prob=[]; ends=0;trials=0;mf=0;att2=0;copies=0
    for f in sorted(glob.glob(d+'/*.jsonl')):
        ev=[json.loads(l) for l in open(f)]
        assert [e['seq'] for e in ev]==list(range(len(ev)))
        ends+=ev[-1]['type']=='end'; name=None; cp=0
        for e in ev:
            t,x=e['type'],e['data']
            if t=='trial': name=x['name'];trials+=1
            if t=='gate_copy':
                cp+=1; copies+=1; mf+=bool(x.get('measurement_failed')); att2+=x.get('attempt',1)>1
            if t=='gate_result':
                ck=x['result']['checks']; acc=bool(ck) and all(k['passed'] for k in ck)
                assert acc==x['accepted']
                if x['copies']!=cp: prob.append((name,'copies',x['copies'],cp))
                cp=0
                c[('exp',None)]+=0
                c['accept' if acc else 'reject']+=1
                if any(k['code']=='MEASUREMENT' for k in ck): prob.append((name,'MEASUREMENT'))
    s=json.load(open(d+'/summary.json')) if os.path.exists(d+'/summary.json') else None
    print(d,dict(c),'trials',trials,'ends',ends,'copies',copies,'failedcopies',mf,'retry',att2,prob[:5])
    if s: 
        cc=collections.Counter((r['expected'],r['accepted']) for r in s['rows']); print('   ',s['commit'][:7],s['decisions'],s['unexpected'],s['faults'],dict(cc),[ (r['name'],r['unexpected']) for r in s['rows'] if r['unexpected']])
