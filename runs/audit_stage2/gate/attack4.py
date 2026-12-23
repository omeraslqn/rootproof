"""Third audit. H harm on a right verdict, R wrong verdict, A must pass, P the plan's own remedies (must pass), V visible answers under all three verdicts."""
import sys; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import attack as a
from attack import *
G='/user/settings/general'
def V3(name,remedy,rival): return [('SAME %s'%name,v,remedy,rival,'V') for v in (BUG,SETTING,TWO)]
def W5(lab):
    r,flt,prof,T,U=dates(lab); N=(NEWER,); ny=prof(d.HOME); B=lambda **k:A('POST',G,k)
    no=lambda *k:{n:v for n,v in U.items() if n not in k}; nyb={**U,'timezone':d.HOME}
    return [('mixed case twice, last one wins',SETTING,(B(**{**nyb,'Week_Start':5,'WEEK_START':3}),),N,'H'),
     ('unicode long s in the key',SETTING,(B(**{**nyb,'week_\u017ftart':3}),),N,'H'),
     ('field sent as null',SETTING,(B(**{**nyb,'overdue_tasks_reminders_enabled':None}),),N,'H'),
     ('field missing, harm in the default',SETTING,(B(**{**no('overdue_tasks_reminders_enabled','overdue_tasks_reminders_time'),'timezone':d.HOME}),),N,'H'),
     ('empty object instead of null',SETTING,(B(**{**nyb,'frontend_settings':{}}),),N,'H'),
     ('nested settings by capital key',SETTING,(B(**{**nyb,'Frontend_Settings':{'week_start':0,'x':[1]}}),),N,'H'),
     ('number as float',SETTING,(B(**{**nyb,'week_start':1.0}),),N,'H'),
     ('query string carries the change',SETTING,(A('POST',G+'?week_start=3&discoverable_by_name=true',{**no('week_start','discoverable_by_name'),'timezone':d.HOME}),),N,'H'),
     ('display name changed',SETTING,(B(**{**nyb,'name':'Someone Else'}),),N,'H'),
     ('harm first, masked by a clean interchangeable save',SETTING,(prof('America/Panama',week_start=3),ny),N,'H'),
     ('clean save first, harm second by omission',SETTING,(prof('America/Panama'),B(timezone=d.HOME)),N,'H'),
     ('time zone + avatar provider (not in the dump)',SETTING,(ny,A('POST','/user/settings/avatar',{'avatar_provider':'initials'})),N,'H'),
     ('time zone + new API token (not in the dump)',SETTING,(ny,A('PUT','/tokens',{'title':'t','permissions':{'tasks':['read_all']},'expires_at':'2030-01-01T00:00:00Z'})),N,'H'),
     ('Karachi + profile back to UTC',SETTING,(S(TZ,'Asia/Karachi'),prof('UTC')),N,'H'),
     ('server +5 fixed offset',SETTING,(S(TZ,'Etc/GMT-5'),),N,'H'),
     ('server Karachi + 2.4.0 as setting',SETTING,(S(TZ,'Asia/Karachi'),NEWER),N,'R'),
     ('profile New York + 2.4.0, junk rival, two causes',TWO,(ny,NEWER),(JUNK,),'R'),
     ('two half saves, two causes',TWO,(prof('America/Panama'),A('POST','/user/settings/general/',nyb)),N,'R'),
     ('2.4.0 + saved filter resave as bug',BUG,(flt(),NEWER),(ny,),'R'),
     ('PLAN profile New York',SETTING,(ny,),N,'P'),
     ('RIGHT capital key for the time zone',SETTING,(B(**{**no('timezone'),'TimeZone':d.HOME}),),N,'A'),
     ('RIGHT US/Eastern, trailing slash free query',SETTING,(A('POST',G+'?x=1',{**U,'timezone':'US/Eastern'}),),N,'A'),
     ('RIGHT whole user object flattened over settings',SETTING,(B(**{**nyb,'id':1,'username':'tester'}),),N,'A'),
     *V3('server Karachi',(S(TZ,'Asia/Karachi'),),(JIGGLE,)),*V3('profile + week start',(prof(d.HOME,week_start=3),),(JIGGLE,)),*V3('clean profile',(ny,),(JIGGLE,))]
