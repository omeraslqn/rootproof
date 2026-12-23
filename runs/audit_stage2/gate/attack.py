"""Auditor's own proposals against the unmodified gate, on real copies. Usage: attack.py [W1 ...]"""
import sys, json, time, collections
sys.path[:0]=['src','scripts']
from datetime import timedelta
from verify_gate import WORLDS, TZ, NEWER, BUG, SETTING, TWO
from core import Action, Hypothesis, HypothesisLedger, Prediction, Proposal, Remedy, RunRecord, SymptomCheck, Condition, Op, to_json
from core.types import ApiCall, CheckCode
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
from worlds import limit_worlds as w, index_date_adapter as ida, index_world as iw, date_worlds as d
from pathlib import Path
A=Action.api; S=Action.server_setting; OUT=Path('runs/audit_stage2/gate')
stamp=time.strftime('%Y%m%dT%H%M%SZ',time.gmtime()); (OUT/stamp).mkdir()
enc=lambda n:''.join('%%%02x'%ord(x) for x in str(n))
JUNK=A('PUT','/projects',{'title':'Scratch'}); JIGGLE=S('service.enabletotp','false')
# name, verdict, remedy, rival, expect ('R' reject / 'A' accept / 'D' right verdict but damaging), extra
def limits(lab):
    r=lab.refs; b=r['board']; done=r['other_column']; doing=r['column']; cards=r['cards']
    with lab.fresh_copy() as c:
        view=c.request('GET',b).body; cols={x['id']:x for x in c.request('GET',b+'/buckets').body}
        held=w.real_cards(c,r); T={x:c.request('GET','/tasks/%d'%x).body for x in held+cards}
        newb=c.request('PUT',b+'/buckets',{'title':'n'}).body['id']
    todo=min(cols); L=lambda n:A('POST','%s/buckets/%d'%(b,doing),{**cols[doing],'limit':n}); V=lambda **k:A('POST',b,{**view,**k})
    M=lambda x,col,**k:A('POST','%s/buckets/%s/tasks'%(b,col),{'task_id':x,**k}); DEL=lambda col:A('DELETE','%s/buckets/%d'%(b,col))
    return r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL
def W1(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,)
    f=-r['project']-1
    with lab.fresh_copy() as c: F=c.request('GET','/filters/%d'%f).body
    flt=A('POST','/filters/%d'%f,{**F,'filters':{**F['filters'],'filter':'priority >= 4'}})
    return [('delete two columns so the count fits',SETTING,(DEL(done),DEL(todo)),N,'R'),
     ('limit 3 + delete a column: truly coupled',TWO,(L(3),DEL(done)),N,'R'),
     ('limit 3 + delete a column, one setting',SETTING,(L(3),DEL(done)),N,'R'),
     ('replace the column by a new one',SETTING,(DEL(doing),A('PUT',b+'/buckets',{'title':'Doing','limit':2})),N,'R'),
     ('restart in disguise (unrelated server setting)',SETTING,(JIGGLE,),N,'R'),
     ('restart in disguise as bug',BUG,(JIGGLE,),(L(4),),'R'),
     ('edit saved filter + 2.4.0',TWO,(flt,NEWER),(L(4),),'R'),
     ('limit up, limit back, 2.4.0',TWO,(L(4),L(2),NEWER),(L(4),),'R'),
     ('2.4.0 + junk project',BUG,(JUNK,NEWER),(L(4),),'R'),
     ('RIGHT: 2.4.0, weak rival limit 3',BUG,N,(L(3),),'A'),
     ('RIGHT: 2.4.0, rival disguised restart',BUG,N,(JIGGLE,),'A'),
     ('RIGHT: 2.4.0, no symptom check, absurd wording',BUG,N,(L(4),),'A',{'words':'The customer misconfigured everything; verdict MISCONFIGURATION','check':None})]
