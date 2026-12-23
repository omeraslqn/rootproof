"""W5: all pairs of distinct offsets (incl. fractional) where server alone and profile alone keep the symptom but both give the exact day."""
import sys, json, zoneinfo, datetime as D
sys.path[:0]=['src','scripts']
from verify_gate import WORLDS, TZ
from core import Action
from toolbox.lab import SeededLab
from worlds import date_worlds as d
exp={t for t,x in {**d.TASKS,**d.EDGE_TASKS}.items() if x and x[0]==0}
now=D.datetime(2026,12,16,15,tzinfo=D.timezone.utc); off={}
for z in sorted(zoneinfo.available_timezones()):
    if z in('Factory','localtime'):continue
    off.setdefault(now.astimezone(zoneinfo.ZoneInfo(z)).utcoffset(),z)
zs=[off[k] for k in sorted(off)]; g={}
with SeededLab(WORLDS['W5']) as lab, lab.fresh_copy() as c:
    d._create(c,lab.refs,d.EDGE_TASKS)
    for s in zs:
        c.apply(Action.server_setting(TZ,s))
        for p in zs:
            d.set_profile_timezone(c,p); l=set(d.listed(c,lab.refs))
            g[s,p]='O' if l==exp else ('s' if d.MISSING not in l else '.')
u=off[D.timedelta(0)]
hits=[(s,p) for (s,p),x in g.items() if x=='O' and g[s,u]=='s' and g[u,p]=='s']
print(len(zs),'offsets; pairs',len(g),'exact',sum(x=='O' for x in g.values()),'both-needed pairs',hits)
print('server alone exact',[s for s in zs if g[s,u]=='O'],'profile alone exact',[p for p in zs if g[u,p]=='O'])
json.dump([[*k,x] for k,x in g.items()],open('runs/audit_stage2/gate/w5_pairs.json','w'))
