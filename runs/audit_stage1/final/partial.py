"""World 3 exactly as seeded: identifier remedy written with omitted fields."""
import sys,json; sys.argv=['x','none','x']
src=open('/Users/user/devpost/runs/audit_stage1/final/final2.py').read().rsplit("{'effect'",1)[0]; exec(src)
w=W['index']; refs,snap,_=seeded(w); out=[]; p='/projects/%d'%refs['project']
def order(a): return [x['title'] for x in sorted(rq(a,'GET','/projects'),key=lambda x:x['position']) if x['id']>0]
for label,body in {'title+identifier':{'title':'Warehouse refit','identifier':'WRF'},'identifier only':{'identifier':'WRF'},'full object':None}.items():
  for up in (False,True):
    with start('2.3.0',snapshot=snap) as a:
        w.login(a); d0,b0,o0=w.dump(a),db(a),order(a); b=body or {**rq(a,'GET',p),'identifier':'WRF'}
        r=a.request('POST',p,b); d1,b1,o1=w.dump(a),db(a),order(a)
        res=dict(call=label,upgrade=up,status=r.status,db=dbd(b0,b1),dump=list(diff(d0,d1)),content=list(content_changes(d0,d1,w.is_content)),undeclared=list(undeclared_changes(d0,d1,[Action.api('POST',p,b)])),order_before=o0,order_after=o1)
        if up: upgrade(a); w.login(a)
        q=w.probe(a,refs); res['probe']=[q.symptom_present,q.goal_achieved,q.rule_intact,q.healthy_ok]; out.append(res); print(json.dumps(res))
(O/'partial.json').write_text(json.dumps(out,indent=1))
