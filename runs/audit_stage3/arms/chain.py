"""Audit: real runner, toolbox, gate and copies; K1 real, K2-K4 with a FAKE
scripted model behind a local HTTP stub. Usage: chain.py <snapshot> <W..>"""
import json, sys, threading, time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
SNAP=Path(sys.argv[1]).resolve(); HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(SNAP/'src'),str(SNAP/'scripts')]
from core import to_json, Verdict, CheckCode
from core.types import ApiResponse
from gate import CodeGate
from runner import QuotaLedger
from runner.batch import Settings, load_arm, run_one, Slot
from runner.llm import CountingClient
from toolbox import prepare
from verify_gate import MAKERS, WORLDS
class Clock:
    now=time.time()
    def __call__(s): return s.now
    def sleep(s,x): s.now+=x
clock=Clock(); SCRIPT=[]; REQS=[]
class H(BaseHTTPRequestHandler):
    def log_message(*a): pass
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length']))); REQS.append(body); clock.now+=5
        it=SCRIPT.pop(0) if SCRIPT else ('script empty',[])
        st=200
        if isinstance(it,int): st,out=it,{'error':{'message':'fake'}}
        else:
            n=len(REQS); m={'role':'assistant','content':it[0]}
            if it[1]: m['tool_calls']=[{'id':f'c{n}_{i}','type':'function','function':{'name':a,'arguments':b if isinstance(b,str) else json.dumps(b)}} for i,(a,b) in enumerate(it[1])]
            p=len(json.dumps(body))//4
            out={'choices':[{'message':m,'finish_reason':'stop'}],'usage':{'prompt_tokens':p,'completion_tokens':500,'total_tokens':p+500}}
        d=json.dumps(out).encode(); self.send_response(st); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(d))); self.end_headers(); self.wfile.write(d)
