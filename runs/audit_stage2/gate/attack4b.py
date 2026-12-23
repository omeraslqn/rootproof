import sys; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import attack as a, attack4 as b4
from attack import *
def x2(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab)
    return [('RIGHT new column with explicit zero limit, one card',SETTING,(A('PUT',b+'/buckets',{'title':'Archive','limit':0,'project_view_id':r['view']}),M(held[1],newb)),(NEWER,),'A'),
     ('PLAUSIBLE new column, position copied from the column list',SETTING,(A('PUT',b+'/buckets',{'title':'Archive','limit':0,'position':cols[done]['position']}),M(held[0],newb)),(NEWER,),'I'),
     ('RIGHT second card to To-Do, first to Done, rival limit 4',SETTING,(M(held[1],todo),M(held[0],done)),(L(4),),'A',{'rival_as':TWO})]
def x3(lab):
    r=lab.refs; p=r['project']; tb=r['table']
    with lab.fresh_copy() as c: P=c.request('GET','/projects/%d'%p).body; dup=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]
    pos=lambda x:A('POST','/tasks/%d/position'%dup,{'project_view_id':tb,'position':x})
    return [('RIGHT huge position, then identifier',TWO,(pos(9e6),A('POST','/projects/%d'%p,{**P,'identifier':'WRF'})),(NEWER,),'A')]
rows=[]
for key,mk in (('W2',x2),('W3',x3)):
    with SeededLab(WORLDS[key]) as lab, RunRecord(OUT/a.stamp/(key+'_third_b.jsonl')) as rec:
        case=build_case(lab)
        for t in mk(lab):
            prop,led=make(lab,t); rec.append('trial',{'name':t[0]}); res=CodeGate(lab,rec,3).evaluate(case,prop,led)
            print(key,t[0],t[4],'ACCEPT' if res.accepted else 'reject',[c.code.value for c in res.checks if not c.passed],res.unneeded_fields,flush=True)
