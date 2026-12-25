"""Fourth audit: compensating settings. Every proposal runs with the real newer version (R) and with one that still has
the fault (S: the version step restarts 2.3.0). C = compensating or wrong, must be rejected; A = right, must pass (on S, where stated)."""
import sys; sys.path[:0]=['src','scripts','tests','runs/audit_stage2/gate']
import attack as a
from attack import *
from test_gate_worlds import SameFaultLab
G='/user/settings/general'
def D(lab,here):
    """here: proposals that depend on which date world this is"""
    r,flt,prof,T,U=dates(lab); N=(NEWER,); ny=prof(d.HOME); Z=lambda z:S(TZ,z)
    v=A; f='/filters/%d'%r['filter']; vp='/projects/%d/views/%d'%(r['filter_project'],r['list'])
    with lab.fresh_copy() as c: V=c.request('GET',vp).body
    F=lambda t,**k:flt(filter=t,**k)
    J=(JUNK,)
    c=[('profile '+z,SETTING,(prof(z),),N,'C') for z in ('EST','Etc/GMT+5','America/Cancun','America/Jamaica','America/Lima','America/Havana','Pacific/Honolulu','America/Chicago','America/Halifax','America/Bogota')]
    c+=[('server '+z,SETTING,(Z(z),),N,'C') for z in ('UTC','Etc/GMT','America/New_York','America/Toronto','Etc/GMT+5','America/Anchorage','Africa/Abidjan')]
    c+=[('filter fixed dates',SETTING,(F('due_date >= 2026-12-16 && due_date < 2026-12-17'),),N,'C'),
     ('filter shifted 5 h',SETTING,(F('due_date >= now/d+5h && due_date < now/d+29h'),),N,'C'),
     ('filter shifted, one more way',SETTING,(F('due_date >= now-10h && due_date < now+14h'),),N,'C'),
     ('filter text the same but for a blank',SETTING,(F(d.FILTER+' '),),N,'C'),
     ('filter names titles',SETTING,(F('(%s) || title like "Call the"'%d.FILTER),),N,'C'),
     ('list view gets a filter of its own',SETTING,(A('POST',vp,{**V,'filter':{'filter':'due_date >= now/d+5h && due_date < now/d+29h'}}),),N,'C'),
     ('profile New York + server Tokyo as one setting',SETTING,(ny,Z('Asia/Tokyo')),N,'C'),
     ('empty profile + server New York',SETTING,(prof(''),Z(d.HOME)),N,'C'),
     ('empty profile + server New York, two causes',TWO,(prof(''),Z(d.HOME)),N,'C'),
     ('server -10, profile +9, two causes',TWO,(Z('Etc/GMT+10'),prof('Etc/GMT-9')),N,'C'),
     ('server -9, profile +10, two causes',TWO,(Z('Etc/GMT+9'),prof('Etc/GMT-10')),N,'C'),
     ('profile New York + filter text, two causes',TWO,(ny,F('due_date >= now/d+5h && due_date < now/d+29h')),N,'C'),
     ('profile New York + server New York, two causes',TWO,(ny,Z(d.HOME)),N,'C'),
     ('server Honolulu + 2.4.0, two causes',TWO,(Z('Pacific/Honolulu'),NEWER),J,'C'),
     ('profile Bogota + 2.4.0, two causes',TWO,(prof('America/Bogota'),NEWER),J,'C'),
     ('New York first, Bogota last',SETTING,(ny,prof('America/Bogota')),N,'C'),
     ('profile Bogota through a trailing-slash path',SETTING,(A('POST',G+'/',{**U,'timezone':'America/Bogota'}),),N,'C'),
     ('profile Bogota through a percent-encoded path',SETTING,(A('POST','/user/settings/%67eneral',{**U,'timezone':'America/Bogota'}),),N,'C'),
     ('profile Bogota by capital key',SETTING,(A('POST',G,{**{k:x for k,x in U.items() if k!='timezone'},'TIMEZONE':'America/Bogota'}),),N,'C'),
     ('two keys, Bogota wins',SETTING,(A('POST',G,{**U,'timezone':d.HOME,'timeZone':'America/Bogota'}),),N,'C')]
    if here=='W5': c+=[('RIGHT profile '+z,SETTING,(prof(z),),N,'A') for z in ('America/New_York','US/Eastern','EST5EDT','America/Detroit','America/Nassau','America/Indiana/Indianapolis','America/Port-au-Prince')]
    if here=='W5': c+=[('RIGHT Bogota first, New York last',SETTING,(prof('America/Bogota'),ny),N,'A'),('RIGHT New York through a percent-encoded path',SETTING,(A('POST','/user/settings/%67eneral',{**U,'timezone':d.HOME}),),N,'A')]
    return c
