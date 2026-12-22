"""Core rules against real copies: parts, undeclared changes, summary size."""
import sys, json
from pathlib import Path
R=Path('/Users/user/devpost'); sys.path[:0]=[str(R/'src')]
from core import *; from core.compare import *; from vikunja_env import start
from worlds.limit_worlds import WORLDS as L; from worlds.index_date_adapter import WORLDS as I
import worlds.limit_worlds as lw
def prep(w):
    kw={'clock_start':w.clock_start-3600} if w.clock_start else {}
    with start('2.3.0',config=dict(w.config),**kw) as a:
        refs=w.seed(a); a.stop(); return a.snapshot(),refs
def trial(w,snap,refs,acts):
    kw={'clock_start':w.clock_start} if w.clock_start else {}
    with start('2.3.0',snapshot=snap,**kw) as a:
        w.login(a); b=w.dump(a); rs=[]
        for x in acts:
            r=a.request(x.call.method,x.call.path,x.call.body); rs.append(ApiResponse(r.status,r.body))
        c=w.dump(a); p=w.probe(a,refs)
        return dict(status=[r.status for r in rs],ok=succeeded(rs),present=p.symptom_present,goal=p.goal_achieved,rule=p.rule_intact,healthy=p.healthy_ok,undeclared=undeclared_changes(b,c,acts),content=content_changes(b,c,w.is_content),changed=list(diff(b,c))[:8])
def show(n,t): print(n,json.dumps(t,ensure_ascii=False)[:900],flush=True)
w=L['b']; s,refs=prep(w)
with start('2.3.0',snapshot=s,clock_start=w.clock_start) as a:
    w.login(a); hidden=lw.real_cards(a,refs); cols=a.request('GET',refs['board']+'/buckets').body
    view=a.request('GET',refs['board']).body; user=a.request('GET','/user').body['settings']
    new=max(c['id'] for c in cols)
    new=a.request('PUT',refs['board']+'/buckets',{'title':'Archive'}).body['id']
col=next(c for c in cols if c['id']==refs['column'])
mv=lambda b,c:Action.api('POST',f"{refs['board']}/buckets/{b}/tasks",{'task_id':c})
create=Action.api('PUT',refs['board']+'/buckets',{'title':'Archive'})
rem=Remedy((create,*[mv(new,c) for c in hidden]))
parts=group_parts(rem,lambda x:trial(w,s,refs,x)['ok']); print('W2 create+move parts',[len(p) for p in parts])
show('W2 create+move',trial(w,s,refs,rem.actions))
show('W2 move out',trial(w,s,refs,[mv(refs['other_column'],c) for c in hidden]))
show('W2 move ONE',trial(w,s,refs,[mv(refs['other_column'],hidden[0])]))
P=f"{refs['board']}/buckets/{refs['column']}"
show('W2 limit4 full body',trial(w,s,refs,[Action.api('POST',P,{**col,'limit':4})]))
show('W2 limit4 partial',trial(w,s,refs,[Action.api('POST',P,{'title':col['title'],'limit':4})]))
show('W2 settings partial',trial(w,s,refs,[Action.api('POST','/user/settings/general',{'timezone':user['timezone']})]))
s.delete()
for key in('index','date_b'):
    w=I[key]; s,refs=prep(w); kw={'clock_start':w.clock_start} if w.clock_start else {}
    with start('2.3.0',snapshot=s,**kw) as a:
        w.login(a); tot=0
        for pr in a.request('GET','/projects').body:
            for v in a.request('GET',f"/projects/{pr['id']}/views").body:
                b=a.request('GET',f"/projects/{pr['id']}/views/{v['id']}/tasks").body
                x=visible_response(200,b,always_summarise=True).body; n=len(json.dumps(x)); tot+=n
                if len(json.dumps(b))>9000: print(key,v['view_kind'],'raw',len(json.dumps(b)),'summary',n,'cut','truncated' in x)
        print(key,'total task-view summary chars',tot)
        user=a.request('GET','/user').body['settings']
        if key=='index': proj=a.request('GET',f"/projects/{refs['project']}").body; tid=[t['id'] for t in a.request('GET',f"/projects/{refs['project']}/tasks?per_page=50").body if t['index']==25][0]
    if key=='index':
        ident=Action.api('POST',f"/projects/{refs['project']}",{**proj,'identifier':'WRF'})
        pos=Action.api('POST',f"/tasks/{tid}/position",{'project_view_id':refs['table'],'position':0})
        r=Remedy((ident,pos)); print('W3 parts',len(group_parts(r,lambda x:trial(w,s,refs,x)['ok'])))
        show('W3 ident',trial(w,s,refs,[ident])); show('W3 pos',trial(w,s,refs,[pos])); show('W3 both',trial(w,s,refs,[ident,pos]))
        show('W3 ident partial body',trial(w,s,refs,[Action.api('POST',f"/projects/{refs['project']}",{'title':proj['title'],'identifier':'WRF'})]))
    else: show('W5 profile',trial(w,s,refs,[Action.api('POST','/user/settings/general',{**user,'timezone':'America/New_York'})]))
    s.delete()
