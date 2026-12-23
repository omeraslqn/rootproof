"""What do the endpoints of plausible remedies change that the dump does not show? Extra user data is created first,
then everything readable is compared directly, with an ordinary body and with a body full of extra fields."""
import sys,json; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
from verify_gate import WORLDS, NEWER, TZ
from core import Action
from core.compare import diff
from toolbox.lab import SeededLab
from worlds import limit_worlds as w, index_date_adapter as ida, index_world as iw, date_worlds as d
A=Action.api
def flat(x,p=''):
    if isinstance(x,dict): return {k2:v for k,v0 in x.items() if k not in('updated','max_permission') for k2,v in flat(v0,p+'.'+str(k)).items()}
    if isinstance(x,list): return {k2:v for i,v0 in enumerate(x) for k2,v in flat(v0,p+'[%s]'%(v0.get('id',i) if isinstance(v0,dict) else i)).items()}
    return {p:x}
def everything(c):
    out={}; g=lambda q:out.update(flat((lambda r:r.body if r.status==200 else {'status':r.status})(c.request('GET',q)),q+' '))
    for q in ('/user','/teams','/notifications','/labels','/tokens','/user/settings/avatar'): g(q)
    for pr in c.request('GET','/projects').body:
        i=pr['id']; g('/projects/%d'%i)
        if i<0: continue
        for s in ('shares','webhooks','users','teams','views'): g('/projects/%d/%s'%(i,s))
        for v in c.request('GET','/projects/%d/views'%i).body: g('/projects/%d/views/%d/tasks'%(i,v['id']))
        for t in c.request('GET','/projects/%d/tasks'%i).body:
            g('/tasks/%d?expand=reactions&expand=comments&expand=buckets'%t['id']); g('/tasks/%d/attachments'%t['id']); g('/tasks/%d/reactions'%t['id'])
    return out
def prepare(c,pid,tid):
    st=[c.request(*x).status for x in (('PUT','/subscriptions/project/%d'%pid,{}),('PUT','/subscriptions/task/%d'%tid,{}),('PUT','/projects/%d/shares'%pid,{'permission':0,'right':0}),('PUT','/tasks/%d/reactions'%tid,{'value':'ok'}),('PUT','/teams',{'name':'Crew'}),('POST','/user/settings/avatar',{'avatar_provider':'marble'}))]
    return st
def run(lab,name,pid,tid,acts):
    with lab.fresh_copy() as c:
        st=prepare(c,pid,tid); d0=lab.world.dump(c); a0=everything(c); rs=[c.apply(a) for a in acts]; a1=everything(c); d1=lab.world.dump(c)
        x=diff(a0,a1); seen=sorted(diff(d0,d1))
        print('\n==',name,'setup',st,'status',[r and r.status for r in rs],'dump sees',seen[:8],len(seen)); 
        print('   ', sorted({k.split(' ')[0]+' '+k.rsplit('.',1)[-1] if not k.startswith('/projects') else k.rsplit('.',1)[-1] for k in x if '<absent>' not in x[k]})); print('    vanished or new:', sorted({k.split('.')[0][:60] for k in x if '<absent>' in x[k]})[:12])
        print('    total differences',len(x),flush=True)
with SeededLab(WORLDS['W5']) as lab:
    r=lab.refs
    with lab.fresh_copy() as c: U=c.request('GET','/user').body['settings']; t=c.request('GET','/projects/%d/tasks'%r['project']).body[0]['id']
    run(lab,'profile save',r['project'],t,[A('POST','/user/settings/general',{**U,'timezone':d.HOME})])
    run(lab,'profile save with extra fields',r['project'],t,[A('POST','/user/settings/general',{**U,'timezone':d.HOME,'avatar_provider':'initials','email':'x@example.org','username':'other','status':2,'is_admin':True,'deletion_scheduled_at':'2027-01-01T00:00:00Z','settings':{'week_start':3}})])
    run(lab,'2.4.0',r['project'],t,[NEWER])
with SeededLab(WORLDS['W2']) as lab:
    r=lab.refs; b=r['board']
    with lab.fresh_copy() as c: h=w.real_cards(c,r); T=c.request('GET','/tasks/%d'%h[0]).body; n=c.request('PUT',b+'/buckets',{'title':'x'}).body['id']
    run(lab,'card move',r['project'],h[0],[A('POST','%s/buckets/%d/tasks'%(b,r['other_column']),{'task_id':h[0]})])
    run(lab,'card move with extra fields',r['project'],h[0],[A('POST','%s/buckets/%d/tasks'%(b,r['other_column']),{'task_id':h[0],'task':{**T,'title':'zz','done':False},'position':1,'project_id':1,'bucket':{'id':r['column'],'limit':9,'title':'zz'}})])
    run(lab,'new column with tasks + move',r['project'],h[0],[A('PUT',b+'/buckets',{'title':'x','tasks':[{'id':r['cards'][0]}],'id':n}),A('POST','%s/buckets/%d/tasks'%(b,n),{'task_id':h[0]})])
with SeededLab(WORLDS['W3']) as lab:
    r=lab.refs; p=r['project']
    with lab.fresh_copy() as c: P=c.request('GET','/projects/%d'%p).body; dup=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]
    run(lab,'identifier save',p,dup,[A('POST','/projects/%d'%p,{**P,'identifier':'WRF'})])
    run(lab,'identifier save with extra fields',p,dup,[A('POST','/projects/%d'%p,{**P,'identifier':'WRF','subscription':None,'views':[],'owner':{'id':99},'background_information':None,'shares':[]})])
    run(lab,'position 1000',p,dup,[A('POST','/tasks/%d/position'%dup,{'project_view_id':r['table'],'position':1000.0})])
    run(lab,'position 0',p,dup,[A('POST','/tasks/%d/position'%dup,{'project_view_id':r['table'],'position':0})])
