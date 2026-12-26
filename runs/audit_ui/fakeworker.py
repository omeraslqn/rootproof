"""ui.worker with a local fake model, a closed trace port, a temp quota ledger. Mode from file."""
import os,sys,json,threading,glob
from pathlib import Path
A=Path(__file__).parent; sys.path.insert(0,'/Users/user/devpost/src'); sys.path.remove(str(A))
from http.server import BaseHTTPRequestHandler,HTTPServer
import runner.__main__ as M, llm.client as C, ui.worker as W, runner.batch as B
mode=(A/'mode').read_text().strip(); KEY='FAKEKEY-gemini-1234567890'
X='<img src=x onerror=alert(1)><script>alert(2)</script>'
resp=[json.loads(l)['response'] for l in open(glob.glob('runs/stageB/main/k4_case-wmgo_r3*/llm.jsonl')[0])]
n=[0]
class H(BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_POST(s):
        s.rfile.read(int(s.headers['Content-Length'])); st,b=200,None
        if mode=='bad': st,b=400,{'error':{'message':'API key not valid: '+s.headers['Authorization']+' /Users/x '+X}}
        elif mode=='429': st,b=429,{'error':{'message':'quota','details':[]}}
        else:
            b=json.loads(json.dumps(resp[min(n[0],len(resp)-1)])); n[0]+=1
            for c in b['choices'][0]['message']['tool_calls']:
                a=json.loads(c['function']['arguments'])
                for h in a.get('hypotheses') or []:
                    if h.get('statement'): h['statement']=X+KEY+' '+h['statement']
                if a.get('check',None) and 'description' in a['check']: a['check']['description']=X+a['check']['description']
                if 'draft_reply' in a: a['draft_reply']='DRAFTDRAFT We have updated everything'
                c['function']['arguments']=json.dumps(a)
            if mode=='slow': import time; time.sleep(6)
        d=json.dumps(b).encode(); s.send_response(st); s.send_header('Content-Type','application/json'); s.send_header('Content-Length',str(len(d))); s.end_headers(); s.wfile.write(d)
srv=HTTPServer(('127.0.0.1',0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
C.GEMINI_BASE_URL='http://127.0.0.1:%d'%(9 if mode=='refused' else srv.server_port)
M.LEDGER=A/'ledger.jsonl'
def env():
    from llm.secrets import add_secrets
    e={'GEMINI_API_KEY':KEY,'FI_API_KEY':'FAKEFI-abcdef123456','FI_SECRET_KEY':'FAKEFIS-abcdef123456','FI_BASE_URL':'http://127.0.0.1:9','FI_TRACES_URL':'http://127.0.0.1:9'}
    add_secrets(*(e[k] for k in('GEMINI_API_KEY','FI_API_KEY','FI_SECRET_KEY'))); return e
W._environment=env; assert W._settings is M._settings
sys.exit(W.main())
