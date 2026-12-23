"""Every named zone, as profile alone (both versions) and as server alone; then the saved filter's own time zone."""
import sys, json, zoneinfo, collections
sys.path[:0]=['src','scripts']
from verify_gate import WORLDS, TZ
from core import Action
from toolbox.lab import SeededLab
from worlds import date_worlds as d
exp={t for t,x in {**d.TASKS,**d.EDGE_TASKS}.items() if x and x[0]==0}
zs=sorted(zoneinfo.available_timezones()); res={}
with SeededLab(WORLDS['W5']) as lab:
  def cls(c):
    l=set(d.listed(c,lab.refs)); return 'O' if l==exp else ('s' if d.MISSING not in l else '.')
  for v in ('2.3.0','2.4.0'):
    with lab.fresh_copy() as c:
        d._create(c,lab.refs,d.EDGE_TASKS)
        if v!='2.3.0': c.apply(Action.version(v))
        s0=c.request('GET','/user').body['settings']
        for z in zs:
            r=c.request('POST','/user/settings/general',{**s0,'timezone':z})
            res.setdefault(z,{})[v]=cls(c) if r.status<300 else 'x%d'%r.status
  c=collections.Counter((x['2.3.0'],x['2.4.0']) for x in res.values()); print('profile alone (2.3.0,2.4.0):',c)
  print('differ:',{z:x for z,x in res.items() if x['2.3.0']!=x['2.4.0']})
  json.dump(res,open('runs/audit_stage2/gate/w5_named.json','w'))
  with lab.fresh_copy() as c:
    f=lab.refs['filter']; b=c.request('GET','/filters/%d'%f).body; print(json.dumps(b))
    d._create(c,lab.refs,d.EDGE_TASKS)
    row=''
    for tz in ('UTC','America/New_York','Asia/Karachi','Asia/Dubai','Asia/Tokyo'):
        r=c.request('POST','/filters/%d'%f,{**b,'filters':{**b['filters'],'filter_timezone':tz}}); print(tz,r.status,json.dumps(r.body)[:300],cls(c))
    r=c.request('POST','/filters/%d'%f,{**b,'filters':{**b['filters'],'s':'a'}}); print('s',r.status,json.dumps(r.body)[:300],cls(c),d.listed(c,lab.refs))
    r=c.request('GET','/projects/%d/views/%d'%(lab.refs['filter_project'],lab.refs['list'])); print(json.dumps(r.body))
    v=r.body
    for tz in ('America/New_York','Asia/Tokyo'):
        r=c.request('POST','/projects/%d/views/%d'%(lab.refs['filter_project'],lab.refs['list']),{**v,'filter':{'filter':d.FILTER,'filter_timezone':tz}}); print('view',tz,r.status,json.dumps(r.body)[:400],cls(c),d.listed(c,lab.refs))
