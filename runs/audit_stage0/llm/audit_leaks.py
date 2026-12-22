"""Re-audit: put fake keys everywhere and search the raw exported OTLP bodies. One JSON line per check."""
import base64, contextlib, gzip, io, json, logging, sys, tempfile, threading, os, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT/"src"))
from llm import LLMClient, QuotaExceeded, client as C, tracing as T
G,F,X="AIzaFAKE-audit_Gem+/=0001","fiFAKE-key_0002xyz","fiFAKE/secret+\"q\\0003=="
KEYS=dict(gemini=G,fi=F,fi_secret=X)
S=dict(reply=None,posts=[])
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        b=self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.endswith("/chat/completions"):
            s,d,h=S["reply"]; S["llm_body"]=b; d=d if isinstance(d,bytes) else json.dumps(d).encode()
            self.send_response(s)
            for k,v in h.items(): self.send_header(k,v)
            self.send_header("Content-Length",str(len(d))); self.end_headers(); self.wfile.write(d); return
        if self.headers.get("Content-Encoding")=="gzip": b=gzip.decompress(b)
        S["posts"].append((self.path,dict(self.headers),b)); self.send_response(S.get("fi") or 200); m=(G+F+X).encode() if S.get("fi") else b""; self.send_header("Content-Length",str(len(m))); self.end_headers(); self.wfile.write(m)
srv=ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{srv.server_port}"; os.environ["FI_BASE_URL"]=url; os.environ.pop("FI_TRACES_URL",None); C.GEMINI_BASE_URL=url; C.time.sleep=lambda s:None
def forms(k):
    j=json.dumps(k)[1:-1]
    return {"plain":k,"json":j,"json2":json.dumps(j)[1:-1],"url":quote(k,safe=""),"url2":quote(quote(k,safe=""),safe=""),"pct_all":"".join("%%%02X"%b for b in k.encode()),"uXXXX":"".join("\\u%04x"%ord(c) for c in k),
            "b64":base64.b64encode(k.encode()).decode(),"b64_bearer":base64.b64encode(("Bearer "+k).encode()).decode()[12:-4],"hex":k.encode().hex(),"reversed":k[::-1]}
def found(blob): 
    t=blob.decode("utf-8","replace"); return sorted(f"{n}:{f}" for n,k in KEYS.items() for f,v in forms(k).items() if v in t)
def msg(**m): return 200,{"choices":[{"message":{"role":"assistant","content":None,**m}}],"usage":{"prompt_tokens":1}},{}
def tc(args,name="t",id="c"): return msg(tool_calls=[{"id":id,"type":"function","function":{"name":name,"arguments":args}}])
def run(name,reply,messages=None,tool=None,after=None,fi=None):
    S.update(reply=reply,posts=[],fi=fi); log=Path(tempfile.mkdtemp())/"r.jsonl"; err=io.StringIO(); h=logging.StreamHandler(err); logging.getLogger().addHandler(h); exc=None
    with contextlib.redirect_stderr(err):
        c=LLMClient("gemini",api_key=G,log_path=log); p,t=T.start_tracing("audit",F,X)
        try:
            with t.start_as_current_span("root",fi_span_kind=T.FiSpanKindValues.AGENT) as r:
                rep=T.traced_chat(t,c,messages or [{"role":"user","content":"hi"}])
                for x in rep.tool_calls: T.traced_tool(t,x,tool or (lambda **k:k))
                if after: after(t,r)
        except Exception as e: exc=type(e).__name__; tb="".join(traceback.format_exception(e))
        else: tb=""
        p.force_flush(); p.shutdown()
    logging.getLogger().removeHandler(h)
    body=b"".join(b for *_,b in S["posts"])
    print(json.dumps(dict(case=name,exception=exc,export_posts=len(S["posts"]),export_bytes=len(body),leaked_in_export=found(body),placeholder=body.count(b"[REDACTED]"),
      gemini_key_in_export_headers=any(G in v for _,hd,_ in S["posts"] for v in hd.values()),leaked_in_jsonl=found(log.read_bytes()) if log.exists() else [],leaked_in_logs=found(err.getvalue().encode()),leaked_in_exception_text=found(tb.encode()),keys_in_gemini_request=found(S["llm_body"]))),flush=True)
allk=" ".join(KEYS.values())
run("orig: 400 echoes key",(400,[{"error":{"message":f"API key {allk} bad"}}],{}))
run("orig: 429 echoes key",(429,[{"error":{"message":f"quota {allk}","details":[{"violations":[{"quotaId":G}]}]}}],{}))
run("orig: model text echoes key",msg(content=allk))
run("non-JSON 400 body",(400,f"<html>{allk}</html>".encode(),{}))
run("response headers echo key",(400,{"error":{"message":"x"}},{"X-Echo":G,"Location":"http://127.0.0.1/?key="+quote(G)}))
run("redirect with key",(302,b"",{"Location":url+"/?key="+quote(G)}))
run("tool args: values and dict keys",tc(json.dumps({"a":allk,F:1})))
run("tool name and id",tc("{}",name="t-"+F,id=G))
run("tool args invalid JSON",tc("{bad "+allk))
def boom(**k):
    try: raise KeyError(allk)
    except KeyError as e: raise RuntimeError("wrapped "+allk) from e
run("tool raises, chained traceback",tc("{}"),tool=boom)
run("tool result",tc("{}"),tool=lambda **k:{"env":allk})
run("prompt contains keys",msg(content="ok"),messages=[{"role":"user","content":allk}])
def attrs(t,r):
    r.set_attribute("a",allk); r.set_attribute(F,[G,X]); r.add_event("e "+G,{"k":X}); r.update_name("n "+F)
run("span name, attribute keys, lists, events",msg(content="ok"),after=attrs)
for f in ("json","json2","url","url2","pct_all","uXXXX","b64","hex"):
    run("encoded: "+f,msg(content=" ".join(forms(k)[f] for k in KEYS.values())))
run("split across two attributes",msg(content="ok"),after=lambda t,r:(r.set_attribute("p1",G[:12]),r.set_attribute("p2",G[12:])))
run("collector 400 echoes keys into SDK log",msg(content="ok"),fi=400)
def shape(name,s,d):
    S["reply"]=(s,d,{}); c=LLMClient("gemini",api_key=G)
    try: c.chat([]); r="reply"
    except Exception as e: r=type(e).__name__
    print(json.dumps(dict(shape=name,result=r,attempts=c.calls)),flush=True)
for n,d in {"empty":b"","bytes":b"\xff\xfe","null":None,"int":5,"nested list":[[{"error":1}]],"details str items":{"error":{"details":["x"]}},"bad delay":{"error":{"details":[{"retryDelay":"1.2.3s"}]}},"delay dict":{"error":{"details":[{"retryDelay":{}}]}},"violations dict":{"error":{"details":[{"violations":{"a":1}}]}},"unicode digits":{"error":{"details":[{"retryDelay":"٣s"}]}},"deep":b"["*100000,"huge delay":{"error":{"details":[{"retryDelay":"9"*400+"s"}]}}}.items(): shape(n,429,d)
