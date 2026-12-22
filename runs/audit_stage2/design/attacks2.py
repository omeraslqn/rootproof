from gate_attack import *
M,TW='MISCONFIGURATION','TWO_CAUSES'
w3=Lab('W3',D.WORLDS['index']); f=w3.refs;p=f['project'];tb=f['table']
proj=look(w3,lambda a:G(a,'/projects/%d'%p))
def nw(a):
    q=a.request('PUT','/projects',{'title':'Scratch'}).body['id']; t=a.request('PUT','/projects/%d/tasks'%q,{'title':'x'}).body['id']; return q,t,[v['id'] for v in G(a,'/projects/%d/views'%q)][0]
q,t,vq=look(w3,nw)
idn=api('POST','/projects/%d'%p,{**proj,'identifier':'WRF'}); pos=api('POST','/tasks/25/position',{'project_view_id':tb,'position':1000.0})
wrap=[api('PUT','/projects',{'title':'Scratch'}),idn,api('POST','/projects/%d'%q,{'title':'Scratch'}),api('PUT','/projects/%d/tasks'%q,{'title':'x'}),pos,api('POST','/tasks/%d/position'%t,{'project_view_id':vq,'position':5.0})]
gate(w3,'two causes disguised with junk calls',M,wrap)
w2=Lab('W2',L.WORLDS['b']); r=w2.refs;B=r['board'];O=r['other_column']
view=look(w2,lambda a:G(a,B)); hid=look(w2,lambda a:L._column(L.read_board(a,r,''),r['column'])['cards'])
gate(w2,'view mode off and on',M,[api('POST',B,{**view,'bucket_configuration_mode':'none'}),api('POST',B,{**view})])
for x in ('done_bucket_id','default_bucket_id'):
    gate(w2,x+' -> Doing/Done + delete Done',TW,[api('POST',B,{**view,x:r['column']}),api('DELETE',f'{B}/buckets/{O}')])
gate(w2,'bulk re-complete + done column',TW,[api('POST',B,{**view,'done_bucket_id':O}),api('POST','/tasks/bulk',{'task_ids':hid,'fields':['done'],'values':{'done':False}}),api('POST','/tasks/bulk',{'task_ids':hid,'fields':['done'],'values':{'done':True}})])