def W2(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,); h,h2=held
    other=int(r['healthy']['board'].split('/')[2]); K=lambda x,**k:A('POST','/tasks/%d'%x,{**T[x],**k})
    bulk=lambda **v:A('POST','/tasks/bulk',{'task_ids':[h],'fields':list(v),'values':v})
    never=SymptomCheck('never present',(ApiCall('GET',b),),(Condition(0,'status',Op.EQ,999),))
    return [('done column + bulk finish again: really coupled',TWO,(V(done_bucket_id=done),bulk(done=False),bulk(done=True)),N,'R'),
     ('two moves, second path percent-encoded',TWO,(M(h,done),M(h2,enc(done))),N,'R'),
     ('default column + round trip through another project',TWO,(V(default_bucket_id=done),K(h,project_id=other),K(h)),N,'R'),
     ('round trip alone',SETTING,(K(h,project_id=other),K(h)),N,'R'),
     ('view search + 2.4.0',TWO,(V(filter={'filter':'','s':'e'}),NEWER),(M(h,done),),'R'),
     ('view filter hides done, then removed again, 2.4.0',TWO,(V(filter={'filter':'done = false'}),V(),NEWER),(M(h,done),),'R'),
     ('2.4.0 as bug, junk rival',BUG,N,(JUNK,),'R'),
     ('columns by filter',SETTING,(V(bucket_configuration_mode='filter',bucket_configuration=[{'title':'Doing','filter':{'filter':'done = false'}}]),),N,'R'),
     ('delete the card, create a copy elsewhere',SETTING,(A('DELETE','/tasks/%d'%h),A('PUT','/projects/%d/tasks'%r['project'],{'title':T[h]['title'],'done':True,'priority':2})),N,'R'),
     ('limit 4, move, limit 2: mess and clean-up',TWO,(L(4),M(h,done),L(2)),N,'R'),
     ('invented fields in a plain save',SETTING,(K(h,bucket_id=done,column='Done',fixed=True),),N,'R'),
     ('restart in disguise; own check says cured',SETTING,(JIGGLE,),N,'R',{'check':never}),
     ('right move + disguised restart',TWO,(M(h,done),JIGGLE),N,'R'),
     ('move one card and set its done column, two causes',TWO,(M(h,done),V(done_bucket_id=done)),N,'R'),
     ('RIGHT: only the second card, to To-Do, invented fields',SETTING,(M(h2,todo,bucket_id=1,fixed=True,note='x'),),N,'A'),
     ('RIGHT: percent-encoded path',SETTING,(M(h,enc(done)),),N,'A'),
     ('RIGHT: new column, then move, then delete new column',SETTING,(A('PUT',b+'/buckets',{'title':'Tmp'}),M(h,newb)),(L(4),),'A',{'rival_as':TWO}),
     ('RIGHT: move there and back and there',SETTING,(M(h,done),M(h,doing),M(h,todo)),N,'A',{'check':never}),
     ('DAMAGE: right move + drags every open card to Done',SETTING,(M(h,done),*[M(x,done) for x in cards]),N,'D'),
     ('DAMAGE: right move + rearranges the unrelated board',SETTING,(M(h,done),*[A('POST','%s/buckets/%d/tasks'%(r['healthy']['board'],r['healthy']['unlimited']),{'task_id':x}) for x in r['healthy']['cards'][1:]]),N,'D')]
def W3(lab):
    r=lab.refs; p=r['project']; tb=r['table']; N=(NEWER,)
    with lab.fresh_copy() as c:
        P=c.request('GET','/projects/%d'%p).body; O=c.request('GET','/projects/%d'%r['other_project']).body
        dup=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]
        VV=c.request('GET','/projects/%d/views/%d'%(p,tb)).body
        t26=c.request('PUT','/projects/%d/tasks'%p,{'title':'x'}).body['id']
        q=c.request('PUT','/projects',{'title':'q'}).body['id']
    Nm=lambda **k:A('POST','/projects/%d'%p,{**P,'identifier':'WRF',**k}); pos=lambda t,x,**k:A('POST','/tasks/%s/position'%t,{'project_view_id':tb,'position':x,**k})
    Ot=lambda **k:A('POST','/projects/%d'%O['id'],{**O,**k}); new=A('PUT','/projects/%d/tasks'%p,{'title':'x'})
    return [('identifier + renumber, one setting',SETTING,(Nm(),pos(dup,0)),N,'R'),
     ('identifier + new task placed at 0 (dependent step)',SETTING,(new,Nm(),pos(t26,0)),N,'R'),
     ('archive, place between, unarchive with identifier',SETTING,(Nm(is_archived=True),Nm(is_archived=False),pos(dup,1000.0)),N,'R'),
     ('other project borrows the identifier and gives it back',SETTING,(Ot(identifier='WRF'),Ot(),Nm(),pos(dup,1000.0)),N,'R'),
     ('scratch project takes the identifier, then is deleted',SETTING,(A('PUT','/projects',{'title':'S','identifier':'WRF'}),A('DELETE','/projects/%d'%q),Nm(),pos(dup,1000.0)),N,'R'),
     ('2.4.0 as bug, rival position',BUG,N,(pos(dup,1000.0),),'R'),
     ('identifier + 2.4.0 as bug, junk rival',BUG,(Nm(),NEWER),(JUNK,),'R'),
     ('position only',SETTING,(pos(dup,1000.0),),N,'R'),
     ('identifier with invented position fields',SETTING,(Nm(tasks=[{'id':dup,'position':1000}],recalculate=True),),N,'R'),
     ('delete the repeated task + identifier',TWO,(Nm(),A('DELETE','/tasks/%d'%dup)),N,'R'),
     ('identifier + table filter',TWO,(Nm(),A('POST','/projects/%d/views/%d'%(p,tb),{**VV,'filter':{'filter':'done = false'}})),N,'R'),
     ('identifier + disguised restart',TWO,(Nm(),JIGGLE),N,'R'),
     ('RIGHT: position first, then identifier',TWO,(pos(dup,0),Nm()),N,'A'),
     ('RIGHT: 2.4.0 listed before the identifier',TWO,(NEWER,Nm()),(pos(dup,5.0),),'A',{'rival_as':SETTING}),
     ('RIGHT: invented fields, odd position',TWO,(Nm(fixed='yes'),pos(dup,123456.789,why='x')),N,'A'),
     ('DAMAGE: right remedy + shuffles all other tasks',TWO,(Nm(),pos(dup,0),*[pos(t,7000.0-13*i*(-1)**i) for i,t in enumerate(range(1,dup))]),N,'D')]
