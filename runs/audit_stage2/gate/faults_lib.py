"""Inject one or lasting faults into copy 0 of every trial kind the gate runs. The gate code is unmodified;
only the trial name is noted (thread-local) so that the lab knows which copy to break."""
import copy as copying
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
    def _on_fresh_copy(self,trial,repeat,actions,measure,*rest):
        here.t=(trial,repeat); here.n=0; self.seen=getattr(self,'seen',set())|{trial}
        return super()._on_fresh_copy(trial,repeat,actions,measure,*rest)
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
            return ApiResponse(404 if s.l.kind=='404' else 500,{'message':'injected','code':1})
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
        inner=copying.copy(s._l); inner.world=s.world  # keep the hour the gate asked for
        with inner.fresh_copy() as c: yield Copy(s,c,on)