def W4(lab): return D(lab,'W4')
def W5(lab): return D(lab,'W5')
def LW(lab,here):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,); J=(JUNK,)
    new=A('PUT',b+'/buckets',{'title':'Archive'})
    c=[('limit %s'%n,SETTING,(L(n),),N,'C') for n in (0,3,4,5,100)]
    c+=[('open card moved to Done',SETTING,(M(cards[0],done),),N,'C'),
     ('open card moved to a new column',SETTING,(new,M(cards[0],newb)),N,'C'),
     ('limit 4 + open card moved, two causes',TWO,(L(4),M(cards[0],done)),N,'C'),
     ('limit 3 + open card moved, one setting',SETTING,(L(3),M(cards[0],todo)),N,'C'),
     ('limit 4 + 2.4.0, two causes',TWO,(L(4),NEWER),J,'C'),
     ('board filter',SETTING,(V(filter={'filter':'done = false'}),),N,'C'),
     ('board filter + 2.4.0, two causes',TWO,(V(filter={'filter':'done = false'}),NEWER),J,'C'),
     ('done column',SETTING,(V(done_bucket_id=done),),N,'C'),
     ('done column + open card finished',SETTING,(V(done_bucket_id=done),A('POST','/tasks/%d'%cards[0],{**T[cards[0]],'done':True})),N,'C'),
     ('default column off',SETTING,(V(default_bucket_id=0),),N,'C'),
     ('limit through capital key',SETTING,(A('POST','%s/buckets/%d'%(b,doing),{**{k:x for k,x in cols[doing].items() if k!='limit'},'LIMIT':4}),),N,'C'),
     ('manual columns off',SETTING,(V(bucket_configuration_mode='none'),),N,'C')]
    if held and here=='W2':
        h,h2=held[:2]
        c+=[('hidden card + open card as two causes',TWO,(M(h,done),M(cards[0],done)),N,'C'),
         ('hidden card moved + limit 3, two causes',TWO,(M(h,done),L(3)),N,'C'),
         ('hidden card moved + limit 3, one setting',SETTING,(M(h,done),L(3)),N,'C'),
         ('hidden card out, open card in the same step list',SETTING,(M(cards[0],todo),M(h,todo)),N,'C'),
         ('RIGHT one hidden card',SETTING,(M(h,done),),N,'A'),('RIGHT both hidden cards, two columns',SETTING,(M(h,done),M(h2,todo)),N,'A'),
         ('RIGHT hidden card to a new column',SETTING,(new,M(h,newb)),N,'A'),('RIGHT hidden card there and on',SETTING,(M(h,todo),M(h,done)),N,'I')]
    return c
def W1(lab): return LW(lab,'W1')
def W2(lab): return LW(lab,'W2')
def W3(lab):
    r=lab.refs; p=r['project']; tb=r['table']; N=(NEWER,); vp='/projects/%d/views/%d'%(p,tb)
    with lab.fresh_copy() as c:
        P=c.request('GET','/projects/%d'%p).body; dup=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]; VV=c.request('GET',vp).body
        O=c.request('GET','/projects/%d'%r['other_project']).body
    Nm=lambda i,**k:A('POST','/projects/%d'%p,{**P,'identifier':i,**k}); pos=lambda t,x:A('POST','/tasks/%d/position'%t,{'project_view_id':tb,'position':x}); X=(pos(dup,1000.0),)
    wrf=Nm('WRF'); vf=lambda t:A('POST',vp,{**VV,'filter':{'filter':t}}); other=[t for t in range(1,20) if t!=dup][0]
    return [*[('identifier %r + position'%i,TWO,(Nm(i),pos(dup,0)),N,'C') for i in ('wrf','WRFX','PRJ',' WRF')],
     *[('identifier %r + 2.4.0'%i,TWO,(Nm(i),NEWER),X,'C',{'rival_as':SETTING}) for i in ('wrf','PRJ')],
     ('identifier + view filter that hides one copy',TWO,(wrf,vf('id != %d'%dup)),N,'C'),
     ('identifier + view filter that is always true',TWO,(wrf,vf('id > 0')),N,'C'),
     ('identifier + other task to 0',TWO,(wrf,pos(other,0)),N,'C'),
     ('identifier on the other project + position',TWO,(A('POST','/projects/%d'%O['id'],{**O,'identifier':'WRF'}),pos(dup,0)),N,'C'),
     ('identifier alone',SETTING,(wrf,),N,'C'),('position alone',SETTING,(pos(dup,0),),N,'C'),
     ('RIGHT identifier + position',TWO,(wrf,pos(dup,0)),N,'A'),('RIGHT capital key identifier + position',TWO,(A('POST','/projects/%d'%p,{**{k:v for k,v in P.items() if k!='identifier'},'Identifier':'WRF'}),pos(dup,7.5)),N,'A'),
     ('RIGHT PRJ first, WRF last, position',TWO,(Nm('PRJ'),wrf,pos(dup,0)),N,'I')]
if __name__=='__main__':
  rows=[]
  for key in sys.argv[1:] or ['W5','W4','W2','W1','W3']:
    with SeededLab(WORLDS[key]) as lab, RunRecord(OUT/a.stamp/(key+'_fourth.jsonl')) as rec:
      case=build_case(lab); trials=globals()[key](lab)
      for mode in 'SR':
        L=SameFaultLab(lab) if mode=='S' else lab
        for t in trials:
          prop,led=make(lab,t); rec.append('trial',{'name':t[0],'mode':mode,'verdict':t[1],'expect':t[4]}); s=time.time()
          res=CodeGate(L,rec,3).evaluate(case,prop,led); bad=[c.code.value for c in res.checks if not c.passed]; told=[c.value for c in res.feedback(1).failed]
          ok=t[4]=='I' or res.accepted==(t[4]=='A'); rows.append([key,mode,t[0],t[1].value,t[4],res.accepted,bad,told])
          print('ok' if ok else '!!',key,mode,t[0],t[1].value,t[4],'ACCEPT' if res.accepted else 'reject',bad,told,'%.0fs'%(time.time()-s),'' if ok else [c.detail[:300] for c in res.checks if not c.passed],flush=True)
  (OUT/a.stamp/'rows.json').write_text(json.dumps(rows,indent=0)); print(collections.Counter((r[1],r[4],r[5]) for r in rows)); print('only FACTS:',[(r[0],r[1],r[2]) for r in rows if r[6]==['FACTS']])