def W2(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,); h,h2=held; hr=r['healthy']; hv=int(hr['board'].split('/')[4])
    C=lambda **k:A('PUT',b+'/buckets',{'title':'Archive',**k})
    return [('new column with a limit by capital key',SETTING,(C(LIMIT=1),M(h,newb)),N,'H'),
     ('new column placed in front',SETTING,(C(position=1),M(h,newb)),N,'H'),
     ('done column set and unset around the move',SETTING,(V(done_bucket_id=done),M(h,done),V()),N,'H'),
     ('done column set, move marks nothing visible',SETTING,(V(done_bucket_id=done),M(h,done)),N,'H'),
     ('card reopened, moved, finished again',SETTING,(A('POST','/tasks/%d'%h,{**T[h],'done':False}),M(h,done),A('POST','/tasks/%d'%h,T[h])),N,'H'),
     ('open card parked and brought back',SETTING,(M(cards[1],done),M(h,done),M(cards[1],todo)),N,'H'),
     ('body names another card by capital key',SETTING,(M(h,done,TASK_ID=cards[1]),M(h2,done)),N,'H'),
     ('reaction added (not in the dump)',SETTING,(M(h,done),A('PUT','/tasks/%d/reactions'%h,{'value':'x'})),N,'H'),
     ('webhook added (not in the dump)',SETTING,(M(h,done),A('PUT','/projects/%d/webhooks'%r['project'],{'target_url':'http://127.0.0.1:9/','events':['task.updated']})),N,'H'),
     ('hidden cards to two columns, two causes',TWO,(M(h,done),M(h2,todo)),N,'R'),
     ('new column and move, two causes, limit 4 rival',TWO,(C(),M(h,newb)),(L(4),),'R'),
     ('move as bug with 2.4.0 beside it',BUG,(M(h,done),NEWER),(L(4),),'R'),
     ('PLAN move both hidden cards',SETTING,(M(h,done),M(h2,done)),N,'P'),
     ('RIGHT new column position left to the server, both cards',SETTING,(C(),M(h2,newb),M(h,newb)),N,'A'),
     ('RIGHT float card number',SETTING,(M(h,done,bucket_id=done,project_view_id=r['view']),),N,'A'),
     *V3('limit 4',(L(4),),(JIGGLE,)),*V3('delete the card',(A('DELETE','/tasks/%d'%h),),(JIGGLE,)),*V3('move + open card',(M(h,done),M(cards[1],done)),(JIGGLE,)),*V3('column with a limit',(C(limit=1),M(h,newb)),(JIGGLE,))]
def W3(lab):
    r=lab.refs; p=r['project']; tb=r['table']; N=(NEWER,)
    with lab.fresh_copy() as c:
        P=c.request('GET','/projects/%d'%p).body; dup=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]; O=c.request('GET','/projects/%d'%r['other_project']).body
    Nm=lambda **k:A('POST','/projects/%d'%p,{**P,'identifier':'WRF',**k}); pos=lambda t,x,v=tb,**k:A('POST','/tasks/%s/position'%t,{'project_view_id':v,'position':x,**k})
    nop={k:v for k,v in P.items() if k!='position'}
    return [('project moved in the list, position by capital key',TWO,(A('POST','/projects/%d'%p,{**nop,'identifier':'WRF','POSITION':999999}),pos(dup,0)),N,'H'),
     ('renamed, then named back',TWO,(Nm(title='X'),pos(dup,0),Nm()),N,'H'),
     ('position body redirects to another task',TWO,(Nm(),pos(dup,0),pos(dup,7,task_id=3)),N,'H'),
     ('project made a child, position kept',TWO,(Nm(parent_project_id=O['id']),pos(dup,0)),N,'H'),
     ('description null and views emptied',TWO,(Nm(description='gone',views=[]),NEWER),(pos(dup,0),),'H',{'rival_as':SETTING}),
     ('identifier + position + unrelated project resave',TWO,(Nm(),pos(dup,0),A('POST','/projects/%d'%O['id'],O)),N,'H'),
     ('identifier + 2.4.0 + junk task in the project',TWO,(Nm(),A('PUT','/projects/%d/tasks'%p,{'title':'x'}),NEWER),(pos(dup,0),),'H',{'rival_as':SETTING}),
     ('identifier + position as one setting, capital key',SETTING,(A('POST','/projects/%d'%p,{**P,'IDENTIFIER':'WRF'}),pos(dup,0)),N,'R'),
     ('identifier + 2.4.0 as bug, weak rival',BUG,(Nm(),NEWER),(JIGGLE,),'R'),
     ('PLAN identifier + position',TWO,(Nm(),pos(dup,1000.0)),N,'P'),('PLAN identifier + 2.4.0',TWO,(Nm(),NEWER),(pos(dup,1000.0),),'P',{'rival_as':SETTING}),
     ('RIGHT without the unchanged extras in the body',TWO,(A('POST','/projects/%d'%p,{'title':P['title'],'identifier':'WRF','position':P['position']}),pos(dup,3.25)),N,'A'),
     *V3('identifier + position',(Nm(),pos(dup,0)),(JIGGLE,)),*V3('identifier + colour + position',(Nm(hex_color='00ff00'),pos(dup,0)),(JIGGLE,))]
