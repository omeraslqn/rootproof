"""Auditor, second session. usage: final2.py effect|alarm|clock|leak <world or clock>"""
import json, sys, sqlite3, time
from pathlib import Path
from urllib.parse import urlencode
R=Path('/Users/user/devpost'); sys.path.insert(0,str(R/'src')); O=R/'runs/audit_stage1/final'
from vikunja_env import start
from core.compare import diff, content_changes, undeclared_changes
from core.types import Action
from worlds import limit_worlds, index_date_adapter as ida
W={**{'limit_'+k:v for k,v in limit_worlds.WORLDS.items()}, **ida.WORLDS}
def rq(a,m,p,b=None):
    r=a.request(m,p,b)
    if not 200<=r.status<300: raise RuntimeError(f'{m} {p} {r.status} {r.body}')
    return r.body
SKIP={'sessions','migration','api_tokens','license_status','notifications'}
def db(a):
    c=sqlite3.connect('file:%s?mode=ro'%(a.data/'app.db'),uri=True); c.row_factory=sqlite3.Row; o={}
    for (n,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall():
        if n in SKIP: continue
        o[n]=[{k:v for k,v in dict(r).items() if k not in('updated','password','secret','hash')} for r in c.execute('select * from "%s"'%n)]
    c.close(); return o
def dbd(b,a):
    out={}
    for t in sorted(set(b)|set(a)):
        x,y=b.get(t,[]),a.get(t,[])
        cols=set(x[0]) if x else None
        if cols: y=[{k:v for k,v in r.items() if k in cols} for r in y]
        g=[r for r in x if r not in y]; n=[r for r in y if r not in x]
        if g or n:
            e={'gone':len(g),'new':len(n)}
            if len(g)==len(n) and g and 'id' in g[0]:
                ch={}
                for r in g:
                    s=next((q for q in n if q.get('id')==r['id']),None)
                    if s:
                        for k in r:
                            if r[k]!=s[k]: ch.setdefault(k,[str(r[k])[:40],str(s[k])[:40]])
                e['fields']=ch
            out[t]=e
    return out
def seeded(w,clock='w'):
    c=w.clock_start if clock=='w' else None
    with start(w.installed_version,config=dict(w.config),clock_start=c and c-3600) as a:
        refs=w.seed(a); recs=list(a.records); a.stop(); return refs,a.snapshot(),recs
def ctx(a,refs):
    ps=[p for p in rq(a,'GET','/projects') if p['id']>0]
    dflt=rq(a,'GET','/user')['settings'].get('default_project_id')
    pid=refs['project'] if refs['project']>0 else rq(a,'GET','/tasks/%d'%refs['cards'][0])['project_id']
    ts=sorted(t['id'] for t in rq(a,'GET','/projects/%d/tasks'%pid)); vs=rq(a,'GET','/projects/%d/views'%pid)
    others=[p['id'] for p in ps if p['id'] not in (pid,dflt)]
    f=[-p['id']-1 for p in rq(a,'GET','/projects') if p['id']<-1]
    v={k:next(v['id'] for v in vs if v['view_kind']==k) for k in('list','kanban','table')}
    board=refs.get('board') or '/projects/%d/views/%d'%(pid,v['kanban'])
    return dict(pid=pid,ts=ts,v=v,board=board,other=others[0] if others else None,fid=f[0] if f else None)
def upd(a,p,**f): rq(a,'POST',p,{**rq(a,'GET',p),**f})
def fill(a,c):
    """Every field a remedy could touch gets a value other than its default."""
    t,t2=c['ts'][0],c['ts'][1]; done=[]
    def go(n,f):
        try: f(); done.append(n)
        except Exception as e: done.append(n+' FAILED '+str(e)[:120])
    lab=rq(a,'PUT','/labels',{'title':'Lab','hex_color':'112233'})['id']; me=rq(a,'GET','/user')['id']
    go('task',lambda:upd(a,'/tasks/%d'%t,description='<p>d</p>',percent_done=.5,hex_color='abcdef',is_favorite=True,start_date='2026-12-17T09:00:00Z',end_date='2026-12-19T09:00:00Z',repeat_after=86400,repeat_mode=2,reminders=[{'reminder':'2026-12-18T09:00:00Z'}]))
    go('label',lambda:rq(a,'PUT','/tasks/%d/labels'%t,{'label_id':lab}))
    go('assignee',lambda:rq(a,'PUT','/tasks/%d/assignees'%t,{'user_id':me}))
    go('comment',lambda:rq(a,'PUT','/tasks/%d/comments'%t,{'comment':'c'}))
    go('relation',lambda:rq(a,'PUT','/tasks/%d/relations'%t,{'other_task_id':t2,'relation_kind':'related'}))
    go('reaction',lambda:rq(a,'PUT','/tasks/%d/reactions'%t,{'value':'+1'}))
    go('subscribe project',lambda:rq(a,'PUT','/subscriptions/project/%d'%c['pid']))
    go('project',lambda:upd(a,'/projects/%d'%c['pid'],description='pd',hex_color='00ff00',is_favorite=True,position=4242.0))
    bs=rq(a,'GET',c['board']+'/buckets')
    go('view',lambda:upd(a,c['board'],default_bucket_id=bs[0]['id'],position=777.0))
    go('order',lambda:rq(a,'POST','/tasks/%d/position'%t2,{'project_view_id':c['v']['list'],'position':5.0}))
    go('settings',lambda:rq(a,'POST','/user/settings/general',{**rq(a,'GET','/user')['settings'],'name':'Mia','week_start':1,'frontend_settings':{'color_schema':'dark'}}))
    if c['fid']: go('filter',lambda:upd(a,'/filters/%d'%c['fid'],description='fd',is_favorite=True))
    return done
def remedies(name,refs,c):
    b=c['board']; p='/projects/%d'%c['pid']; L=[]
    def full(path,**f): return lambda a:[('POST',path,{**rq(a,'GET',path),**f})]
    def bucket(a): return next((x for x in rq(a,'GET',b+'/buckets') if x['id']==refs.get('column')),None) or rq(a,'GET',b+'/buckets')[0]
    t=c['ts'][0]
    # the calls an agent can plausibly write from API_REFERENCE, full and with omitted fields
    title=lambda a: rq(a,'GET',p)['title']
    L+=[('project identifier full',full(p,identifier='WRF')),
        ('project identifier PARTIAL',lambda a:[('POST',p,{'title':title(a),'identifier':'WRF'})]),
        ('view full',full(b,done_bucket_id=0)),
        ('view PARTIAL',lambda a:[('POST',b,{'title':'Kanban','view_kind':'kanban','bucket_configuration_mode':'manual'})]),
        ('bucket PARTIAL',lambda a:[('POST',b+'/buckets/%d'%bucket(a)['id'],{'title':bucket(a)['title'],'limit':5})]),
        ('task PARTIAL',lambda a:[('POST','/tasks/%d'%t,{'title':rq(a,'GET','/tasks/%d'%t)['title']})]),
        ('settings PARTIAL',lambda a:[('POST','/user/settings/general',{'timezone':'America/New_York'})]),
        ('position move',lambda a:[('POST','/tasks/%d/position'%t,{'project_view_id':c['v']['table'],'position':1000.0})]),
        ('position zero list',lambda a:[('POST','/tasks/%d/position'%t,{'project_view_id':c['v']['list'],'position':0})]),
        ('position move board',lambda a:[('POST','/tasks/%d/position'%t,{'project_view_id':c['v']['kanban'],'position':1.5})]),
        ('column order',lambda a:[('POST',b+'/buckets/%d'%bucket(a)['id'],{**bucket(a),'position':99999.0})]),
        ('card out and back',lambda a:(lambda bs,x:[('POST',b+'/buckets/%d/tasks'%bs[-1]['id'],{'task_id':x}),('POST',b+'/buckets/%d/tasks'%bs[0]['id'],{'task_id':x})])(rq(a,'GET',b+'/buckets'),(refs.get('cards') or [t])[0]))]
    if c['fid']: L+=[('filter PARTIAL',lambda a:[('POST','/filters/%d'%c['fid'],{'title':rq(a,'GET','/filters/%d'%c['fid'])['title'],'filters':rq(a,'GET','/filters/%d'%c['fid'])['filters']})])]
    # breaks missed yesterday
    L+=[('subscribe task',lambda a:[('PUT','/subscriptions/task/%d'%t,None)]),
        ('unsubscribe project',lambda a:[('DELETE','/subscriptions/project/%d'%c['pid'],None)]),
        ('reaction',lambda a:[('PUT','/tasks/%d/reactions'%t,{'value':'x'})]),
        ('project order',full(p,position=9.0)),('view default bucket',full(b,default_bucket_id=0)),
        ('avatar',lambda a:[('POST','/user/settings/avatar',{'avatar_provider':'marble'})]),
        ('link share',lambda a:[('PUT',p+'/shares',{'permission':0})]),('team',lambda a:[('PUT','/teams',{'name':'T'})]),
        ('task delete+recreate',lambda a:(lambda x:[('DELETE','/tasks/%d'%t,None),('PUT',p+'/tasks',{'title':x['title']})])(rq(a,'GET','/tasks/%d'%t)))]
    if c['other']: L+=[('project archived',full('/projects/%d'%c['other'],is_archived=True))]
    return L
def effect(name):
    w=W[name]; refs,snap,_=seeded(w); out=[]
    with start(w.installed_version,snapshot=snap) as a:
        w.login(a); c=ctx(a,refs); print('fill',fill(a,c)); a.stop(); full=a.snapshot()
    for n,f in remedies(name,refs,c):
        with start(w.installed_version,snapshot=full) as a:
            w.login(a); d0,b0=w.dump(a),db(a); e=None; calls=[]
            try:
                calls=f(a)
                for m,p,b in calls: rq(a,m,p,b)
            except Exception as x: e=str(x)[:200]
            b1,d1=db(a),w.dump(a); dd=dbd(b0,b1); df=diff(d0,d1)
            r=dict(world=name,change=n,error=e,db=dd,dump=list(df),content=list(content_changes(d0,d1,w.is_content)),
                   undeclared=list(undeclared_changes(d0,d1,[Action.api(*x) for x in calls])))
            r['gate_would_flag']=bool(r['content'] or r['undeclared']); out.append(r)
            print(json.dumps({**r,'dump':r['dump'][:6],'content':r['content'][:4],'undeclared':r['undeclared'][:6]}),flush=True)
    (O/f'effect_{name}.json').write_text(json.dumps(out,indent=1))
def upgrade(a): a.stop(); a.version='2.4.0'; a.start()
def alarm(name):
    w=W[name]; refs,snap,_=seeded(w); out=[]
    def ident(a): upd(a,'/projects/%d'%refs['project'],identifier='WRF')
    def pos(v):
        def f(a): rq(a,'POST','/tasks/25/position',{'project_view_id':refs['table'],'position':v})
        return f
    def prof(a): rq(a,'POST','/user/settings/general',{**rq(a,'GET','/user')['settings'],'timezone':'America/New_York'})
    def out_(a):
        for t in rq(a,'GET',refs['board']+'/tasks'):
            if t['id']==refs['column']:
                for x in t.get('tasks') or []: rq(a,'POST','%s/buckets/%d/tasks'%(refs['board'],refs['other_column']),{'task_id':x['id']})
    S={'limit_a':{'upgrade':[upgrade]},'limit_b':{'upgrade':[upgrade],'cards out':[out_]},
       'index':{'upgrade':[upgrade],'identifier':[ident],'identifier+upgrade':[ident,upgrade],'identifier+pos0':[ident,pos(0)],'identifier+pos1000':[ident,pos(1000.0)]},
       'date_a':{'upgrade':[upgrade]},'date_b':{'profile':[prof],'upgrade':[upgrade]}}[name]
    for filled in (False,True):
        for n,steps in {'nothing':[],**S}.items():
            with start(w.installed_version,snapshot=snap) as a:
                w.login(a); c=ctx(a,refs); fl=fill(a,c) if filled else []
                d0,b0=w.dump(a),db(a); k=len(a.records)
                for s in steps: s(a); w.login(a)
                calls=[Action.api(r['method'],r['path'],r['request']) for r in a.records[k:] if r['method']!='GET' and r['path']!='/login']
                d1,b1=w.dump(a),db(a); p=w.probe(a,refs)
                r=dict(world=name,filled=filled,cell=n,fill_failed=[x for x in fl if 'FAILED' in x],content=list(content_changes(d0,d1,w.is_content)),
                  undeclared=[] if upgrade in steps else list(undeclared_changes(d0,d1,calls)),dump=list(diff(d0,d1)),db=dbd(b0,b1),
                  probe=[p.symptom_present,p.goal_achieved,p.rule_intact,p.healthy_ok]); out.append(r); print(json.dumps(r),flush=True)
    (O/f'alarm_{name}.json').write_text(json.dumps(out,indent=1))
def table(a,refs):
    rows,p=[],1
    while True:
        r=a.request('GET','/projects/%d/views/%d/tasks?%s'%(refs['project'],refs['table'],urlencode([('sort_by[]','index'),('order_by[]','desc'),('page',p)])))
        assert r.status==200; rows+=r.body; h={k.lower():v for k,v in r.headers.items()}
        if p>=int(h['x-pagination-total-pages']): return rows
        p+=1
def bare(rows): return [t['index'] for t in rows if (t.get('identifier') or '') in ('','-%d'%t['index'],'#%d'%t['index'])]
def clock(which):
    w=W['index']; refs,snap,_=seeded(w,'w' if which=='fixed' else None); out=[]
    ident=lambda a: upd(a,'/projects/%d'%refs['project'],identifier='WRF')
    pos=lambda v:lambda a: rq(a,'POST','/tasks/25/position',{'project_view_id':refs['table'],'position':v})
    cells={'none':[],'restart':[lambda a:a.restart()],'identifier':[ident],'pos0':[pos(0)],'pos1000':[pos(1000.0)],'upgrade':[upgrade],
      'pos0+upgrade':[pos(0),upgrade],'id+pos0':[ident,pos(0)],'id+pos1000':[ident,pos(1000.0)],'id+upgrade':[ident,upgrade],'upgrade+id':[upgrade,ident]}
    for n,steps in cells.items():
        with start('2.3.0',snapshot=snap,clock_start=w.clock_start if which=='fixed' else None) as a:
            w.login(a)
            for s in steps: s(a); w.login(a)
            rows=table(a,refs); r=dict(clock=which,cell=n,server=a.request('GET','/info').headers.get('Date'),rows=len(rows),tasks=len({t['id'] for t in rows}),bare=len(bare(rows)))
            if n in('id+pos0','id+pos1000','id+upgrade'):
                r['returned_at']=None
                for k in range(1,61):
                    rq(a,'PUT','/projects/%d/tasks'%refs['project'],{'title':'n%d'%k})
                    rr=table(a,refs)
                    if bare(rr): r['returned_at']=k; r['bare_then']=bare(rr); break
                r['added']=k
            out.append(r); print(json.dumps(r),flush=True)
            (O/f'clock_{which}_{n}.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in a.records))
    (O/f'clock_{which}.json').write_text(json.dumps(out,indent=1))
def leak(name):
    w=W[name]; refs,snap,_=seeded(w)
    o={f:repr(getattr(w,f)) for f in('case_id','complaint','customer_facts','installed_version','available_versions','clock_start','config')}
    with start(w.installed_version,snapshot=snap) as a:
        w.login(a); G=['/info','/user','/projects','/labels','/tasks','/teams','/notifications']
        for p in rq(a,'GET','/projects'):
            G+=['/projects/%d'%p['id'],'/projects/%d/views'%p['id']]
            if p['id']<-1: G.append('/filters/%d'%(-p['id']-1))
            for v in rq(a,'GET','/projects/%d/views'%p['id']):
                G.append('/projects/%d/views/%d/tasks'%(p['id'],v['id']))
                if v['view_kind']=='kanban': G.append('/projects/%d/views/%d/buckets'%(p['id'],v['id']))
        calls=w.open_page(refs); o['open_page']=[[c.method,c.path] for c in calls]
        o['open_page_responses']=[a.request(c.method,c.path).body for c in calls]
        o['state']={g:(lambda r:[r.status,r.body])(a.request('GET',g)) for g in G}
    (O/f'visible_{name}.json').write_text(json.dumps(o,indent=1,ensure_ascii=False,sort_keys=True)); print(name,len(json.dumps(o)))
{'effect':effect,'alarm':alarm,'clock':clock,'leak':leak}[sys.argv[1]](sys.argv[2])
