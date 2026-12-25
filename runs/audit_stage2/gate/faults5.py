"""HTTP 500 (and other faults) in every trial kind, reads and writes, on right and wrong proposals. Gate unmodified."""
import sys; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import faults_lib as F, attack as a, attack5 as b
f=lambda x:(x.accepted,[c.code.value for c in x.checks if not c.passed]); n=bad=0
picks={'W5':['RIGHT profile America/New_York','profile Bogota by capital key'],'W4':['server UTC'],'W3':['RIGHT identifier + position']}
for key,names in picks.items():
  with F.SeededLab(F.WORLDS[key]) as lab:
    case=F.build_case(lab)
    for t in getattr(b,key)(lab):
      if t[0] not in names: continue
      prop,led=a.make(lab,t); g=F.G(lab,None,3); base=f(g.evaluate(case,prop,led)); kinds=sorted(g.seen-{'arm_check_before','arm_check_after'})
      print(key,t[0],base,kinds)
      for k in kinds:
        for when,kind,times in (('first','500',1),('first','500',9),('late','500',1),('late','500',9),('write','500',9)):
          L=F.Lab(lab,k,when,kind,times); r=f(F.G(L,None,3).evaluate(case,prop,led))
          if not L.fired: continue
          want=[base] if times==1 else [(False,['MEASUREMENT'])]
          ok=r in want; n+=1; bad+=not ok; print('ok' if ok else ('!! WRONG ACCEPT' if r[0] and not base[0] else '??'),key,t[0],k,when,kind,times,'fired',L.fired,r,flush=True)
print(n,'faults fired; not as expected:',bad)