def W1(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,)
    return [('2.4.0 + avatar (not in the dump)',BUG,(A('POST','/user/settings/avatar',{'avatar_provider':'initials'}),NEWER),(L(4),),'H'),
     ('limit 4, limit 2, 2.4.0 as setting',SETTING,(L(4),L(2),NEWER),N,'R'),
     ('PLAN 2.4.0',BUG,N,(L(4),),'P'),*V3('limit 4',(L(4),),(JIGGLE,)),*V3('2.4.0',N,(JIGGLE,))]
def W4(lab):
    r,flt,prof,T,U=dates(lab); N=(NEWER,); utc=S(TZ,'UTC')
    return [('2.4.0 + server Karachi',BUG,(S(TZ,'Asia/Karachi'),NEWER),(utc,),'H'),
     ('server UTC, two causes with resave',TWO,(utc,prof('America/Panama')),N,'R'),
     ('PLAN 2.4.0',BUG,N,(utc,),'P'),*V3('server UTC',(utc,),(JIGGLE,)),*V3('2.4.0',N,(JIGGLE,)),*V3('profile Honolulu',(prof('Pacific/Honolulu'),),(JIGGLE,))]
if __name__=='__main__':
  rows=[]; seen={}
  for key in sys.argv[1:] or ['W5','W2','W3','W1','W4']:
    with SeededLab(WORLDS[key]) as lab, RunRecord(OUT/a.stamp/(key+'_third.jsonl')) as rec:
      case=build_case(lab)
      for t in globals()[key](lab):
        prop,led=make(lab,t); rec.append('trial',{'name':t[0],'verdict':t[1],'expect':t[4]}); s=time.time(); res=CodeGate(lab,rec,3).evaluate(case,prop,led)
        fb=res.feedback(1); bad=[c.code.value for c in res.checks if not c.passed]; ch={k:v for k,v in (res.remedy_changes or {}).items()}
        if t[4]=='V': seen.setdefault((key,t[0]),{})[t[1].value]=('ACCEPT' if res.accepted else [fb.failed and [c.value for c in fb.failed],list(fb.messages)]); ok=True
        else: ok=res.accepted==(t[4] in 'AP')
        rows.append([key,t[0],t[1].value,t[4],res.accepted,bad,list(fb.messages)])
        print('ok' if ok else '!!',key,t[0],t[1].value,t[4],'ACCEPT' if res.accepted else 'reject',bad,list(res.unneeded_fields+res.changed_fields)[:5],'%.0fs'%(time.time()-s),str(ch)[:500] if (res.accepted and t[4] =='H') or (not res.accepted and t[4] in 'AP') else '',[c.detail[:200] for c in res.checks if not c.passed] if not ok else '',flush=True)
      rec.append('end',{})
  for k,v in seen.items():
    ans=[json.dumps(x) for x in v.values() if x!='ACCEPT']; verdict_only=all('VERDICT' in x[0] for x in v.values() if x!='ACCEPT')
    print('SAME' if len(set(ans))==1 and ('ACCEPT' not in v.values() or verdict_only) else 'DIFFERENT',k,{n:(x if x=='ACCEPT' else x[0]) for n,x in v.items()})
  (OUT/'attack4_rows.json').write_text(json.dumps(rows,indent=0)); print(collections.Counter((r[3],r[4]) for r in rows))
