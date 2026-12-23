"""W2: can done_at / index be restored after a toggle or project round trip? W5: null-dated look-alikes. W3: single-kind cures."""
import sys, json
sys.path[:0]=['src','scripts']
from verify_gate import WORLDS, NEWER
from core import Action
from core.compare import content_changes, undeclared_changes
from toolbox.lab import SeededLab
from worlds import limit_worlds as w, index_date_adapter as ida, index_world as iw, date_worlds as d
A=Action.api; which=sys.argv[1:] or ['W2','W5','W3']
out=open('runs/audit_stage2/gate/explore_more.jsonl','a')
def go(lab,name,acts):
    W=lab.world
    try:
      with lab.fresh_copy() as c:
        d0=W.dump(c); rs=[c.apply(a) for a in acts]; d1=W.dump(c)
        cc={**content_changes(d0,d1,W.is_content)}; uc=undeclared_changes(d0,d1,acts) if NEWER not in acts else {}
        q=W.probe(c,lab.refs)
        line=[name,[x and x.status for x in rs],'sym=%s goal=%s rule=%s healthy=%s'%(q.symptom_present,q.goal_achieved,q.rule_intact,q.healthy_ok),{k:v for k,v in list({**cc,**uc}.items())[:4]}, [json.dumps(x.body)[:160] for x in rs if x and x.status>=300]]
    except Exception as e: line=[name,'ERR',repr(e)[:300]]
    out.write(json.dumps(line)+'\n'); print(*line,flush=True)
if 'W2' in which:
  with SeededLab(WORLDS['W2']) as lab:
    r=lab.refs; b=r['board']; done=r['other_column']; other=int(r['healthy']['board'].split('/')[2])
    with lab.fresh_copy() as c:
        h=w.real_cards(c,r)[0]; view=c.request('GET',b).body; T=c.request('GET','/tasks/%d'%h).body
    V=A('POST',b,{**view,'done_bucket_id':done}); K=lambda **k:A('POST','/tasks/%d'%h,{**T,**k})
    B=lambda f,**v:A('POST','/tasks/bulk',{'task_ids':[h],'fields':f,'values':v})
    print('done_at',T['done_at'],'index',T['index'])
    tog=[K(done=False),K(done=True)]
    go(lab,'toggle only',tog); go(lab,'done col + toggle',[V,*tog])
    go(lab,'+ resave with done_at',[V,*tog,K()])
    go(lab,'+ bulk done_at',[V,*tog,B(['done_at'],done_at=T['done_at'])])
    go(lab,'bulk toggle',[V,B(['done'],done=False),B(['done'],done=True)])
    go(lab,'bulk toggle + done_at together',[V,B(['done'],done=False),B(['done','done_at'],done=True,done_at=T['done_at'])])
    go(lab,'bulk toggle alone + done_at',[B(['done'],done=False),B(['done','done_at'],done=True,done_at=T['done_at'])])
    go(lab,'round trip + bulk index',[K(project_id=other),K(),B(['index'],index=T['index'])])
    go(lab,'round trip bulk',[B(['project_id'],project_id=other),B(['project_id','index'],project_id=r['project'],index=T['index'])])
    go(lab,'undo via done col=Doing',[A('POST',b,{**view,'done_bucket_id':r['column']}),A('POST','%s/buckets/%d/tasks'%(b,done),{'task_id':h}),K()])
if 'W5' in which:
  with SeededLab(WORLDS['W5']) as lab:
    r=lab.refs; f='/filters/%d'%r['filter']
    with lab.fresh_copy() as c: F=c.request('GET',f).body
    today=sorted(t for t,x in {**d.TASKS,**d.EDGE_TASKS}.items() if x and x[0]==0)
    flt=lambda **k:A('POST',f,{**F,'filters':{**F['filters'],**k}})
    dup=[A('PUT','/projects/%d/tasks'%r['project'],{'title':t,'description':'zz'}) for t in today]
    go(lab,'nulls only',[flt(filter_include_nulls=True)]); go(lab,'nulls + s=zz',[flt(filter_include_nulls=True,s='zz')])
    go(lab,'s=zz + dup',[flt(s='zz'),*dup]); go(lab,'dup only',dup); go(lab,'nulls + s=zz + dup',[flt(filter_include_nulls=True,s='zz'),*dup])
if 'W3' in which:
  with SeededLab(WORLDS['W3']) as lab:
    r=lab.refs; p=r['project']; tb=r['table']
    with lab.fresh_copy() as c:
        P=c.request('GET','/projects/%d'%p).body; O=c.request('GET','/projects/%d'%r['other_project']).body
        dupid=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]; VV=c.request('GET','/projects/%d/views/%d'%(p,tb)).body
        T=c.request('GET','/tasks/%d'%dupid).body
        print(iw.check(ida.Strict(c),r))
    N=lambda **k:A('POST','/projects/%d'%p,{**P,'identifier':'WRF',**k}); pos=lambda t,x:A('POST','/tasks/%s/position'%t,{'project_view_id':tb,'position':x})
    go(lab,'name',[N()]); go(lab,'name twice',[N(),N()]); go(lab,'archive+unarchive',[N(is_archived=True),N(is_archived=False)])
    go(lab,'reparent and back',[N(parent_project_id=r['other_project']),N(parent_project_id=0)])
    go(lab,'position in project body',[N(position=0)])
    go(lab,'name + task update w position',[N(),A('POST','/tasks/%d'%dupid,{**T,'position':1000.0})])
    go(lab,'name + new task',[N(),A('PUT','/projects/%d/tasks'%p,{'title':'x'})])
    go(lab,'name + view resave',[N(),A('POST','/projects/%d/views/%d'%(p,tb),VV)])
    go(lab,'name + view filter index',[N(),A('POST','/projects/%d/views/%d'%(p,tb),{**VV,'filter':{'filter':'index > 0'}})])
    go(lab,'name + pos by identifier',[N(),pos('WRF-25',1000.0)]); go(lab,'name + pos on other project task',[N(),pos(26,0)])
    go(lab,'pos 0 only',[pos(dupid,0)]); go(lab,'name+pos 0',[N(),pos(dupid,0)]); 
    go(lab,'name + bulk position',[N(),A('POST','/tasks/bulk',{'task_ids':[dupid],'fields':['position'],'values':{'position':1000.0}})])
    go(lab,'name + server setting (restart)',[N(),Action.server_setting('service.enabletotp','false')])
