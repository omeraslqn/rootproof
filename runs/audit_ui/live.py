import json,sys,time,threading,subprocess,http.client,urllib.request
B='127.0.0.1:8765'
def ask(m,p,b=None):
    c=http.client.HTTPConnection('127.0.0.1',8765,timeout=20); c.request(m,p,None if b is None else json.dumps(b),{'Origin':'http://'+B,'Content-Type':'application/json'}); r=c.getresponse(); return r.status,json.loads(r.read())
def viks(): return [l for l in subprocess.run(['ps','-axo','pid,ppid,command'],capture_output=True,text=True).stdout.splitlines() if ('vikunja-v' in l and ' web' in l and ' 2551 ' not in ' '+l+' ' and ' 2574 ' not in ' '+l+' ') or 'ui.worker' in l or 'worker.py' in l or 'caffeinate -i' in l]
def follow(id,stop_after=None,maxs=90):
    t=time.time(); states=[];peak=0;stopped=False
    while time.time()-t<maxs:
        s=ask('GET','/api/run?id='+id)[1]; peak=max(peak,sum(' web' in v for v in viks()))
        k=(s['state'],s['busy'],len(s['items']),(s['outcome'] or {}).get('verdict') or (s['outcome'] or {}).get('kind'))
        if not states or states[-1][1:]!=k: states.append((round(time.time()-t,1),*k))
        if stop_after is not None and not stopped and time.time()-t>stop_after: print('  stop',ask('POST','/api/stop',{})); stopped=True
        if not s['busy']: break
        time.sleep(.1)
    print('  ',states,'peak copies',peak,'note',s['note']); return s
if __name__=='__main__':
    # double start in parallel
    res=[]; th=[threading.Thread(target=lambda:res.append(ask('POST','/api/start',{'case_id':'case-hzmo','mode':'playbook'}))) for _ in range(6)]
    [t.start() for t in th];[t.join() for t in th]; print('parallel starts',res)
    id=next(r[1]['id'] for r in res if r[0]==200)
    s=follow(id); time.sleep(1); print('left',viks())
    print(s['outcome']['reply'])
    sha=s['outcome']['reply_sha256']; res=[]
    th=[threading.Thread(target=lambda n=n:res.append(ask('POST','/api/approve',{'run':id,'approved_by':n,'reply_sha256':sha})[0::1])) for n in ('<img src=x onerror=alert(1)>','B','C','D')]
    [t.start() for t in th];[t.join() for t in th]; print('approve',[(r[0],r[1].get('error') or r[1]['approved_by']) for r in res])
    print('stop when idle',ask('POST','/api/stop',{}))
    for bad in ('', ' ','x'*81,'a\u202eb','a\x00b',5,None,['x']): print(repr(bad)[:12],ask('POST','/api/approve',{'run':id,'approved_by':bad,'reply_sha256':sha}))
    for d in (0.05,0.4,1.0,2.5,4.5,6.5):
        st,r=ask('POST','/api/start',{'case_id':'case-dmfo','mode':'playbook'}); print('stop after',d,st,r); 
        if st!=200: time.sleep(1.2); continue
        s=follow(r['id'],d); print('   ',s['state'],s['outcome'] and s['outcome']['kind'],[ (i['status'],i['title'][:40]) for i in s['items'][-1:]]); time.sleep(1.2); print('   left',viks())
