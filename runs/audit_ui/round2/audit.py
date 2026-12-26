import sys,os,time,json,random,subprocess,signal,threading,http.client,tempfile,glob
from pathlib import Path
from ui.server import App,make_server
A=Path(sys.argv[1]); what=sys.argv[2]; port=0
tmp=tempfile.gettempdir()
def ps():
    o=subprocess.run(['ps','-axo','pid=,ppid=,pgid=,command='],capture_output=True,text=True).stdout.splitlines()
    return [l.split(None,3) for l in o]
def left(): return [(p,pp,c[:90]) for p,pp,g,c in ps() if not c.startswith('/bin/zsh') and (c.split()[0].endswith('arm64') and c.endswith(' web') or 'ui.engine' in c.split('--')[0] or '-m ui.worker' in c or 'fakeengine' in c.split('--')[0] or c.startswith('/usr/bin/caffeinate -i -s'))]
dirs=lambda:set(glob.glob(tmp+'/app-*'))
def mk(engine=('-m','ui.engine')):
    led=A/'ledger.jsonl'; os.environ['FAKE_LEDGER']=str(led)
    app=App(A/'home',{},led,engine); s=make_server(app,0); threading.Thread(target=s.serve_forever,daemon=True).start(); return app,s.server_address[1]
def ask(port,m,p,b=None):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=30); c.request(m,p,None if b is None else json.dumps(b),{'Origin':f'http://127.0.0.1:{port}','Content-Type':'application/json'}); r=c.getresponse(); return r.status,json.loads(r.read())
def summary(s): 
    o=s['outcome'] or {}; return s['state'],o.get('name'),(o.get('text') or o.get('meaning'))[:130],o.get('detail') and o['detail'][:80],'reply' in o,[i['title'][:60] for i in s['items'] if i['kind']=='notice'],[i['id'] for i in s['items'] if i['status']=='running']
def go(app,port,case,mode,act): 
    b=dirs(); st,r=ask(port,'POST','/api/start',{'case_id':case,'mode':mode}); assert st==200,r
    id=r['id']; act(id); t=time.time(); app._worker.wait(150); waited=time.time()-t
    time.sleep(.15); s=ask(port,'GET','/api/run?id='+id)[1]; e=(left(),sorted(dirs()-b)); a=ask(port,'POST','/api/approve',{'run':id,'approved_by':'x','reply_sha256':(s['outcome'] or {}).get('reply_sha256','0')}) if s['state']!='finished' else ('-',)
    return s,e,a[0],round(waited,1)
if what=='stops':
    random.seed(7); app,port=mk(); bad=0
    for k in range(36):
        d=k*0.27 if k<34 else 9.4; mode=k%3
        def act(id):
            time.sleep(d)
            def hammer():
                for _ in range(random.choice((1,3,8,25))): ask(port,'POST','/api/stop',{}); time.sleep(random.choice((0,.02,.15,.4)))
            th=[threading.Thread(target=hammer) for _ in range(1+mode)]; [t.start() for t in th]; [t.join() for t in th]
        s,e,a,w=go(app,port,'case-dmfo','playbook',act); ok=not e[0] and not e[1]; bad+=not ok
        print(k,round(d,2),'wait',w,'LEFT' if not ok else 'clean',e if not ok else '',a,summary(s)[:3],summary(s)[4:],s['note'],flush=True); time.sleep(.9)
    print('runs with leftovers',bad)
if what=='faults':
    app,port=mk((str(Path(__file__).with_name('fakeengine.py')),))
    def stop_when(f):
        def act(id):
            t=time.time()
            while not (app.live/id/f).exists() and time.time()-t<60: time.sleep(.02)
            time.sleep(.3)
            for _ in range(4): ask(port,'POST','/api/stop',{})
        return act
    def pl_done(id):
        while not list((app.live/id).glob('k1_*/result.json')): time.sleep(.002)
        ask(port,'POST','/api/stop',{})
    for fake,trace,act in (('script','closed',lambda i:0),('script','ok',lambda i:0),('script','half',lambda i:0),('429:1','closed',lambda i:0),('429:3','closed',lambda i:0),('hang:1','ok',stop_when('asked-1')),('hang:3','closed',stop_when('asked-3')),('hang:4','ok',stop_when('asked-4')),('slow:3','ok',stop_when('asked-2')),('bad','ok',lambda i:0),('refused','ok',lambda i:(time.sleep(12),print('   now:',ask(port,'GET','/api/run?id='+i)[1]['now']),ask(port,'POST','/api/stop',{}))),('script','ok',pl_done),('script','ok',pl_done),('script','ok',pl_done)):
        os.environ['FAKE']=fake; os.environ['TRACE']=trace
        s,e,a,w=go(app,port,'case-wmgo','full',act); x=s['trace']; j=json.dumps(s)
        print('==',fake,trace,'stop' if act.__name__!='<lambda>' else '','| wait',w,'|',e if e[0] or e[1] else 'clean',a,summary(s),s['note'],'TRACE',x and {k:x[k] for k in('accepted','spans','checked','confirmed')},'agent folder',bool(list((app.live/s['id']).glob('k4*'))),'key leak',any(k in j for k in('FAKEKEY','FAKEFI')),flush=True); time.sleep(1.1)
if what=='kills':
    app,port=mk()
    def eng(): return next(int(p) for p,pp,g,c in ps() if pp==str(app._worker.pid) )
    def k(sig,who,delay):
        def act(id):
            time.sleep(delay); w=app._worker.pid; e=eng()
            for x in who: os.kill({'w':w,'e':e}[x],sig)
        return act
    for name,act in (('TERM worker gate',k(15,'w',5)),('INT worker',k(2,'w',2.5)),('KILL worker gate',k(9,'w',5)),('KILL worker',k(9,'w',2.2)),('KILL engine',k(9,'e',5)),('KILL both',k(9,'we',5)),('KILL both',k(9,'ew',2.2))):
        s,e,a,w=go(app,port,'case-dmfo','playbook',act); time.sleep(2); L=left(); print('==',name,'at once',len(e[0]),e[1],'after 2 s',L,a,summary(s)[:4],flush=True)
        for p,pp,c in L:
            if c.split()[0].endswith('arm64'): print('   auditor ends own leftover',p); os.kill(int(p),15)
        time.sleep(1)
