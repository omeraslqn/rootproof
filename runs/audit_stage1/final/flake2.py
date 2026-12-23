"""Date worlds: how often does the probe hit HTTP 500, and the server's reason."""
import sys,json; from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/Users/user/devpost/src')
from vikunja_env import start
from worlds import index_date_adapter as ida
S={}
for n in('date_a','date_b'):
    w=ida.WORLDS[n]
    with start(w.installed_version,config=dict(w.config),clock_start=w.clock_start-3600) as a:
        r=w.seed(a); a.stop(); S[n]=(w,r,a.snapshot())
def one(x):
    n,up,i=x; w,refs,snap=S[n]
    with start('2.3.0',snapshot=snap,clock_start=w.clock_start) as a:
        w.login(a)
        if up: a.stop(); a.version='2.4.0'; a.start(); w.login(a)
        w.dump(a)
        try: p=w.probe(a,refs); return n,up,[p.symptom_present,p.goal_achieved,p.rule_intact,p.healthy_ok],None
        except Exception as e:
            k=next((j for j,r in enumerate(a.records) if r['status']>=500),None)
            return n,up,None,dict(error=str(e)[:200],at=[{q:r[q] for q in('method','path','status','request')} for r in a.records[max(0,k-1):k+1]] if k is not None else None,log=a.log_tail(12))
with ThreadPoolExecutor(3) as p: res=list(p.map(one,[(n,u,i) for i in range(50) for n in S for u in(False,True)]))
bad=[r for r in res if r[3]]; json.dump(dict(runs=len(res),failed=bad),open('/Users/user/devpost/runs/audit_stage1/final/flake2.json','w'),indent=1)
print(len(res),'probes',len(bad),'raised',{(r[0],r[1],str(r[2])):sum(1 for q in res if q[:3]==r[:3]) for r in res})
for b in bad[:3]: print(json.dumps(b,indent=1)[:2600])
