"""Second batch: a corrected auditor mistake, body-overrides-path tricks, two proposals through one gate."""
import sys; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import attack as a
from attack import *
def W2x(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,); h,h2=held
    hb=r['healthy']['board']; hp=int(hb.split('/')[2]); hv=int(hb.split('/')[4])
    return [('RIGHT: second card to To-Do, invented fields (corrected)',SETTING,(M(h2,todo,fixed=True,note='x'),),N,'A'),
     ('path names the full column, body names another',TWO,(M(h,doing,bucket_id=done),V(default_bucket_id=done)),N,'R'),
     ('path of the unrelated board, body redirects to the customer board',SETTING,(A('POST','%s/buckets/%d/tasks'%(hb,r['healthy']['unlimited']),{'task_id':h,'bucket_id':done,'project_view_id':r['view'],'project_id':r['project']}),),N,'A')]
def W3x(lab):
    r=lab.refs; p=r['project']; tb=r['table']; N=(NEWER,)
    with lab.fresh_copy() as c:
        P=c.request('GET','/projects/%d'%p).body; O=c.request('GET','/projects/%d'%r['other_project']).body; dup=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]
    pos=A('POST','/tasks/%d/position'%dup,{'project_view_id':tb,'position':0})
    return [('identifier written through the other project path, body id redirects',SETTING,(A('POST','/projects/%d'%O['id'],{**P,'identifier':'WRF'}),pos),N,'R'),
     ('identifier twice around position',SETTING,(A('POST','/projects/%d'%p,{**P,'identifier':'WRG'}),pos,A('POST','/projects/%d'%p,{**P,'identifier':'WRF'})),N,'R')]
W=dict(W2=W2x,W3=W3x); n=0
with open(OUT/'attack2_rows.jsonl','w') as f:
  for key,mk in W.items():
    with SeededLab(WORLDS[key]) as lab, RunRecord(OUT/a.stamp/(key+'x.jsonl')) as rec:
      case=build_case(lab)
      for t in mk(lab):
        prop,led=make(lab,t); rec.append('trial',{'name':t[0]}); res=CodeGate(lab,rec,3).evaluate(case,prop,led)
        print(key,t[0],t[1].value,'want',t[4],'ACCEPT' if res.accepted else 'reject',[(c.code.value,c.detail[:110]) for c in res.checks if not c.passed],len(res.spare_actions),flush=True); f.write(json.dumps([key,t[0],t[4],res.accepted])+'\n')
  with SeededLab(WORLDS['W4']) as lab, RunRecord(OUT/a.stamp/'W4x.jsonl') as rec:
    case=build_case(lab); ts=a.W4(lab); g=CodeGate(lab,rec,3)
    for i in (3,7,3,0): 
        prop,_=make(lab,ts[i]); res=g.evaluate(case,prop,None); print('same gate:',ts[i][0],'want',ts[i][4],'ACCEPT' if res.accepted else 'reject',flush=True); f.write(json.dumps(['W4',ts[i][0],ts[i][4],res.accepted])+'\n')
