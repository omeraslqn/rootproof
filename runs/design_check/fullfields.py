"""Full-field dump through core.compare.flatten on real copies."""
import sys, json
from pathlib import Path
R=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(R/'src')]
from core import *; from core.compare import *; from vikunja_env import start
from worlds.limit_worlds import WORLDS as L; from worlds.index_date_adapter import WORLDS as I
import worlds.limit_worlds as lw
g=lambda a,p:a.request('GET',p).body
def dump(a):
    o=flatten('user.settings',g(a,'/user')['settings'])
    for p in g(a,'/projects'):
        i=p['id']; k=f'project[{i}]'; o|=flatten(k,p)
        if i<-1: f=g(a,f'/filters/{-i-1}'); o|=flatten(f"filter[{f['id']}]",f)
        elif i>0:
            for t in g(a,f'/projects/{i}/tasks?per_page=50') or []: o|=flatten(f"task[{t['id']}]",t)
        for v in g(a,f'/projects/{i}/views'):
            vk=f"{k}.view[{v['id']}]"; o|=flatten(vk,v)
            if v['view_kind']=='kanban':
                for c in g(a,f"/projects/{i}/views/{v['id']}/tasks"):
                    ck=f"{vk}.column[{c['id']}]"; o|=flatten(ck,c); o[ck+'.cards']=sorted(t['id'] for t in c.get('tasks') or [])
    return o
for name,w,act in(('W2 move',L['b'],lambda a,r:[Action.api('POST',f"{r['board']}/buckets/{r['other_column']}/tasks",{'task_id':c}) for c in lw.real_cards(a,r)]),
 ('W3 ident',I['index'],lambda a,r:[Action.api('POST',f"/projects/{r['project']}",{**g(a,f"/projects/{r['project']}"),'identifier':'WRF'})]),
 ('W5 profile',I['date_b'],lambda a,r:[Action.api('POST','/user/settings/general',{**g(a,'/user')['settings'],'timezone':'America/New_York'})]),
 ('W4 restart',I['date_a'],lambda a,r:[]),('W1 restart',L['a'],lambda a,r:[])):
    c=w.clock_start
    with start('2.3.0',config=dict(w.config),clock_start=c and c-3600) as a: refs=w.seed(a); a.stop(); s=a.snapshot()
    with start('2.3.0',snapshot=s) as a:
        w.login(a); b=dump(a); acts=act(a,refs)
        st=[a.request(x.call.method,x.call.path,x.call.body).status for x in acts]
        if not acts: a.restart()
        d=dump(a); print(name,st,'keys',len(b),'undeclared',undeclared_changes(b,d,acts),'content',content_changes(b,d,w.is_content))
        a.stop(); t=a.snapshot()
    with start('2.4.0',snapshot=t) as a:
        w.login(a); e=dump(a); m=diff(d,e); f=sorted({k.rsplit('.',1)[-1]+(':new' if v[0]==ABSENT else '') for k,v in m.items()}); print('   migration fields',f, 'content',content_changes(d,e,w.is_content))
    s.delete(); t.delete()
