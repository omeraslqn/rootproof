"""How often does seeding fail with HTTP 500, and what does the server log say?"""
import sys,json; from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/Users/user/devpost/src'); import traceback
from vikunja_env import start
from worlds import limit_worlds, index_date_adapter as ida
W={**{'limit_'+k:v for k,v in limit_worlds.WORLDS.items()}, **ida.WORLDS}
def one(x):
    n,i=x; w=W[n]
    with start(w.installed_version,config=dict(w.config),clock_start=w.clock_start-3600) as a:
        try: w.seed(a); return n,i,None
        except Exception as e:
            bad=[{k:r[k] for k in('method','path','status','request')} for r in a.records if r['status']>=500]
            return n,i,dict(error=str(e)[:200],calls=len(a.records),bad=bad,log=a.log_tail(15))
jobs=[(n,i) for i in range(40) for n in W]
with ThreadPoolExecutor(3) as p: res=list(p.map(one,jobs))
bad=[r for r in res if r[2]]
json.dump(dict(runs=len(res),failed=bad),open('/Users/user/devpost/runs/audit_stage1/final/flake.json','w'),indent=1)
print(len(res),'seeds',len(bad),'failed'); 
for b in bad[:4]: print(json.dumps(b,indent=1)[:2500])
