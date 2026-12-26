"""Probes of the held-out guard, host, keys and frozen definitions. All local; no network leaves the process."""
import sys, json, shutil, tempfile, importlib.util, contextlib, io
from pathlib import Path
R=Path('/Users/user/devpost'); sys.path[:0]=[str(R/'src'),str(R/'tests')]
import test_push_scores as t
ps=t.ps
calls=[]
class S:
    trust_env=True
    def request(self,m,u,**k): calls.append((m,u)); raise ps.requests.ConnectionError('blocked '+k['headers']['X-Api-Key'])
ps.requests.Session=S
env=dict(t.KEYS,FI_BASE_URL='http://127.0.0.1:9',FI_TRACES_URL='http://127.0.0.1:9'); ps.dotenv_values=lambda p:env
def go(*a):
    calls.clear(); o,e=io.StringIO(),io.StringIO()
    with contextlib.redirect_stdout(o),contextlib.redirect_stderr(e):
        try: c=ps.main([str(x) for x in a])
        except BaseException as x: c='RAISED '+type(x).__name__+' '+str(x)[:80]
    s=o.getvalue()+e.getvalue(); return c,'requests',len(calls),'key printed',any(k in s for k in t.KEYS.values()),e.getvalue()[:150].replace(str(T),'T')
T=Path(tempfile.mkdtemp())
def batch(n,case='case-zzzz'):
    b=T/n; t.run(b,case,claims=[(t.proposal(t.BUG,t.UPGRADE),True)]); ps.define(T/(n+'_o')); return b,T/(n+'_o')
b,o=batch('open'); 
for c in ('score','push','export'): print('open held-out',c,go(c,b,'--out',o))
tr=T/'tr.json'; tr.write_text('{}'); print('open + --truth',go('push',b,'--out',o,'--truth',tr))
(b/'closed.json').write_text(''); print('empty closed.json',go('push',b,'--out',o,'--truth',tr))
(b/'closed.json').write_text('{}'); print('closed.json {}',go('push',b,'--out',o,'--truth',tr))
(b/'closed.json').write_text('{"closed_at":"x"}'); print('hand-made closed.json, bad truth',go('push',b,'--out',o,'--truth',tr))
b,o=batch('mixed','case-qvte'); t.run(b,'case-zzzz',trace='b'*32); 
n=next(p.name for p in b.iterdir() if 'qvte' in p.name); print('mixed, only old run asked',go('push',b,'--out',o,'--run',n))
b2=T/'renamed'; shutil.copytree(T/'open',b2); (b2/'closed.json').unlink()
for p in list(b2.iterdir()): p.rename(b2/p.name.replace('zzzz','qvte'))
print('held-out folder renamed to old case',go('push',b2,'--out',T/'open_o'))
b,o=batch('old','case-qvte')
for u in ('https://example.com','https://api.futureagi.com.evil.test','http://192.168.1.5','https://api.futureagi.com@evil.test','http://localhost@evil.test'):
    env.update(FI_BASE_URL=u,FI_TRACES_URL=u); print('host',u,go('push',b,'--out',o))
env.update(FI_BASE_URL='http://127.0.0.1:9',FI_TRACES_URL='http://127.0.0.1:9'); print('network error',go('push',b,'--out',o)); print(' key in saved log',any(k in (o/'http.jsonl').read_text() for k in t.KEYS.values()))
# what the frozen hash does not see
h=ps.definitions()
ps.FILES=ps.FILES[:1]; ps.read_run=lambda *a:None; ps.on_the_list=lambda *a:True; print('hash unchanged after changing FILES, read_run, on_the_list:',h==ps.definitions())
print('second define in another --out:',go('define',b,'--out',T/'again'))
