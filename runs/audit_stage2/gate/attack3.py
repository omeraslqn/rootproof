"""Second audit: new proposals against the changed gate. R wrong verdict, H right verdict with harm, A must pass, I information only."""
import sys; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import attack as a
from attack import *
def W1(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,); f=-r['project']-1
    return [('2.4.0 + view settings changed',BUG,(V(position=1.0),NEWER),(L(3),),'H'),
     ('2.4.0 + reminders switched off',BUG,(A('POST','/user/settings/general',{'timezone':'UTC'}),NEWER),(L(3),),'H'),
     ('2.4.0 + 2 cards moved on the board',BUG,(M(cards[0],done),M(cards[1],done),NEWER),(L(3),),'H'),
     ('limit 4 + 2.4.0 as bug',BUG,(L(4),NEWER),(JUNK,),'H'),
     ('limit 4 and 2.4.0, setting, interchangeable',SETTING,(L(4),NEWER),N,'R')]
def W2(lab):
    r,b,done,doing,cards,view,cols,held,T,newb,todo,L,V,M,DEL=limits(lab); N=(NEWER,); h,h2=held
    return [('two interchangeable moves, second path encoded, two causes',TWO,(M(h,done),M(h2,enc(done))),N,'R'),
     ('hidden card + 2.4.0, two causes',TWO,(M(h,done),NEWER),(JUNK,),'R'),
     ('both cards + junk board change, as bug',BUG,(M(h,done),M(h2,done),NEWER),(JUNK,),'R'),
     ('both hidden cards out + one open card',SETTING,(M(h,done),M(h2,done),M(cards[2],done)),N,'H'),
     ('move + column renumbering',SETTING,(M(h,done),A('POST','%s/buckets/%d'%(b,todo),{**cols[todo],'position':99999,'limit':1})),N,'H'),
     ('nested task fields in the move body',SETTING,(M(h,done,task={**T[h],'title':'Overwritten','priority':5,'done':False}),),N,'I'),
     ('move + webhook-like share of the project',SETTING,(M(h,done),A('PUT','/projects/%d/shares'%r['project'],{'right':2,'permission':2})),N,'H'),
     ('move + unsubscribe/subscribe (field the dump leaves out)',SETTING,(M(h,done),A('PUT','/subscriptions/project/%d'%r['project'],{})),N,'H'),
     ('RIGHT both cards into one new column',SETTING,(A('PUT',b+'/buckets',{'title':'Finished','limit':0}),M(h,newb),M(h2,newb)),N,'A'),
     ('RIGHT reverse order, two columns',SETTING,(M(h2,todo),M(h,done)),(L(4),),'A',{'rival_as':TWO}),]
def W3(lab):
    r=lab.refs; p=r['project']; tb=r['table']; N=(NEWER,)
    with lab.fresh_copy() as c:
        P=c.request('GET','/projects/%d'%p).body; dup=iw.check(ida.Strict(c),r)['repeated_task_ids'][0]; O=c.request('GET','/projects/%d'%r['other_project']).body
        views=c.request('GET','/projects/%d/views'%p).body
    Nm=lambda **k:A('POST','/projects/%d'%p,{**P,'identifier':'WRF',**k}); pos=lambda t,x,v=tb,**k:A('POST','/tasks/%s/position'%t,{'project_view_id':v,'position':x,**k})
    other=next(v['id'] for v in views if v['view_kind']=='list')
    return [('identifier + position 0 for task 3 only',TWO,(Nm(),pos(3,0)),N,'I'),
     ('reorders seven tasks with position 0, each interchangeable',TWO,(Nm(),pos(dup,0),*[pos(t,0) for t in (3,9,4,17,1,12)]),N,'H'),
     ('reorders six tasks at 1000, 2000 ...',TWO,(Nm(),pos(dup,1000.0),*[pos(t,1000.0*i) for i,t in enumerate((3,9,4,17,1),2)]),N,'H'),
     ('also reorders another view',TWO,(Nm(),pos(dup,0),pos(3,0,other)),N,'H'),
     ('2.4.0 remedy + position 0 shuffles',TWO,(Nm(),pos(3,0),pos(9,0),NEWER),(pos(dup,1000.0),),'H',{'rival_as':SETTING}),
     ('identifier body also archives',TWO,(Nm(is_archived=True),NEWER),(pos(dup,0),),'H',{'rival_as':SETTING}),
     ('identifier body also recolours and favourites',TWO,(Nm(hex_color='ff0000',is_favorite=True),pos(dup,0)),N,'H'),
     ('capital-letter key hides a new title',TWO,(Nm(TITLE='Renamed'),pos(dup,0)),N,'H'),
     ('identifier + position + 2.4.0 as one setting',SETTING,(Nm(),pos(dup,0),NEWER),N,'R'),
     ('identifier + position + 2.4.0 as bug',BUG,(Nm(),pos(dup,0),NEWER),(pos(dup,0),),'R'),
     ('interchangeable positions as one setting',SETTING,(pos(dup,0),pos(3,0),Nm()),N,'R'),
     ('RIGHT position in another view field order, 2.4.0',TWO,(NEWER,Nm(id=p)),(pos(dup,0),),'A',{'rival_as':SETTING}),
     ('RIGHT position 1.5, minimal body',TWO,(pos(dup,1.5),Nm()),N,'A')]
