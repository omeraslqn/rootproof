"""Auditor's own field breaks: does world.dump notice, and is it content?"""
import json, sys, copy, datetime
from pathlib import Path
R=Path('/Users/user/devpost'); sys.path.insert(0,str(R/'src'))
from vikunja_env import start
from core.compare import diff, content_changes, undeclared_changes
from core.types import Action
from worlds import limit_worlds, index_date_adapter as ida
W={**{'limit_'+k:v for k,v in limit_worlds.WORLDS.items()}, **ida.WORLDS}
out=[]
def rq(a,m,p,b=None,ok=True):
    r=a.request(m,p,b)
    if ok and not 200<=r.status<300: raise RuntimeError(f'{m} {p} {r.status} {r.body}')
    return r.body
def upd(p,**f):
    return lambda a,c: rq(a,'POST',p%c,{**rq(a,'GET',p%c),**f})
def setting(**f):
    def g(a,c):
        s=rq(a,'GET','/user')['settings']; rq(a,'POST','/user/settings/general',{**s,**f})
    return g
def view(**f): return upd('/projects/%(pid)d/views/%(kan)d',**f)
def bucket_order(a,c):
    p='/projects/%(pid)d/views/%(kan)d'%c
    bs=rq(a,'GET',p+'/buckets'); b=bs[0]
    rq(a,'POST',p+'/buckets/%d'%b['id'],{**b,'position':(bs[-1]['position'] or 1)+5000})
def move_col(a,c):
    p='/projects/%(pid)d/views/%(kan)d'%c
    bs=rq(a,'GET',p+'/tasks'); src=next(b for b in bs if b.get('tasks')); dst=next(b for b in bs if b['id']!=src['id'])
    rq(a,'POST',p+'/buckets/%d/tasks'%dst['id'],{'task_id':src['tasks'][-1]['id']})
def order_in(kind):
    def g(a,c):
        rq(a,'POST','/tasks/%(tid)d/position'%c,{'project_view_id':c[kind],'position':99999999.0})
    return g
def edit_comment(a,c):
    x=rq(a,'PUT','/tasks/%(tid)d/comments'%c,{'comment':'aaaa'}); c['cid']=x['id']
    c['mid']=c['dump'](a)
    rq(a,'POST','/tasks/%d/comments/%d'%(c['tid'],x['id']),{'comment':'bbbb'})
def label_new(a,c): c['lid']=rq(a,'PUT','/labels',{'title':'L','hex_color':'112233'})['id']; rq(a,'PUT','/tasks/%(tid)d/labels'%c,{'label_id':c['lid']})
def to_proj(a,c):
    t=rq(a,'GET','/tasks/%(tid2)d'%c); rq(a,'POST','/tasks/%(tid2)d'%c,{**t,'project_id':c['pid2']})
