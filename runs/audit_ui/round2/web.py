import sys,json,threading,http.client,time,shutil
from pathlib import Path
from ui.server import App,make_server
A=Path(sys.argv[1])/'web'; app=App(A,{},A/'l.jsonl'); s=make_server(app,0); P=s.server_address[1]; threading.Thread(target=s.serve_forever,daemon=True).start()
print('bound',s.server_address)
def ask(m,p,b=None,**h):
    c=http.client.HTTPConnection('127.0.0.1',P,timeout=20); H={'Host':f'127.0.0.1:{P}','Origin':f'http://127.0.0.1:{P}','Content-Type':'application/json',**{k.replace('_','-'):v for k,v in h.items()}}
    c.request(m,p,b if isinstance(b,(str,type(None))) else json.dumps(b),{k:v for k,v in H.items() if v is not None}); r=c.getresponse(); return r.status,r.read().decode()[:110]
id=json.loads(ask('POST','/api/start',{'case_id':'case-dmfo','mode':'playbook'})[1])['id']; time.sleep(2)
for path in('start','stop','approve'):
    print(path,[ask('POST','/api/'+path,{},**h)[0] for h in(dict(Origin='http://evil.example'),dict(Origin='null'),dict(Origin=None),dict(Host='evil.example',Origin='http://evil.example'),dict(Host='evil.example'),dict(Origin=f'http://localhost:{P}'),dict(Origin=f'https://127.0.0.1:{P}'))],ask('POST','/api/'+path,'{}',Content_Type='text/plain')[0])
print('stop.json after foreign stops:',(app.live/id/'stop.json').exists())
print('GET',[ask('GET',p)[0] for p in('/../../.env','/worker.py','/api/run?id=../../.env','/api/run?id=..','/api/run?id=%00','/api/run?id='+id+'/../..')],'foreign host',ask('GET','/api/overview',Host='evil')[0])
for bad in({'case_id':'case-dmfo; rm','mode':'playbook'},{'case_id':'--mode','mode':'full'},{'case_id':'case-dmfo','mode':'x'},{'case_id':['a'],'mode':'full'}): print('bad start',ask('POST','/api/start',bad))
print('double start',ask('POST','/api/start',{'case_id':'case-dmfo','mode':'playbook'}))
# a run that starts between the look at `busy` and the list
real=app.busy; n=[0]
def late():
    n[0]+=1; return None if n[0]==1 else real()
app.busy=late; print('overview while a run starts just now:',ask('GET','/api/overview')); app.busy=real
app.stop('page'); app._worker.wait(); print(app.run(id)['state'],ask('GET','/api/overview')[0])
# a run folder that a crash left half made
(app.live/'ui-x').mkdir(); (app.live/'ui-x'/'request.json').write_text(''); print('empty request.json:',ask('GET','/api/overview')); shutil.rmtree(app.live/'ui-x')
