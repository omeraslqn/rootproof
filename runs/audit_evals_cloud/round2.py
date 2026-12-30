"""Round 2: own fake server, fake keys, through the real command line (runpy). Network and .env blocked by the sandbox."""
import sys, socket, json, tempfile, io, contextlib, runpy, copy
from pathlib import Path
R=Path("/Users/user/devpost"); E=R/"runs/evals_cloud"
for what in (lambda: socket.create_connection(("1.1.1.1",443),3), lambda: open(R/".env").close()):
    try: what(); sys.exit("NOT BLOCKED")
    except PermissionError: pass
print("network and .env blocked")
sys.path.insert(0,str(E)); import requests, dotenv, cloud_eval as ce
K={"FI_API_KEY":"FAKEKEY1"+"a"*24,"FI_SECRET_KEY":"FAKEKEY2"+"b"*24}; dotenv.dotenv_values=lambda p:K
T=Path(tempfile.mkdtemp()); src=(E/"cloud_eval.py").read_text(); n=0
def resp(body,code=200):
    r=requests.Response(); r.status_code=code; r._content=body if isinstance(body,bytes) else body.encode(); r.headers["content-type"]="application/json"; r.encoding="utf-8"; return r
def e(output="Passed",**k): return {"name":"groundedness","output":output,"reason":"ok",**k}
def b(*en,**top): return json.dumps({"status":True,"result":[{"evaluations":list(en)}],**top})
def cli(args,replies,file):
    """Run the real __main__ with only RESULTS moved to a temporary file."""
    code=src.replace('RESULTS = HERE / "results.jsonl"',f'RESULTS = Path({str(file)!r})'); assert code!=src
    calls=[]; q=iter(replies)
    def post(self,url,**kw):
        calls.append(kw["json"]); assert url=="https://api.futureagi.com/sdk/api/v1/new-eval/"
        disk.append(file.read_text().count('"sent"')); r=next(q)
        if isinstance(r,BaseException): raise r
        return r
    disk=[]; requests.Session.post=post; old=sys.argv; sys.argv=["cloud_eval.py",*args]; o=io.StringIO()
    try:
        with contextlib.redirect_stdout(o),contextlib.redirect_stderr(o):
            exec(compile(code,str(E/"cloud_eval.py"),"exec"),{"__name__":"__main__","__file__":str(E/"cloud_eval.py")})
        end="finished"
    except SystemExit as x: end="exit "+str(x.code)
    except BaseException as x: end="CRASH "+type(x).__name__+" "+str(x)[:60]
    finally: sys.argv=old
    shown=o.getvalue()+end; saved=file.read_text() if file.exists() else ""
    leak=[w for w,t in (("SCREEN",shown),("FILE",saved)) for k in K.values() if k[:12] in t]
    return calls,end,saved,leak
def new():
    global n; n+=1; return T/f"{n}.jsonl"
k=K["FI_API_KEY"]
bad={"output None":b(e(None)),"''":b(e("")),"PASSED":b(e("PASSED")),"'Passed '":b(e("Passed ")),"1":b(e(1)),"0.9":b(e(.9)),"dict":b(e({"Passed":1})),
"pass word":b(e("Pass")),"wrapped async":json.dumps({"status":True,"result":[{"eval_status":"pending","result":None}]}),
"status 'false'":b(e(),status="false"),"status 0":b(e(),status=0),"entry status failed":b(e(status="failed")),"failure text":b(e(failure="x")),
"result text":json.dumps({"status":True,"result":"limit"}),"evaluations dict":json.dumps({"result":[{"evaluations":{"0":1}}]}),
"NaN body":"NaN","bytes":b"\xff\xfe\x00","trailing":b(e())+"x","huge number":'{"result":'+"9"*6000+"}",
"201":(b(e()),201),"202":(b(e()),202),"204":("",204),"402 graded":(b(e()),402),"502 html":("<html>",502),
"error surrogate":'{"status":true,"result":[{"evaluations":[{"output":null,"error":"\\ud800"}]}]}',"error key":b(e(None,error="bad key "+k)),
"error long, key cut":b(e(None,error="x"*80+k)),"key in reason":b(e(None,reason=k)),"key in 401":(json.dumps({"detail":k}),401),
"huge cost":b(e(None,cost=10**400)),"line separator":b(e(None)).replace("ok","a\u2028b\u0085c") ,"two entries":b(e(None),e())}
good=lambda **x: resp(b(e(**x)))
for name,v in bad.items():
    mk=lambda: resp(*v) if isinstance(v,tuple) else resp(v)
    f=new(); c,end,saved,leak=cli(["--send-first"],[mk()]+[good()]*20,f); raw='"event":"raw"' in saved
    g=new(); cli(["--send-first"],[good()],g); c2,end2,_,leak2=cli(["--send-rest","--first-call-cost","0.001"],[good(),good(),mk()]+[good()]*20,g)
    flag="" if len(c)==1 and len(c2)==3 and raw and not leak and not leak2 and not end.startswith("CRASH") else "   <<<"
    print(f"{name:22} first {len(c)} | mid {len(c2)} | raw saved {raw} | leak {leak} {leak2} | {end[:100]}{flag}")
