"""Faults in the trial kinds the fixes added, plus lasting refusals and wrong clocks. Gate unmodified."""
import sys,json; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import faults_lib as F, attack as a, attack3 as b
from dataclasses import replace
from core.types import ApiResponse
from toolbox.case import build_case
from toolbox.lab import SeededLab
from verify_gate import WORLDS
f=lambda x:(x.accepted,[c.code.value for c in x.checks if not c.passed]); out=open('runs/audit_stage2/gate/faults2.jsonl','w')
picks={'W5':(b,['RIGHT Toronto','two interchangeable profiles, two causes','server Karachi, right verdict']),'W2':(b,['RIGHT reverse order, two columns','two interchangeable moves, second path encoded, two causes'])}
class Clocked(F.Lab):
    """Breaks copies that run at a shifted clock (the gate calls copying.copy on the lab)."""
    def fresh_copy(s):
        s._shift=s.world.clock_start!=s._l.world.clock_start; return s._go()
    @F.contextmanager
    def _go(s):
        inner=F.copying.copy(s._l); inner.world=s.world if s.when!='wrongclock' else s._l.world
        with inner.fresh_copy() as c: yield F.Copy(s,c,s._shift and s.when!='wrongclock')
for key,(m,names) in picks.items():
  with SeededLab(WORLDS[key]) as lab:
    case=build_case(lab)
    for t in getattr(m,key)(lab):
      if t[0] not in names: continue
      prop,led=a.make(lab,t); g=F.G(lab,None,4); base=f(g.evaluate(case,prop,led)); kinds=sorted(g.seen-{'arm_check_before','arm_check_after'})
      for k in kinds:
        for when,kind,times in (('write','500',1),('write','500',9),('write','404',9)):
          if k in('baseline','restart','version','remedy') and kind=='500' : continue
          L=F.Lab(lab,k,when,kind,times); r=f(F.G(L,None,4).evaluate(case,prop,led)); line=[key,t[0],k,when,kind,times,L.fired,base,r]; out.write(json.dumps(line)+'\n'); out.flush()
          print('!!' if r[0] and not base[0] or (r!=base and r!=(False,['MEASUREMENT'])) else 'ok',line[1:],flush=True)
      if key=='W5':
        for when,kind in (('write','500'),('late','html'),('wrongclock','-')):
          L=Clocked(lab,'x',when,kind,9); r=f(F.G(L,None,4).evaluate(case,prop,led)); line=[key,t[0],'other hours',when,kind,9,L.fired,base,r]; out.write(json.dumps(line)+'\n'); print('ok' if not r[0] or r==base else '!!',line[1:],flush=True)
