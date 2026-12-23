"""K1 with a failed experiment (both copies of its 2nd experiment), and K4 with very wide reads."""
from chain import *
import glob
for key in sys.argv[2:]:
    base,case=prepare(WORLDS[key]); lab=FlakyLab(base)
    f=sorted(glob.glob(str(HERE/f'chain/main/k1_{case.case_id}_*')))[0]
    ev=[json.loads(l) for l in open(f+'/events.jsonl')]
    n,seen=0,0
    for e in ev:
        if e['type']=='read': n+=1
        if e['type']=='experiment':
            n+=1; seen+=1
            if seen==2: break
    def run(batch,arm,rep,numbers=(),items=()):
        SCRIPT[:]=items; REQS.clear(); lab.n=0; lab.numbers=set(numbers)
        e=run_one(Slot(arm,case.case_id,rep),ARMS[arm],lab,case,settings(HERE/'chain'/batch))
        lab.numbers=set(); return e
    e=run('k1_exp_fault','k1',1,(n,n+1))
    rec=dict(world=key,arm='k1',tag='second experiment fails on both copies',failed_copies=[n,n+1],status=e['status'],verdict=e['verdict'],counts=e['counts'],same_as_without_fault=e['verdict']==ev[-1]['data']['verdict'])
    open(HERE/'extra.jsonl','a').write(json.dumps(rec)+'\n'); print(key,rec['counts'],'same outcome as without the fault:',rec['same_as_without_fault'],flush=True)
    if key=='W3':
        wide=('',[('read_state',{'path':p}) for p in case.state])
        for rep,times in((1,25),(2,4)):
            e=run('wide','k4',rep,(),[wide]*times+[one(NP)])
            rec=dict(world=key,arm='k4',tag=f'reads all {len(case.state)} paths in up to {times} replies',status=e['status'],verdict=e['verdict'],reason=e['reason'],calls=e['llm']['calls'],reads=e['counts']['reads'],last_request_chars=len(json.dumps(REQS[-1])))
            open(HERE/'extra.jsonl','a').write(json.dumps(rec)+'\n'); print(rec,flush=True)
    base.close()
