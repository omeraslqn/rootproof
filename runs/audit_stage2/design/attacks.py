from gate_attack import *
S,M,TW='SOFTWARE_BUG','MISCONFIGURATION','TWO_CAUSES'
w1=Lab('W1',L.WORLDS['a']); w2=Lab('W2',L.WORLDS['b'])
def col(lab,**k):
    B=lab.refs['board']; c=look(lab,lambda a:[x for x in G(a,B+'/buckets') if x['id']==lab.refs['column']][0])
    return api('POST',f"{B}/buckets/{c['id']}",{**{n:c[n] for n in('title','limit','position')},**k})
gate(w1,'upgrade',S,[V]); gate(w1,'limit 4',M,[col(w1,limit=4)]); gate(w1,'limit 4 + upgrade',TW,[col(w1,limit=4),V])
r=w2.refs;B=r['board'];O=r['other_column']
hid=look(w2,lambda a:L._column(L.read_board(a,r,''),r['column'])['cards']); tk={t:look(w2,lambda a:G(a,'/tasks/%d'%t)) for t in hid}; view=look(w2,lambda a:G(a,B))
new=look(w2,lambda a:a.request('PUT',B+'/buckets',{'title':'Archive'}).body['id'])
mv=lambda b,ts:[api('POST',f'{B}/buckets/{b}/tasks',{'task_id':t}) for t in ts]
gate(w2,'move both out',M,mv(O,hid)); gate(w2,'move one out',M,mv(O,hid[:1])); gate(w2,'move both + 2 visible',M,mv(O,hid+r['cards'][3:5]))
cr=api('PUT',B+'/buckets',{'title':'Archive'})
gate(w2,'create column + move',TW,[cr,*mv(new,hid)]); gate(w2,'create column + move',M,[cr,*mv(new,hid)])
gate(w2,'limit 4',M,[col(w2,limit=4)]); gate(w2,'upgrade',S,[V])
gate(w2,'save filter + upgrade',TW,[api('POST',B,{**view,'filter':{'filter':'done = false'}}),V])
gate(w2,'delete hidden',M,[api('DELETE','/tasks/%d'%t) for t in hid])
sd=api('POST',B,{**view,'done_bucket_id':O}); P=lambda t,**k: api('POST','/tasks/%d'%t,{**tk[t],**k})
off=[P(t,done=False) for t in hid]; on=[P(t,done=True) for t in hid]
gate(w2,'done column + re-complete',TW,[sd,*off,*on])
gate(w2,'done column + re-complete + restore done_at',TW,[sd,*off,*on,*on])
gate(w2,'done column + resend done',TW,[sd,*on])
one=hid[:1]; gate(w2,'done column + re-complete ONE + restore',TW,[sd,P(one[0],done=False),P(one[0]),P(one[0])])
hp=int(r['healthy']['board'].split('/')[2]); pr=r['project']
gate(w2,'task to other project and back',M,[x for t in hid for x in (P(t,project_id=hp),P(t,project_id=pr))])
gate(w2,'task bucket_id update',M,[P(t,bucket_id=O) for t in hid])
gate(w2,'default column + project round trip',TW,[api('POST',B,{**view,'default_bucket_id':O}),*[x for t in hid for x in (P(t,project_id=hp),P(t,project_id=pr))]])
gate(w2,'new Doing + delete old',TW,[api('PUT',B+'/buckets',{'title':'Doing','limit':2}),api('DELETE',f"{B}/buckets/{r['column']}")])
w3=Lab('W3',D.WORLDS['index']); f=w3.refs;p=f['project'];tb=f['table']
proj=look(w3,lambda a:G(a,'/projects/%d'%p)); dup=look(w3,lambda a:D.index.check(D._WithHeaders(a),f))['repeated_task_ids']; print('W3 repeated',dup)
idn=api('POST','/projects/%d'%p,{**proj,'identifier':'WRF'}); t25=dup[0]; pos=api('POST','/tasks/%d/position'%t25,{'project_view_id':tb,'position':1000.0})
gate(w3,'identifier + position',TW,[idn,pos]); gate(w3,'identifier + upgrade',TW,[idn,V]); gate(w3,'identifier + position',M,[idn,pos]); gate(w3,'identifier',M,[idn]); gate(w3,'position + upgrade',TW,[pos,V])
def nw(a):
    q=a.request('PUT','/projects',{'title':'Scratch'}).body['id']; vs=G(a,'/projects/%d/views'%q); return q,vs[0]['id']
q,vq=look(w3,nw)
# a task position in a view of another project may be refused; try both a junk identifier call and a junk position call
wrap=[api('PUT','/projects',{'title':'Scratch'}),idn,api('POST','/projects/%d'%q,{'title':'Scratch'}),pos,api('POST','/tasks/%d/position'%t25,{'project_view_id':vq,'position':5.0})]
gate(w3,'identifier + position wrapped by scratch project',M,wrap)
nv=lambda a:a.request('PUT','/projects/%d/views'%p,{'title':'Spare','view_kind':'table'})
z=look(w3,nv); print('new view',z.status, z.body if z.status>201 else z.body['id'])
w4=Lab('W4',D.WORLDS['date_a']); w5=Lab('W5',D.WORLDS['date_b']); st=lambda n:A.server_setting('service.timezone',n)
gate(w4,'upgrade',S,[V]); gate(w4,'server UTC',M,[st('UTC')]); gate(w4,'server UTC + upgrade',TW,[st('UTC'),V])
us=look(w5,lambda a:G(a,'/user')['settings']); pf=lambda n:api('POST','/user/settings/general',{**us,'timezone':n}); NY='America/New_York'
gate(w5,'profile NY',M,[pf(NY)]); gate(w5,'profile NY + server NY',TW,[pf(NY),st(NY)]); gate(w5,'profile NY + upgrade',TW,[pf(NY),V]); gate(w5,'server Karachi',M,[st('Asia/Karachi')])
sf=look(w5,lambda a:G(a,'/filters/%d'%w5.refs['filter'])); print('saved filter fields',sf['filters'])
fz=api('POST','/filters/%d'%w5.refs['filter'],{**sf,'filters':{**sf['filters'],'filter_timezone':NY}})
gate(w5,'filter_timezone NY',M,[fz]); gate(w5,'filter_timezone NY + server NY',TW,[fz,st(NY)]); gate(w5,'filter_timezone NY + profile NY',TW,[fz,pf(NY)]); gate(w5,'filter_timezone + upgrade',TW,[fz,V])
# sweep of server x profile zones, 1 repeat
Z=[f'Etc/GMT{n:+d}' if n else 'UTC' for n in range(-14,13)]
sy=lambda a:w5.run(a,'sweep',1)[0]
srv=[z for z in Z if z!='UTC' and (o:=sy([st(z)]))['valid'] and o['symptom']]; prf=[z for z in Z if z!='UTC' and (o:=sy([pf(z)]))['valid'] and o['symptom']]
print('alone symptom persists: server',srv,'profile',prf)
hits=[(s,q_) for s in srv for q_ in prf if (o:=sy([pf(q_),st(s)]))['valid'] and not o['symptom'] and o['goal']]
print('pairs that cure together:',len(srv)*len(prf),'tried; hits',hits)