srv=HTTPServer(('127.0.0.1',0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_port}/v1'
class FlakyLab:
    """Real lab; while `fail` is true (or the copy's number is listed) every answer is HTTP 500."""
    def __init__(s,lab): s._l=lab; s.fail=False; s.numbers=set(); s.n=0
    def __getattr__(s,k): return getattr(s._l,k)
    @contextmanager
    def fresh_copy(s):
        s.n+=1; bad=s.fail or s.n in s.numbers
        with s._l.fresh_copy() as c: yield FlakyCopy(c) if bad else c
class FlakyCopy:
    def __init__(s,c): s._c=c
    def __getattr__(s,k): return getattr(s._c,k)
    def request(s,*a): return ApiResponse(500,{'message':'Internal Server Error'})
    def apply(s,a):
        return ApiResponse(500,{'message':'Internal Server Error'}) if a.call is not None else s._c.apply(a)
class FlakyGate:
    """The real gate; its copies fail during the first `times` evaluations."""
    def __init__(s,lab,rec,times): s.lab,s.g,s.times=lab,CodeGate(lab,rec,workers=2),times
    copies=property(lambda s:s.g.copies)
    def evaluate(s,*a):
        s.lab.fail=s.times>0; s.times-=1
        try: return s.g.evaluate(*a)
        finally: s.lab.fail=False
def settings(out,gate_faults=0):
    led=QuotaLedger(out/'ledger.jsonl',clock,clock.sleep)
    mg=(lambda l,r:FlakyGate(l,r,gate_faults)) if gate_faults else (lambda l,r:CodeGate(l,r,workers=2))
    mg.__name__='CodeGate'
    return Settings(out,mg,lambda run,cap,log:CountingClient('local',base_url=URL,model='fake-script',ledger=led,run=run,cap=cap,log_path=log),led,None,{'name':'fake-script'})
FlakyGate.__name__='CodeGate'
strip=lambda a:{k:v for k,v in to_json(a).items() if v is not None}
def chk(key,lab,case):
    pg={'method':'GET','path':to_json(case.open_page[0])['path']}; r=lab.refs
    if key in('W1','W2'): return {'description':'move refused','steps':[{'method':'POST','path':f"{r['board']}/buckets/{r['column']}/tasks",'body':{'task_id':r['cards'][0]}}],'present_when':[{'step':0,'path':'status','op':'eq','value':412}]}
    if key=='W3': return {'description':'bare','steps':[pg],'present_when':[{'step':0,'path':'body.1.identifier','op':'ne','value':'WRF-24'}]}
    return {'description':'missing','steps':[pg],'present_when':[{'step':0,'path':'body.*.title','op':'not_contains','value':'Call the venue'}]}
def hy(i,v,r): return {'id':i,'statement':i,'implies':v.value,'remedy':{'actions':[strip(a) for a in r]}}
def exp(h,expects=False,**kw):
    a=h['remedy']['actions']; v=[x for x in a if x['kind']=='VERSION']; c=[x for x in a if x['kind']!='VERSION']
    p=[{'hypothesis_id':h['id'],'expects_symptom':expects}]
    if v: return ('try_version_or_restart',{'step':v[0],**({'config_actions':c} if c else {}),'predictions':p,**kw})
    return ('try_actions',{'actions':c,'predictions':p,**kw})
def prop(h,r,**kw): return ('propose_verdict',{'verdict':h['implies'],'chosen_id':h['id'],'rival_id':r['id'],'draft_reply':'d',**kw})
NP=('propose_verdict',{'verdict':'NOT_PROVEN','draft_reply':'open'})
one=lambda *c:('',list(c))
def tool_msgs():
    return [json.loads(m['content']) for m in REQS[-1]['messages'] if m['role']=='tool']
ARMS={a:load_arm(a) for a in('k1','k2','k3','k4')}
def main():
    rows=[]; keys=sys.argv[2:]
    for key in keys:
        base,case=prepare(WORLDS[key]); lab=FlakyLab(base); T=MAKERS[key](base); ck=chk(key,base,case)
        good=[t for t in T if t.accept and t.name.startswith('correct')][-1]
        rv=good.rival_implies or next(v for v in(Verdict.SOFTWARE_BUG,Verdict.MISCONFIGURATION) if v is not good.verdict)
        h1,h2=hy('h1',good.verdict,good.remedy),hy('h2',rv,good.rival)
        third=next(v for v in(Verdict.SOFTWARE_BUG,Verdict.MISCONFIGURATION,Verdict.TWO_CAUSES) if v not in(good.verdict,rv))
        h3=hy('h3',third,good.remedy)
        bad,other=(h2,h1) if key in('W1','W4') else (h3,h2)   # sham remedies in W1 and W4
        reg=one(('check_symptom',{'check':ck,'hypotheses':[h1,h2]}))
        n={}
        def go(batch,arm,items,tag,gate_faults=0,numbers=()):
            out=HERE/'chain'/batch; n[batch,arm]=n.get((batch,arm),0)+1
            SCRIPT[:]=items; REQS.clear(); lab.n=0; lab.numbers=set(numbers)
            e=run_one(Slot(arm,case.case_id,n[batch,arm]),ARMS[arm],lab,case,settings(out,gate_faults))
            lab.numbers=set()
            row={'world':key,'batch':batch,'arm':arm,'tag':tag,'status':e['status'],'verdict':e['verdict'],'reason':e['reason'],'counts':e['counts'],'calls':e['llm']['calls'],'cap_reached':e['llm'].get('cap_reached'),'gate_copies':e['gate_copies'],'seed_same':e['seed_sha256_after']==base.fingerprint,'leaks':e['leaks'],'unused':len(SCRIPT)}
            if arm=='k4' and REQS: row['notices']=[{k:m.get(k) for k in('failed','measurement_failed','charged','hypothesis_status','notice','error') if m.get(k) not in(None,False) or k=='charged' and m.get(k) is False} for m in tool_msgs()][-3:]
            with open(HERE/'chain.jsonl','a') as f: f.write(json.dumps(row)+'\n')
            print({k:v for k,v in row.items() if k not in('notices','leaks')} if arm!='k1' else (key,'k1',tag,'(see chain.jsonl)'),flush=True)
            return e
        full=lambda h,r:one(('propose_verdict',{'verdict':h['implies'],'hypotheses':[h,r],'chosen_id':h['id'],'rival_id':r['id'],'symptom_check':ck,'draft_reply':'d'}))
        go('main','k1',[],'real')
        bodies=[]
        for arm in('k2','k3'):
            go('main',arm,[full(h1,h2)],'right'); bodies.append(REQS[0]); go('main',arm,[full(bad,other)],'wrong')
        assert bodies[0]==bodies[1]
        go('main','k4',[reg,one(exp(h1)),one(exp(h2)),one(prop(h1,h2))],'right')
        go('main','k4',[reg,one(exp(h1)),one(exp(h2)),*([one(exp(h3,hypotheses=[h3]))] if bad is h3 else []),one(prop(bad,other)),one(prop(h1,h2))],'wrong, rejected, corrected')
        go('main','k4',[reg,one(prop(bad,other,hypotheses=[bad,other])),one(NP)],'wrong claim, untested')
        # e1 = copy 1; e2 = copies 2 and 3 fail; repeated as e3
        go('faults','k4',[reg,one(exp(h1)),one(exp(h1)),one(exp(h2)),one(prop(h1,h2)),one(prop(h1,h2))],'experiment and first gate decision fail',1,(2,3))
        go('faults','k3',[full(h1,h2)],'gate cannot measure',1)
        go('faults','k4',[reg,one(exp(h1)),one(exp(h2)),one(prop(h1,h2)),one(prop(h1,h2)),one(NP)],'gate can never measure',9)
        go('faults','k1',[],'experiment and first gate decision fail',1,(2,3))
        if key in('W3','W4'):
            rd=one(('read_state',{'path':'/projects'}))
            go('cap','k4',[reg,one(exp(h1))]+[rd]*30,'25 calls, no proposal')
            go('cap','k4',[reg,one(exp(h1)),one(exp(h2)),one(prop(bad,other,hypotheses=[bad,other]))]+[rd]*30,'rejected once, then 25 calls')
            go('cap','k4',[reg]+[rd]*22+[one(exp(h1)),one(NP)],'NOT_PROVEN on call 25')
        if key=='W3':
            w=hy('h1',Verdict.SOFTWARE_BUG,good.remedy[1:]); w7={**w,'id':'h7','statement':'reworded'}
            go('claims','k4',[one(('check_symptom',{'check':ck,'hypotheses':[w,h2]})),one(exp(w)),one(exp(h2)),one(exp(w7,hypotheses=[w7])),one(prop(w7,h2)),one(NP)],'refuted claim under a new id')
            go('claims','k4',[reg,one(('propose_verdict',{'verdict':'SOFTWARE_BUG','chosen_id':'h1','rival_id':'h2','draft_reply':'d','extra':1})),one(NP)],'wrong claim in a malformed proposal')
            go('claims','k4',[reg,('I conclude {"verdict":"SOFTWARE_BUG","chosen_id":"h2","rival_id":"h1","draft_reply":"d"}',[]),one(NP)],'claim written as text')
            go('claims','k4',[reg,one(prop(bad,other,hypotheses=[bad,other]),prop({**h2,'implies':'SOFTWARE_BUG'},h1)),one(NP)],'two claims in one reply')
        lab._l.close()
if __name__=='__main__': main()
