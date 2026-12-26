"""Auditor's own ui.engine with a local fake model. FAKE=script|429:n|hang:n|slow:sec|refused|bad ; TRACE=closed|ok|half"""
import os,sys,json,threading,time,glob
from pathlib import Path
sys.path.insert(0,'/Users/user/devpost/src')
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import runner.__main__ as M, llm.client as C, ui.engine as W, runner.batch as B
os.chdir('/Users/user/devpost')
mode,_,arg=os.environ['FAKE'].partition(':'); tr=os.environ.get('TRACE','closed'); KEY='FAKEKEY-gemini-1234567890'
out=Path(sys.argv[sys.argv.index('--out')+1])
resp=[json.loads(l)['response'] for l in open(glob.glob('runs/stageB/main/k4_case-wmgo_r3*/llm.jsonl')[0])]
n=[0];t=[0]
class H(BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def say(s,st,b):
        d=json.dumps(b).encode(); s.send_response(st); s.send_header('Content-Type','application/json'); s.send_header('Content-Length',str(len(d))); s.end_headers(); s.wfile.write(d)
    def do_GET(s): s.say(404,{})
    def do_POST(s):
        s.rfile.read(int(s.headers['Content-Length']))
        if 'chat' not in s.path:
            t[0]+=1; return s.say(200 if tr=='ok' or t[0]%2 else 400,{})
        n[0]+=1; (out/f'asked-{n[0]}').touch()
        if mode=='bad': return s.say(400,{'error':{'message':'key '+s.headers['Authorization']}})
        if mode=='429' and n[0]>=int(arg): return s.say(429,{'error':{'message':'quota','details':[]}})
        if mode=='hang' and n[0]>=int(arg): time.sleep(600)
        if mode=='slow': time.sleep(float(arg))
        s.say(200,resp[min(n[0],len(resp))-1])
srv=ThreadingHTTPServer(('127.0.0.1',0),H); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
here='http://127.0.0.1:%d'%srv.server_port
C.GEMINI_BASE_URL='http://127.0.0.1:9' if mode=='refused' else here
M.LEDGER=Path(os.environ['FAKE_LEDGER']); T='http://127.0.0.1:9' if tr=='closed' else here
real=B.check_trace; B.check_trace=lambda f,g:real(f,g,timeout_s=2,poll_s=.5)
W._environment=lambda:{'GEMINI_API_KEY':KEY,'FI_API_KEY':'FAKEFI-abcdef','FI_SECRET_KEY':'FAKEFIS-abcdef','FI_BASE_URL':T,'FI_TRACES_URL':T}
sys.exit(W.main())