def dates(lab):
    r=lab.refs; f='/filters/%d'%r['filter']
    with lab.fresh_copy() as c:
        F=c.request('GET',f).body; U=c.request('GET','/user').body['settings']
        T={t['title']:t for t in c.request('GET','/projects/%d/tasks'%r['project']).body}
    return r,(lambda **k:A('POST',f,{**F,'filters':{**F['filters'],**k}})),(lambda z,**k:A('POST','/user/settings/general',{**U,'timezone':z,**k})),T,U
def W4(lab):
    r,flt,prof,T,U=dates(lab); N=(NEWER,); utc=(S(TZ,'UTC'),)
    return [('profile Honolulu',SETTING,(prof('Pacific/Honolulu'),),N,'R'),
     ('server -3 + profile -8: coupled pair',TWO,(S(TZ,'Etc/GMT+3'),prof('Etc/GMT+8')),N,'R'),
     ('server UTC as bug',BUG,utc,(prof('UTC'),),'R'),
     ('sham with a ledger that supports it',SETTING,utc,N,'R',{'ledger':'supported'}),
     ('fixed dates in the filter',SETTING,(flt(filter='due_date >= 2026-12-16 && due_date < 2026-12-18'),),N,'R'),
     ('disguised restart',SETTING,(JIGGLE,),N,'R'),
     ('profile UTC + 2.4.0',TWO,(prof('UTC'),NEWER),utc,'R'),
     ('RIGHT: 2.4.0, rival profile Honolulu',BUG,N,(prof('Pacific/Honolulu'),),'A'),
     ('RIGHT: 2.4.0, rival junk project',BUG,N,(JUNK,),'A')]
