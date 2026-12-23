"""Inject one or lasting faults into copy 0 of every trial kind the gate runs. The gate code is unmodified;
only the trial name is noted (thread-local) so that the lab knows which copy to break."""
import sys, json, threading, collections
from contextlib import contextmanager
sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import attack as a
from core.types import ApiResponse
from gate import CodeGate
from toolbox.case import build_case
from toolbox.lab import SeededLab
from verify_gate import WORLDS, MAKERS, build
here=threading.local()
class G(CodeGate):
    def _on_fresh_copy(self,trial,repeat,actions,measure):
        here.t=(trial,repeat); here.n=0; self.seen=getattr(self,'seen',set())|{trial}
        return super()._on_fresh_copy(trial,repeat,actions,measure)
class Copy:
    def __init__(s,lab,c,on): s.l,s.c,s.on,s.n,s.fired=lab,c,on,0,False
    def _hit(s,method):
        if not s.on: return False
        s.n+=1
        if s.l.when=='first' : go=s.n==1
        elif s.l.when=='late': go=s.n>=25 and not s.fired
        else: go=method!='GET' and not s.fired
        if go: s.fired=True; s.l.fired+=1
        return go
    def request(s,m,p,b=None):
        if s._hit(m):
            if s.l.kind=='raise': raise TimeoutError('injected')
            if s.l.kind=='html': return ApiResponse(200,'<html>busy</html>')
            return ApiResponse(500,{'message':'Internal Server Error'})
        return s.c.request(m,p,b)
    def apply(s,x):
        if x.call and s._hit(x.call.method): return ApiResponse(500,{'message':'Internal Server Error'})
        return s.c.apply(x)
class Lab:
    def __init__(s,lab,trial,when,kind,times): s.world,s.refs,s._l=lab.world,lab.refs,lab; s.trial,s.when,s.kind,s.times,s.fired=trial,when,kind,times,0
    @contextmanager
    def fresh_copy(s):
        t=getattr(here,'t',None); on=t==(s.trial,0) and here.n<s.times
        if t: here.n+=1
        with s._l.fresh_copy() as c: yield Copy(s,c,on)
picks={'W3':['identifier + renumber, one setting','RIGHT: 2.4.0 listed before the identifier'],'W4':['sham with a ledger that supports it'],
       'W2':['two moves, second path percent-encoded','RIGHT: percent-encoded path'],'W5':['RIGHT: profile Panama (same clock today)']}
out=open('runs/audit_stage2/gate/faults.jsonl','w'); cnt=collections.Counter(); bad=0
for key in sys.argv[1:] or picks:
  with SeededLab(WORLDS[key]) as lab:
    case=build_case(lab)
    for t in getattr(a,key)(lab):
      if t[0] not in picks[key]: continue
      prop,led=a.make(lab,t); g=G(lab,None,3); base=g.evaluate(case,prop,led); names=sorted(g.seen)
      for name in names:
        for when,kind,times in (('write','500',1),('late','raise',1),('write','500',9),('late','html',9)):
          for times in (times,):
            L=Lab(lab,name,when,kind,times); r=G(L,None,3).evaluate(case,prop,led)
            f=lambda x:(x.accepted,[c.code.value for c in x.checks if not c.passed])
            if L.fired==0: verdict='not fired'
            elif times==1: verdict='same' if f(r)==f(base) else 'CHANGED'
            else: verdict='unmeasured' if f(r)==(False,['MEASUREMENT']) else ('same' if f(r)==f(base) else 'CHANGED')
            cnt[times,verdict]+=1
            line=[key,t[0],name,when,kind,times,L.fired,verdict,f(base),f(r),r.durability.value]; out.write(json.dumps(line)+'\n'); out.flush()
            if verdict=='CHANGED' or (r.accepted and not base.accepted): print('!!',line,flush=True)
      print(key,t[0],names,dict(cnt),flush=True)
