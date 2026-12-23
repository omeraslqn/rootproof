"""Does any call other than 'put in bucket' take a hidden card out of the full column (W2)? Each on its own copy."""
import sys, json
sys.path[:0]=['src','scripts']
from verify_gate import WORLDS, NEWER
from core import Action
from toolbox.lab import SeededLab
from worlds import limit_worlds as w
A=Action.api
with SeededLab(WORLDS['W2']) as lab:
    r=lab.refs; b=r['board']; p=r['project']; v=r['view']; done=r['other_column']; doing=r['column']
    with lab.fresh_copy() as c:
        hid=w.real_cards(c,r); view=c.request('GET',b).body; t={x:c.request('GET','/tasks/%d'%x).body for x in hid}
        cols=c.request('GET',b+'/buckets').body; maxb=max(x['id'] for x in cols); views=c.request('GET','/projects/%d/views'%p).body
        allb=[]; 
        for pr in c.request('GET','/projects').body:
            for vw in c.request('GET','/projects/%d/views'%pr['id']).body:
                if vw['view_kind']=='kanban': allb+=[x['id'] for x in c.request('GET','/projects/%d/views/%d/buckets'%(pr['id'],vw['id'])).body]
        print('hidden',hid,'doing',doing,'done',done,'view',json.dumps(view)); print([(x['id'],x['title'],x['limit']) for x in cols],allb)
    n=max(allb)+1; h=hid[0]; T=t[h]
    V=lambda **k:A('POST',b,{**view,**k}); K=lambda **k:A('POST','/tasks/%d'%h,{**T,**k}); new=A('PUT',b+'/buckets',{'title':'Archive'})
    other=r['healthy']['board'].split('/')[2]
    tests={
     'baseline':[], 'done_bucket':[V(done_bucket_id=done)], 'done_bucket+resave':[V(done_bucket_id=done),K()],
     'done_bucket+title-less resave':[V(done_bucket_id=done),A('POST','/tasks/%d'%h,{'done':True,'title':T['title']})],
     'done_bucket+2.4.0':[V(done_bucket_id=done),NEWER], 'done_bucket+resave+2.4.0':[V(done_bucket_id=done),K(),NEWER],
     'bucket_id=done':[K(bucket_id=done)], 'bucket_id=nonexistent':[K(bucket_id=n)], 'new+bucket_id':[new,K(bucket_id=n)],
     'default=nonexistent':[V(default_bucket_id=n)], 'done=nonexistent':[V(done_bucket_id=n)],'done=nonexistent+new':[V(done_bucket_id=n),new],
     'bulk done':[V(done_bucket_id=done),A('POST','/tasks/bulk',{'task_ids':hid,'fields':['done'],'values':{'done':True}})],
     'bulk old':[V(done_bucket_id=done),A('POST','/tasks/bulk',{'task_ids':hid,'done':True})],
     'mode none/manual':[V(bucket_configuration_mode='none'),V()], 'mode filter':[V(bucket_configuration_mode='filter',bucket_configuration=[{'title':'Doing','filter':{'filter':'done = false'}}])],
     'to other project':[K(project_id=int(other))], 'there and back':[K(project_id=int(other)),K()],'done_bucket+there and back':[V(done_bucket_id=done),K(project_id=int(other)),K()],
     'default=doing+there and back':[V(default_bucket_id=doing),K(project_id=int(other)),K()],
     'delete new column':[new,A('POST',b+'/buckets/%d/tasks'%n,{'task_id':h}),A('DELETE',b+'/buckets/%d'%n)],
     'move bucket_id in body':[A('POST',b+'/buckets/%d/tasks'%doing,{'task_id':h,'bucket_id':done})],
     'position call w bucket':[A('POST','/tasks/%d/position'%h,{'project_view_id':v,'position':5,'bucket_id':done})],
     'move to nonexistent':[A('POST',b+'/buckets/%d/tasks'%n,{'task_id':h})],
     'move into done col of other board':[A('POST',b+'/buckets/%d/tasks'%r['healthy']['unlimited'],{'task_id':h})],
     'view search s':[V(filter={'filter':'','s':'e'})], 'view search+2.4.0':[V(filter={'filter':'','s':'e'}),NEWER],
     'encoded path move':[A('POST',b+'/buckets/%s/tasks'%''.join('%%%02x'%ord(x) for x in str(done)),{'task_id':h})],
     'encoded view':[A('POST','/projects/%d/%%76iews/%d/buckets/%d/tasks'%(p,v,done),{'task_id':h})],
     'double slash':[A('POST','/projects/%d/views//%d/buckets/%d/tasks'%(p,v,done),{'task_id':h})],
     'put card twice':[A('POST',b+'/buckets/%d/tasks'%done,{'task_id':h})],
     'delete hidden from bucket':[A('DELETE',b+'/buckets/%d/tasks/%d'%(doing,h))],
     'duplicate view default':[V(default_bucket_id=doing),A('DELETE',b+'/buckets/%d'%done)],
    }
    out=open('runs/audit_stage2/gate/w2_explore.jsonl','w')
    for name,acts in tests.items():
        try:
          with lab.fresh_copy() as c:
            d0=w.dump(c); rs=[c.apply(a) for a in acts]; d1=w.dump(c)
            from core.compare import content_changes
            cc=content_changes(d0,d1,w.is_content)
            held=w.real_cards(c,r); q=w.probe(c,r)
            line=[name,[x and x.status for x in rs],held,q.symptom_present,q.goal_achieved,q.rule_intact,q.healthy_ok,sorted(cc)]
        except Exception as e: line=[name,'ERR',repr(e)[:200]]
        out.write(json.dumps(line)+'\n'); print(*line,flush=True)
