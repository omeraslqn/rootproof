"""Independent audit: fake LLM + collector on 127.0.0.1 with fake keys. Prints one JSON line per check."""
import contextlib, gzip, importlib.util, io, json, shutil, subprocess, sys, tempfile, threading, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT/"src"))
from llm import LLMClient, LLMError, QuotaExceeded, client as C, tracing as T
KEYS = {"GEMINI_API_KEY":"AUDITgeminiKEY0001","FI_API_KEY":"AUDITfiKEY0002","FI_SECRET_KEY":"AUDITfiSECRET0003"}
S = dict(replies=[], chats=0, bodies=[], gets=[])
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def out(self,s,b):
        self.send_response(s); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        b=self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.endswith("/chat/completions"):
            S["chats"]+=1; s,d=S["replies"].pop(0) if S["replies"] else (429,{}); return self.out(s,d.encode() if isinstance(d,str) else json.dumps(d).encode())
        if self.headers.get("Content-Encoding")=="gzip": b=gzip.decompress(b)
        S["bodies"].append((self.path,b)); self.out(200,b"")
    def do_GET(self): S["gets"].append(self.path); self.out(401,b"{}")
srv=ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{srv.server_port}"
os.environ["FI_BASE_URL"]=url; os.environ.pop("FI_TRACES_URL",None); C.GEMINI_BASE_URL=url; T.FI_API_URL=url; C.time.sleep=lambda s:None
def emit(c,**k): print(json.dumps({"check":c,**k}),flush=True)
def where(blob): return [n for n,v in KEYS.items() if v.encode() in blob]

spec=importlib.util.spec_from_file_location("smoke",ROOT/"scripts/smoke_trace.py"); sm=importlib.util.module_from_spec(spec); spec.loader.exec_module(sm)
def smoke(name,replies,env=KEYS):
    tmp=Path(tempfile.mkdtemp()); S.update(replies=list(replies),chats=0,bodies=[],gets=[]); sm.ROOT=tmp; sm.dotenv_values=lambda p:env; sys.argv=["x"]
    o,e=io.StringIO(),io.StringIO()
    with contextlib.redirect_stdout(o),contextlib.redirect_stderr(e): code=sm.main()
    files=b"".join(p.read_bytes() for p in tmp.rglob("*") if p.is_file())
    emit("smoke",case=name,exit=code,llm_http_calls=S["chats"],trace_posts=len(S["bodies"]),trace_paths=sorted({p for p,_ in S["bodies"]}),
         keys_in_files=where(files),keys_in_traces=where(b"".join(b for _,b in S["bodies"])),keys_in_output=where((o.getvalue()+e.getvalue()).encode()),stdout=o.getvalue().replace(str(tmp),"TMP")[:300])
    shutil.rmtree(tmp)
g=KEYS["GEMINI_API_KEY"]
call={"id":"c","type":"function","function":{"name":"add_numbers","arguments":'{"a":19,"b":23}'}}
smoke("normal, trace API 401",[(200,{"choices":[{"message":{"role":"assistant","content":None,"tool_calls":[call]}}]})])
smoke("400 error echoes the key",[(400,[{"error":{"message":f"API key {g} not valid"}}])])
smoke("429 error echoes the key",[(429,[{"error":{"message":f"quota for {g}"}}])])
smoke("model text echoes the key, no tool call",[(200,{"choices":[{"message":{"role":"assistant","content":g}}]})])
smoke("empty env",[],{}); smoke("blank gemini key",[],{**KEYS,"GEMINI_API_KEY":""}); smoke("no FI secret",[],{k:v for k,v in KEYS.items() if k!="FI_SECRET_KEY"})

def direct(name,replies,**kw):
    S.update(replies=list(replies),chats=0); c=LLMClient("gemini",api_key=g,**kw)
    try: r=c.chat([]); res="reply"
    except Exception as x: res=type(x).__name__; key=g in str(x)
    else: key=False
    emit("direct",case=name,result=res,http_calls=S["chats"],key_in_exception=key)
direct("429",[(429,{})]); direct("503 then 429",[(503,{}),(429,{})]); direct("429 non-JSON body",[(429,"<html>busy")]); direct("429 details as strings",[(429,{"error":{"message":"q","details":["x"]}})])
direct("429 bad retryDelay",[(429,{"error":{"message":"q","details":[{"retryDelay":"1.2.3s"}]}})]); direct("403 billing",[(403,{"error":{"message":"FREE_TIER_VERIFICATION_REQUIRED"}})]); direct("503 x5",[(503,{})]*5)
# Real script in a clean copy with no .env anywhere near it
tmp=Path(tempfile.mkdtemp()); shutil.copytree(ROOT/"src",tmp/"src"); shutil.copytree(ROOT/"scripts",tmp/"scripts")
p=subprocess.run([sys.executable,str(tmp/"scripts/smoke_trace.py")],capture_output=True,text=True,env={"PATH":"/usr/bin:/bin","GEMINI_API_KEY":"shellkey"})
emit("no .env, real script",exit=p.returncode,stdout=p.stdout.replace(str(tmp),"TMP"),stderr=p.stderr[-300:],runs_created=(tmp/"runs").exists()); shutil.rmtree(tmp)
