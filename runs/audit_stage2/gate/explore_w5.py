"""Which (server tz, profile tz) pairs show the customer's exact day? Date world b (W5)."""
import sys, json
sys.path[:0]=['src','scripts']
from verify_gate import WORLDS, TZ
from core import Action
from toolbox.lab import SeededLab
from worlds import date_worlds as d
def zone(o): return "Etc/GMT%+d"%(-o) if o else "UTC"
exp={t for t,x in {**d.TASKS,**d.EDGE_TASKS}.items() if x and x[0]==0}
out=open('runs/audit_stage2/gate/w5_zones.jsonl','w')
with SeededLab(WORLDS['W5']) as lab:
  for v in ('2.3.0','2.4.0'):
    with lab.fresh_copy() as c:
        d._create(c,lab.refs,d.EDGE_TASKS)
        if v!='2.3.0': c.apply(Action.version(v))
        for s in range(-12,15):
            r=c.apply(Action.server_setting(TZ,zone(s)))
            row=''
            for p in range(-12,15):
                d.set_profile_timezone(c,zone(p))
                l=set(d.listed(c,lab.refs))
                sym=d.MISSING not in l; ex=l==exp
                row+='O' if ex else ('s' if sym else '.')
                out.write(json.dumps([v,s,p,sym,ex,sorted(l)])+'\n')
            print(v,'server%+3d'%s,row,flush=True)
