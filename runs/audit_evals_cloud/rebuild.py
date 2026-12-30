"""Rebuild the payload in memory-only files of the auditor and compare; then bad answers against the send path (fake server and keys)."""
import sys, socket, json, tempfile, hashlib
from pathlib import Path
R=Path("/Users/user/devpost"); sys.path.insert(0,str(R/"runs/evals_cloud"))
try: socket.create_connection(("1.1.1.1",443),3); sys.exit("network open")
except PermissionError: print("network blocked")
try: open(R/".env").close(); sys.exit(".env open")
except PermissionError: print(".env blocked")
import cloud_eval as ce, requests, dotenv
saved=ce.PAYLOAD.read_bytes()
t=Path(tempfile.mkdtemp()); P=ce.PAYLOAD; ce.PAYLOAD=t/"p"; H=ce.PAYLOAD_HASH; ce.PAYLOAD_HASH=t/"h"
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): ce.dry_run()
print("rebuilt equal:", ce.PAYLOAD.read_bytes()==saved, hashlib.sha256(saved).hexdigest()[:16], "requests loaded by dry run is not needed")
ce.PAYLOAD,ce.PAYLOAD_HASH=P,H
K={"FI_API_KEY":"FAKEKEY1xx","FI_SECRET_KEY":"FAKEKEY2yy"}
class Rep:
    def __init__(s,c,b,text=""): s.status_code,s.b,s.text=c,b,text
    def json(s):
        if s.b is None: raise ValueError
        return s.b
def ev(**k): return {"status":True,"result":[{"evaluations":[k]}]}
def go(name,reply,limit=16,env=K,pre="",n=1):
    ce.RESULTS=t/(name.replace(" ","_")+".jsonl"); ce.RESULTS.write_text(pre) if pre else None
    calls=[]
    dotenv.dotenv_values=lambda p: env
    def post(self,url,**kw):
        calls.append((url,kw)); r=reply(len(calls)) if callable(reply) else reply
        if isinstance(r,BaseException): raise r
        return r
    requests.Session.post=post
    buf=io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): ce.send(limit); end="finished"
    except SystemExit as e: end="exit: "+str(e.code)
    except BaseException as e: end="CRASH "+type(e).__name__+": "+str(e)[:80]
    text=ce.RESULTS.read_text() if ce.RESULTS.exists() else ""
    rows=[json.loads(l) for l in text.splitlines()][len(pre.splitlines()):]
    leak=any(k in text+buf.getvalue()+end for k in env.values() if k and len(k)>5)
    print(f"{name:34} calls {len(calls):2} | {end[:110]} | saved {[r['event'] for r in rows][:4]} problem {rows[-1].get('problem') if rows else None} | key leak {leak}")
    return calls
good=Rep(200,ev(name="groundedness",output="Passed"))
c=go("all good",good); print("hosts",{u for u,_ in c},"redirects",{k["allow_redirects"] for _,k in c},"timeouts",{k["timeout"] for _,k in c},"header names",sorted(c[0][1]["headers"]))
for code in (400,401,402,403,404,408,409,429,500,503,302): go(f"HTTP {code}",Rep(code,{"detail":"echo FAKEKEY1xx FAKEKEY2yy"}))
go("html body",Rep(502,None,"<html>FAKEKEY2yy"))
go("timeout",requests.Timeout("x FAKEKEY1xx")); go("connection error",requests.ConnectionError("FAKEKEY1xx"))
go("200 empty object",Rep(200,{})); go("200 status false",Rep(200,{"status":False,"result":"limit reached"}))
go("200 list",Rep(200,[1])); go("200 evaluations of text",Rep(200,{"result":[{"evaluations":["limit reached"]}]})); go("200 evaluations null",Rep(200,{"result":[{"evaluations":[None]}]}))
go("200 output null",Rep(200,ev(name="x",output=None))); go("200 output error text",Rep(200,ev(name="x",output="error",reason="insufficient credits"))); go("200 failure flag",Rep(200,ev(name="x",output=None,failure=True)))
go("200 status false graded",Rep(200,{"status":False,"result":[{"evaluations":[{"output":"Passed"}]}]}))
go("200 invalid json text",Rep(200,None,"ok"))
go("key split by escaping",Rep(400,{"detail":"\"FAKEKEY1xx"}))
go("limit -1",good,-1); go("limit 1000",good,1000); go("limit 0",good,0)
go("59 sent before",good,16,pre='{"event":"sent","run":"x"}\n'*59); go("60 sent before",good,16,pre='{"event":"sent","run":"x"}\n'*60)
go("other base url",good,1,env={**K,"FI_BASE_URL":"https://evil.test"}); go("no keys",good,1,env={})
go("dies between (KeyboardInterrupt)",KeyboardInterrupt())
