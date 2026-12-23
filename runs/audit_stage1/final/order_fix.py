"""Every stored project of a world, partial and full body, on both versions."""
import sys; NAME=sys.argv[1]; sys.argv=['x','none','x']
src=open('/Users/user/devpost/runs/audit_stage1/final/final2.py').read().rsplit("{'effect'",1)[0]; exec(src)
w=W[NAME]; refs,snap,_=seeded(w); out=[]
def order(a): return [x['id'] for x in sorted(rq(a,'GET','/projects'),key=lambda x:x['position']) if x['id']>0]
with start('2.3.0',snapshot=snap) as a: w.login(a); ids=order(a)
for ver in('2.3.0','2.4.0'):
  for pid in ids:
    for kind in('partial','full'):
      with start('2.3.0',snapshot=snap) as a:
        w.login(a)
        if ver=='2.4.0': upgrade(a); w.login(a)
        p='/projects/%d'%pid; cur=rq(a,'GET',p); b=cur if kind=='full' else {'title':cur['title'],'identifier':cur['identifier']}
        d0,o0=w.dump(a),order(a); r=a.request('POST',p,b); d1,o1=w.dump(a),order(a)
        c=content_changes(d0,d1,w.is_content); u=undeclared_changes(d0,d1,[Action.api('POST',p,b)])
        ok=r.status==200 and ((bool(c) and bool(u)) if o0!=o1 else (not c and not u))
        res=dict(world=NAME,version=ver,project=pid,body=kind,status=r.status,before=o0,after=o1,content=list(c),undeclared=list(u),ok=ok); out.append(res); print(json.dumps(res))
(O/f'order_{NAME}.json').write_text(json.dumps(out,indent=1))