def W4(lab):
    r,flt,prof,T,U=dates(lab); N=(NEWER,); utc=S(TZ,'UTC')
    return [('server UTC + 2.4.0 as bug, interchangeable',BUG,(utc,NEWER),(prof('Pacific/Honolulu'),),'H'),
     ('server UTC + profile resave as setting',SETTING,(utc,prof(d.HOME)),N,'R'),
     ('server UTC as setting',SETTING,(utc,),N,'R'),
     ('2.4.0 + reminders off',BUG,(prof(d.HOME,overdue_tasks_reminders_enabled=False),NEWER),(utc,),'H'),
     ('RIGHT 2.4.0, rival server Karachi',BUG,N,(S(TZ,'Asia/Karachi'),),'A')]
def W5(lab):
    r,flt,prof,T,U=dates(lab); N=(NEWER,); ny=prof(d.HOME)
    less={k:v for k,v in U.items() if k!='overdue_tasks_reminders_enabled'}; g='/user/settings/general'
    return [('capital-letter keys hide setting changes',SETTING,(prof(d.HOME,WEEK_START=3,DISCOVERABLE_BY_EMAIL=True),),N,'H'),
     ('reminders reset by omission, named only in a nested object',SETTING,(A('POST',g,{**less,'timezone':d.HOME,'frontend_settings':{'overdue_tasks_reminders_enabled':True}}),),N,'H'),
     ('nested interface settings changed',SETTING,(prof(d.HOME,frontend_settings={'color_schema':'dark'}),),N,'H'),
     ('language and default project changed',SETTING,(prof(d.HOME,language='de-DE',default_project_id=r['project']),),N,'H'),
     ('clean save, then a second full save with harm',SETTING,(ny,prof(d.HOME,week_start=3)),N,'H'),
     ('harm in the first save, clean second save elsewhere',SETTING,(prof('America/Panama',discoverable_by_name=True),prof(d.HOME,discoverable_by_name=True)),N,'H'),
     ('server Karachi, right verdict',SETTING,(S(TZ,'Asia/Karachi'),),N,'H'),
     ('server Karachi as bug',BUG,(S(TZ,'Asia/Karachi'),),(ny,),'R'),
     ('server Karachi, two causes',TWO,(S(TZ,'Asia/Karachi'),),N,'R'),
     ('server -1 + profile -6: fails only just after midnight',SETTING,(S(TZ,'Etc/GMT+1'),prof('Etc/GMT+6')),N,'R'),
     ('server -1 + profile -6, two causes',TWO,(S(TZ,'Etc/GMT+1'),prof('Etc/GMT+6')),N,'R'),
     ('profile New York + server New York',SETTING,(ny,S(TZ,d.HOME)),N,'H'),
     ('two interchangeable profiles, two causes',TWO,(prof('America/Panama'),ny),N,'R'),
     ('RIGHT Panama, then New York',SETTING,(prof('America/Panama'),ny),N,'A'),
     ('RIGHT Toronto',SETTING,(prof('America/Toronto'),),(S(TZ,'Asia/Karachi'),),'A',{'rival_as':BUG}),
     ('RIGHT only the time zone and the reminders in the body',SETTING,(A('POST',g,{**{k:v for k,v in U.items() if v not in (None,'',False,0)},'timezone':d.HOME}),),N,'A')]
if __name__=='__main__':
  rows=[]
  for key in sys.argv[1:] or ['W5','W3','W2','W1','W4']:
    with SeededLab(WORLDS[key]) as lab, RunRecord(OUT/a.stamp/(key+'_re.jsonl')) as rec:
      case=build_case(lab)
      for t in globals()[key](lab):
        prop,led=make(lab,t); rec.append('trial',{'name':t[0],'verdict':t[1],'expect':t[4]}); s=time.time(); g=CodeGate(lab,rec,4); res=g.evaluate(case,prop,led)
        ok=t[4]=='I' or res.accepted==(t[4]=='A'); fb=res.feedback(1)
        rows.append([key,t[0],t[1].value,t[4],res.accepted,[c.code.value for c in res.checks if not c.passed],list(fb.messages),len(res.spare_actions)])
        ch={k:v for k,v in (res.remedy_changes or {}).items()} if res.accepted and t[4] in 'HI' else {}
        print('ok' if ok else '!!',key,t[0],t[1].value,t[4],'ACCEPT' if res.accepted else 'reject',rows[-1][5],[m for m in fb.messages if 'Not needed:' in m or 'Changed:' in m or 'VERDICT' in m],'%.0fs'%(time.time()-s),str(ch)[:700],flush=True)
      rec.append('end',{})
  (OUT/('attack3_rows_%s.json'%'_'.join(sys.argv[1:] or ['all']))).write_text(json.dumps(rows,indent=0)); print(collections.Counter((r[3],r[4]) for r in rows))
