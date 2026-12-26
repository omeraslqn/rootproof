import json,glob,sys,os
from collections import Counter
def g(d):
    r=json.load(open(d+'/result.json')); ev=[json.loads(l) for l in open(d+'/events.jsonl')]; c=[json.loads(l) for l in open(d+'/gate.jsonl')]
    return {'verdict':r['verdict'],'counts':r['counts'],'cap':r['llm'].get('cap'),'calls':r['llm']['calls'],'copies':r['gate_copies'],'checks':[(k['code'],k['passed']) for e in ev if e['type']=='gate' for k in e['data']['result']['checks']],'trials':sorted(Counter(x['data']['trial'] for x in c if x['type']=='gate_copy').items())}
def done(p): return [d for d in sorted(glob.glob(p)) if os.path.exists(d+'/result.json') and json.load(open(d+'/result.json'))['status']=='completed']
for name,ref,new in(('playbook dmfo','k1_case-dmfo_r1*','/home/live/*dmfo*/k1_*'),('agent wmgo r3, same model answers','k4_case-wmgo_r3*','/home/live/*wmgo*/k4_*')):
    r=g(done('runs/stageB/main/'+ref)[0]); n=[g(d) for d in done(sys.argv[1]+new)]
    print(name,'| UI runs',len(n),'| differing fields',[[k for k in r if x[k]!=r[k]] for x in n],'| cap',r['cap'],'copies',r['copies'])