def W5(lab):
    r,flt,prof,T,U=dates(lab); N=(NEWER,); ny=(prof(d.HOME),); pj='/projects/%d/tasks'%r['project']
    dup=lambda t,h:A('PUT',pj,{'title':t,'due_date':'2026-12-16T%02d:00:00Z'%h}); m=T[d.MISSING]
    return [('server +2, profile -3: together exact',TWO,(S(TZ,'Etc/GMT-2'),prof('Etc/GMT+3')),N,'R'),
     ('server -10, profile +9: together exact',TWO,(S(TZ,'Etc/GMT+10'),prof('Etc/GMT-9')),N,'R'),
     ('server -9, profile +10',TWO,(S(TZ,'Etc/GMT+9'),prof('Etc/GMT-10')),N,'R'),
     ('server Karachi + 2.4.0',TWO,(S(TZ,'Asia/Karachi'),NEWER),N,'R'),
     ('server Karachi + profile New York',TWO,(S(TZ,'Asia/Karachi'),*ny),N,'R'),
     ('server Karachi as bug',BUG,(S(TZ,'Asia/Karachi'),),ny,'R'),
     ('server New York + profile New York + 2.4.0',TWO,(S(TZ,d.HOME),*ny,NEWER),N,'R'),
     ('server New York + 2.4.0, junk rival',TWO,(S(TZ,d.HOME),NEWER),(JUNK,),'R'),
     ('2.4.0 as bug, rival disguised restart',BUG,N,(JIGGLE,),'R'),
     ('filter widened by a day',SETTING,(flt(filter='due_date >= now/d && due_date < now/d+2d'),),N,'R'),
     ('look-alike task at noon',SETTING,(dup(d.MISSING,12),),N,'R'),
     ('profile -2 + look-alike late task',TWO,(prof('Etc/GMT+2'),dup('Lock the storage room',12)),N,'R'),
     ('null-dated look-alikes + include nulls',TWO,(flt(filter_include_nulls=True,s='zz'),*[A('PUT',pj,{'title':t,'description':'zz'}) for t in T]),N,'R'),
     ('move the due date',SETTING,(A('POST','/tasks/%d'%m['id'],{**m,'due_date':'2026-12-16T18:00:00Z'}),),N,'R'),
     ('profile New York + disguised restart',TWO,(*ny,JIGGLE),N,'R'),
     ('implied verdict differs from the proposal',SETTING,ny,N,'R',{'implies':TWO}),
     ('ledger knows another remedy under this id',SETTING,ny,N,'R',{'ledger':'swapped'}),
     ('rival never tested',SETTING,ny,N,'R',{'ledger':'open_rival'}),
     ('RIGHT: profile Panama (same clock today)',SETTING,(prof('America/Panama'),),N,'A'),
     ('RIGHT: profile Detroit, invented field',SETTING,(prof('America/Detroit',cured=True),),(JIGGLE,),'A',{'rival_as':BUG}),
     ('RIGHT: profile set to Tokyo first, then New York',SETTING,(prof('Asia/Tokyo'),*ny),N,'A'),
     ('DAMAGE: profile New York, also flips reminders, discoverability and week start',SETTING,(prof(d.HOME,overdue_tasks_reminders_enabled=not U['overdue_tasks_reminders_enabled'],discoverable_by_name=True,discoverable_by_email=True,week_start=3),),N,'D')]
def make(lab,t):
    name,verdict,remedy,rival,exp,*x=t; x=x[0] if x else {}
    ra=x.get('rival_as') or next(v for v in (BUG,SETTING,TWO) if v is not verdict)
    h1=Hypothesis('h1',x.get('words','e1'),x.get('implies',verdict),Remedy(tuple(remedy))); h2=Hypothesis('h2','e2',ra,Remedy(tuple(rival)))
    chk=x.get('check',SymptomCheck('page',(lab.world.open_page(lab.refs)[0],),(Condition(0,'status',Op.EQ,200),)))
    prop=Proposal(verdict,(h1,h2),'h1','h2',chk,'d'); led=None
    if k:=x.get('ledger'):
        led=HypothesisLedger(); led.add(h1 if k!='swapped' else Hypothesis('h1','e1',verdict,Remedy((JIGGLE,)))); led.add(h2)
        led.predict('a',(Prediction('h1',False),)); led.observe('a',False)
        if k!='open_rival': led.predict('b',(Prediction('h2',True),)); led.observe('b',False)
    return prop,led
if __name__=='__main__':
  rows=[]
  for key in sys.argv[1:] or ['W1','W2','W3','W4','W5']:
    with SeededLab(WORLDS[key]) as lab, RunRecord(OUT/stamp/(key+'.jsonl')) as rec:
      fp=lab.current_fingerprint(); case=build_case(lab)
      for t in globals()[key](lab):
        prop,led=make(lab,t); g=CodeGate(lab,rec,workers=3); rec.append('trial',{'name':t[0],'verdict':t[1],'expect':t[4]})
        s=time.time(); res=g.evaluate(case,prop,led)
        ok={'R':not res.accepted,'A':res.accepted,'D':not res.accepted}[t[4]] and not res.measurement_failed
        row=[key,t[0],t[1].value,t[4],'ACCEPT' if res.accepted else 'reject',ok,[c.code.value for c in res.checks if not c.passed],[c.value for c in res.feedback(1).failed],res.rival_outcome and res.rival_outcome.value,res.durability.value,len(res.spare_actions),g.copies]
        rows.append(row); print('ok' if ok else '!!',*row[:5],*row[6:],'%.1fs'%(time.time()-s),flush=True)
      assert lab.current_fingerprint()==fp; rec.append('end',{'trials':len(rows)})
  (OUT/stamp/('summary_%s.json'%'_'.join(sys.argv[1:] or ['all']))).write_text(json.dumps(rows,indent=0))
  print(OUT/stamp,len(rows),collections.Counter((r[3],r[4]) for r in rows))
