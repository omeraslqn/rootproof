"""Real arms K4 and K3b, real runner, real gate, real tracing code; the model and the trace server are local stubs that
keep every byte they receive. The same scripted run with the world's own facts, no facts, facts that break, other facts."""
import sys,json,gzip,threading,tempfile,time,re; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
from dataclasses import replace
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import runner.batch as rb
from runner.batch import Settings,Slot,load_arm,run_one,POLICIES
from runner.llm import CountingClient
from runner.quota import QuotaLedger
from llm.tracing import TraceTarget
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
from core.record import to_json
from verify_gate import WORLDS
from worlds import date_worlds as d
got,traces,replies=[],[],[]
class H(BaseHTTPRequestHandler):
    def do_POST(s):
        raw=s.rfile.read(int(s.headers['Content-Length'])); raw=gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw
        if s.path.endswith('/chat/completions'):
            got.append(raw); calls=replies.pop(0)
            m={'role':'assistant','content':None,'tool_calls':[{'id':'c%d'%i,'type':'function','function':{'name':n,'arguments':json.dumps(x)}} for i,(n,x) in enumerate(calls)]}
            out=json.dumps({'choices':[{'message':m,'finish_reason':'tool_calls'}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}}).encode()
        else: traces.append(raw); out=b'{}'
        s.send_response(200); s.send_header('Content-Length',str(len(out))); s.send_header('Content-Type','application/json'); s.end_headers(); s.wfile.write(out)
    def do_GET(s): s.send_response(404); s.end_headers()
    def log_message(s,*_): pass
srv=ThreadingHTTPServer(('127.0.0.1',0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); url='http://127.0.0.1:%d'%srv.server_port
rb.check_trace=lambda *x,**k:{}; rb.trace_line=lambda *x:'trace not read back'
def broken(refs): raise ValueError('CANARY-A')
def breaks(v): raise ValueError('CANARY-B %s'%v)
VAR={'own':None,'none':lambda refs:{},'broken':broken,'breaking':lambda refs:{'user.settings.timezone':breaks,'server.service.timezone':breaks},
     'other':lambda refs:{'user.settings.timezone':lambda v:v=='CANARY-C/Zone','CANARY-D':bool}}
api=lambda p,b:{'kind':'API','call':{'method':'POST','path':p,'body':b}}
with SeededLab(WORLDS['W5']) as lab, tempfile.TemporaryDirectory() as tmp:
    world=lab.world; r=lab.refs; page=world.open_page(r)[0]
    with lab.fresh_copy() as c: U=c.request('GET','/user').body['settings']
    bog=[api('/user/settings/general',{**U,'timezone':'America/Bogota'})]; srvny=[{'kind':'SERVER_SETTING','name':'service.timezone','value':d.HOME}]
    v=[{'kind':'VERSION','value':'2.4.0'}]
    hy=[{'id':'h1','statement':'profile','implies':'MISCONFIGURATION','remedy':{'actions':bog}},{'id':'h2','statement':'bug','implies':'SOFTWARE_BUG','remedy':{'actions':v}},{'id':'h3','statement':'server','implies':'MISCONFIGURATION','remedy':{'actions':srvny}}]
    check={'description':'missing','steps':[{'method':'GET','path':page.path}],'present_when':[{'step':0,'path':'body','op':'len_eq','value':2}]}
    P=lambda i:[('propose_verdict',{'verdict':'MISCONFIGURATION','hypotheses':hy,'chosen_id':i,'rival_id':'h2','symptom_check':check,'draft_reply':'x'})]
    pr=lambda **k:[{'hypothesis_id':i,'expects_symptom':x} for i,x in k.items()]
    K4=[[('read_state',{'path':'/user'})],[('check_symptom',{'check':check,'hypotheses':hy})],[('try_actions',{'actions':bog,'predictions':pr(h1=False)})],
        [('try_actions',{'actions':srvny,'predictions':pr(h3=False)})],[('try_version_or_restart',{'step':v[0],'predictions':pr(h1=True,h2=False,h3=True)})],P('h1'),P('h3')]
    for arm,script in (('k4',K4),):
        base=None
        for name,facts in VAR.items():
            lab.world=replace(world,facts=facts) if facts else world
            got.clear(); traces.clear(); replies[:]=list(script); out=Path(tmp)/(arm+name); out.mkdir()
            ql=QuotaLedger(out/'q.jsonl',sleep=lambda s:None) if False else None
            st=Settings(out/'batch',lambda l,rec:CodeGate(l,rec,workers=3),lambda run,cap,log:CountingClient('local',base_url=url+'/v1',log_path=log,ledger=ql,run=run,cap=cap),ql,TraceTarget('local',url,url,'key-for-test-0001','secret-for-test-0001'),{'provider':'local','name':'stub','reasoning_effort':'medium'},say=lambda s:None)
            (out/'batch').mkdir(); case=build_case(lab); end=run_one(Slot(arm,world.case_id,1),load_arm(arm),lab,case,st)
            folder=next(p for p in (out/'batch').iterdir() if p.is_dir()); files={p.name:p.read_text() for p in folder.iterdir()}
            gate=[json.loads(l) for l in files['gate.jsonl'].splitlines()]; fails=[[c['code'] for c in e['data']['result']['checks'] if not c['passed']] for e in gate if e['type']=='gate_result']
            seen=b'\n'.join(got); sent=b'\n'.join(traces); tools=re.findall(r'"failed": ?\[[^\]]*\]|\\"failed\\": ?\[[^\]]*\]',seen.decode())
            words=lambda b:{w:b.count(w.encode()) for w in ('CANARY','FACTS','New_York','Toronto','customer lives','cannot be read')}
            local=b'\n'.join(files[n].encode() for n in files if n not in('gate.jsonl',))
            print(arm,name,end['status'],end['verdict'],'left in script',len(replies),'gate',fails,'model bytes',len(seen),words(seen),'trace bytes',len(sent),len(traces),words(sent),'local files w/o gate.jsonl',words(local),{n for n in files if 'FACTS' in files[n]},flush=True)
            sha=__import__('hashlib').sha256(seen).hexdigest(); base=base or (sha,seen)
            spans=json.dumps([{k:x for k,x in json.loads(l)['span'].items() if k in('name','attributes','events','status')} for l in files['spans.jsonl'].splitlines()],sort_keys=True); 
            norm=re.sub(re.escape(folder.name),'RUN',re.sub(re.escape(arm+name),'OUT',spans)); norm=re.sub(r'"timestamp": "[^"]*"','',norm)
            print('   same model requests as own facts:',sha==base[0],'| reply:',end and json.loads(files['result.json'])['reply'][:160].replace('\n',' '),flush=True)
            sb=globals().setdefault('sb',{}); sb.setdefault(arm,norm); print('   same span contents:',norm==sb[arm])
            import difflib; print('   DIFF:',[(base[1][max(0,i-60):i+30],seen[max(0,i-60):i+30]) for i in range(min(len(seen),len(base[1]))) if seen[i]!=base[1][i]][:3], sum(x!=y for x,y in zip(seen,base[1])),'bytes differ')
            if name=='own': print('   told:',sorted(set(tools))[:4]); Path('runs/audit_stage2/gate/arm_leak_%s_requests.json'%arm).write_bytes(got[-1])