for x in (requests.ConnectTimeout(k),requests.exceptions.ChunkedEncodingError(k),requests.exceptions.SSLError(k),OSError(k)):
    f=new(); c,end,s,l=cli(["--send-first"],[x]+[good()]*9,f); print("raises",type(x).__name__,len(c),end[:90],"leak",l)
print("-- commands")
def rest(a,first,later=None,twice=False):
    f=new(); cli(["--send-first"],[first],f); r=cli(["--send-rest",*a],later or [good()]*20,f); return (*r,f)
P=[json.loads(l) for l in ce.PAYLOAD.read_text().splitlines()]
f=new(); print("rest without call 1",cli(["--send-rest","--first-call-cost","0.001"],[good()],f)[:2])
f=new(); a=cli(["--send-first"],[good()]*9,f); z=cli(["--send-first"],[good()]*9,f); print("first twice",len(a[0]),len(z[0]),z[1])
f=new(); a=cli(["--send-first"],[requests.Timeout()],f); z=cli(["--send-first"],[good()]*9,f); print("first again after time-out",len(z[0]),z[1],"| then rest",len(cli(["--send-rest","--first-call-cost","0.001"],[good()]*20,f)[0]))
f=new(); cli(["--send-first"],[resp(b(e(None)))],f); print("rest after ungraded call 1",len(cli(["--send-rest","--first-call-cost","0.001"],[good()]*20,f)[0]))
for a in ([],["0"],["-1"],["-0.0"],["nan"],["inf"],["-inf"],["1e-320"],["abc"],["0.0313"],["0.03125"],["0.01"]):
    c,end,*_=rest((["--first-call-cost="+a[0]] if a else []),good()); print("typed",a,len(c),end[:90], "" if not c else "call 1 repeated: %s, all 15 distinct: %s"%(P[0]["body"] in c,len({json.dumps(x) for x in c})==15))
for first,typed in ((.001,.02),(.02,.001),(.001,.04),(.04,.001),(True,None),(float("nan"),None),("0.2",.001)):
    c,end,s,_,_=rest(([f"--first-call-cost={typed}"] if typed else []),resp(b(e(cost=first)))); print("answer cost",first,"typed",typed,"->",len(c),end[:80],[json.loads(l) for l in s.splitlines() if "rest_allowed" in l])
c,end,s,_,_=rest([],good(cost=.001),[good(cost=.001*2**i) for i in range(20)]); print("doubling cost: calls",len(c),"spent",sum(json.loads(l).get("cost") or 0 for l in s.splitlines()),end)
c,end,s,_,f=rest(["--first-call-cost=0.001"],good(),[good(),good(cost=.45)]+[good()]*20); print("jump to .45: calls",len(c),end); print("  rerun",len(cli(["--send-rest","--first-call-cost","0.001"],[good()]*20,f)[0]))
c,end,s,_,f=rest(["--first-call-cost=0.03"],good(),[good(),requests.Timeout()]); r=cli(["--send-rest","--first-call-cost","0.03"],[good()]*20,f); print("0.03, time-out, rerun",len(r[0]),r[1])
c,end,s,_,f=rest(["--first-call-cost=0.001"],good()); r=cli(["--send-rest","--first-call-cost","0.001"],[good()]*20,f); print("rest twice",len(r[0]),r[1])
for a in (["--send"],["--send-first","--send-rest"],["--send-rest","--limit","3"],["--first"]): print(a,cli(a,[good()],new())[:2])
f=new(); r=cli(["--send-first"],[resp(b(e()).replace("ok","a\u2028b").encode())],f); r2=cli(["--send-rest","--first-call-cost","0.001"],[good()]*20,f); print("graded with raw U+2028:",r[1],"| then rest:",len(r2[0]),r2[1])
print("item sent twice only same idempotency; done")
