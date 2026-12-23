"""One injected HTTP 500 on a write during probe: raised or turned into a result?"""
import sys; NAME='x'; sys.argv=['x','none','x']
exec(open('/Users/user/devpost/runs/audit_stage1/final/final2.py').read().rsplit("{'effect'",1)[0])
from types import SimpleNamespace as N
for n in W:
    w=W[n]; refs,snap,_=seeded(w)
    with start('2.3.0',snapshot=snap) as a:
        w.login(a); real=a.request; left=[1]
        def req(m,p,b=None):
            if m!='GET' and left[0]: left[0]=0; return N(status=500,body={'message':'Internal Server Error'},headers={})
            return real(m,p,b)
        a.request=req
        try: q=w.probe(a,refs); print(n,'NOT RAISED',[q.symptom_present,q.goal_achieved,q.rule_intact,q.healthy_ok])
        except Exception as e: print(n,'raised',str(e)[:80])