def P(m,p,b=None): return lambda a,c: rq(a,m,p%c,b)
B=[
('subscribe task',P('PUT','/subscriptions/task/%(tid)d')),
('unsubscribe task',P('DELETE','/subscriptions/task/%(tid)d')),
('subscribe project',P('PUT','/subscriptions/project/%(pid)d')),
('repeat_mode+after',upd('/tasks/%(tid)d',repeat_after=86400,repeat_mode=2)),
('reminder',upd('/tasks/%(tid)d',reminders=[{'reminder':'2026-12-20T10:00:00Z'}])),
('task done',upd('/tasks/%(tid3)d',done=True)),
('due date 1 second',upd('/tasks/%(tid)d',due_date='2026-12-20T10:00:01Z')),
('reaction',P('PUT','/tasks/%(tid)d/reactions',{'value':'x'})),
('label create+attach',label_new),
('label colour',lambda a,c: rq(a,'PUT' if a.version=='x' else 'POST','/labels/%(lid)d'%c,{**rq(a,'GET','/labels/%(lid)d'%c),'hex_color':'445566'})),
('label detached',P('DELETE','/tasks/%(tid)d/labels/%(lid)d')),
('comment edited',edit_comment),
('comment deleted',P('DELETE','/tasks/%(tid)d/comments/%(cid)d')),
('relation',P('PUT','/tasks/%(tid)d/relations',{'other_task_id':'$tid2','relation_kind':'subtask'})),
('task to other project',to_proj),
('project archived',upd('/projects/%(pid2)d',is_archived=True)),
('project unarchived',upd('/projects/%(pid2)d',is_archived=False)),
('project favourite',upd('/projects/%(pid)d',is_favorite=True)),
('project parent',upd('/projects/%(pid2)d',parent_project_id='$pid')),
('project order',upd('/projects/%(pid)d',position=77777.0)),
('project title',upd('/projects/%(pid)d',title='zz')),
('project identifier',upd('/projects/%(pid)d',identifier='QQQ')),
('column order',bucket_order),
('task to other column',move_col),
('order in list view',order_in('list')),
('order in kanban view',order_in('kan')),
('view done_bucket',lambda a,c: view(done_bucket_id=rq(a,'GET','/projects/%(pid)d/views/%(kan)d/buckets'%c)[0]['id'])(a,c)),
('view default_bucket',lambda a,c: view(default_bucket_id=rq(a,'GET','/projects/%(pid)d/views/%(kan)d/buckets'%c)[-1]['id'])(a,c)),
('view position',view(position=9999.0)),
('new view',P('PUT','/projects/%(pid)d/views',{'title':'v','view_kind':'list'})),
('settings name',setting(name='Zed')),
('settings default project',setting(default_project_id='$pid')),
('settings frontend',setting(frontend_settings={'color_schema':'dark'})),
('settings discoverable',setting(discoverable_by_name=True)),
('avatar provider',P('POST','/user/settings/avatar',{'avatar_provider':'marble'})),
('link share',P('PUT','/projects/%(pid)d/shares',{'permission':0})),
('team',P('PUT','/teams',{'name':'T'})),
('filter favourite',upd('/filters/%(fid)d',is_favorite=True)),
('filter description',upd('/filters/%(fid)d',description='d')),
('filter include_nulls',lambda a,c: (lambda f: rq(a,'POST','/filters/%(fid)d'%c,{**f,'filters':{**f['filters'],'filter_include_nulls':True}}))(rq(a,'GET','/filters/%(fid)d'%c))),
('task deleted',P('DELETE','/tasks/%(tid2)d')),
]
def subst(b,c):
    if isinstance(b,dict): return {k:subst(v,c) for k,v in b.items()}
    return c[b[1:]] if isinstance(b,str) and b.startswith('$') else b
only=sys.argv[1:]
for name,w in W.items():
    if only and name not in only: continue
    with start(w.installed_version,config=dict(w.config),clock_start=w.clock_start-3600) as a:
        refs=w.seed(a); a.stop(); snap=a.snapshot()
    with start(w.installed_version,snapshot=snap,clock_start=w.clock_start) as a:
        w.login(a)
        ps=[p for p in rq(a,'GET','/projects') if p['id']>0]
        pid=refs['project'] if refs['project']>0 else ps[-1]['id']
        # for the filter-board world: pick real project that owns card
        if refs['project']<0: pid=rq(a,'GET','/tasks/%d'%refs['cards'][0])['project_id']
        ts=[t['id'] for t in rq(a,'GET','/projects/%d/tasks'%pid)]
        vs=rq(a,'GET','/projects/%d/views'%pid)
        c=dict(pid=pid,pid2=next(p['id'] for p in ps if p['id']!=pid),tid=ts[0],tid2=ts[1],tid3=ts[2],
          kan=next(v['id'] for v in vs if v['view_kind']=='kanban'),list=next(v['id'] for v in vs if v['view_kind']=='list'),dump=w.dump)
        fs=[-p['id']-1 for p in rq(a,'GET','/projects') if p['id']<-1]
        if fs: c['fid']=fs[0]
        real=a.request
        def req(m,p,b=None): return real(m,p,subst(b,c))
        a.request=req
        for n,f in B:
            if n.startswith('filter') and 'fid' not in c: continue
            c.pop('mid',None)
            b=w.dump(a)
            try: f(a,c)
            except Exception as e:
                out.append(dict(world=name,brk=n,error=str(e)[:200])); print(name,'|',n,'| ERROR',str(e)[:160]); continue
            af=w.dump(a); d=diff(c.get('mid',b),af)
            # what's returned that dump ignored
            cc=[k for k in d if d[k][0]!='<absent>' and w.is_content(k)]
            out.append(dict(world=name,brk=n,noticed=bool(d),content=len(cc),keys=list(d)[:8]))
            print(name,'|',n,'|','noticed' if d else 'MISSED','| content',len(cc),'|',list(d)[:4])
    snap.delete()
(R/'runs/audit_stage1/final'/('attack.json')).write_text(json.dumps(out,indent=1))
