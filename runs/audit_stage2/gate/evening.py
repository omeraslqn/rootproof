"""W5: do accepted remedies still work the same evening (21:00 New York, already tomorrow in UTC)?"""
import sys; sys.path[:0]=['src','scripts']
from dataclasses import replace
from verify_gate import WORLDS, TZ
from core import Action
from toolbox.lab import SeededLab
from worlds import date_worlds as d
with SeededLab(WORLDS['W5']) as lab:
    base=lab.world
    for hours in (0,5,11):
        lab.world=replace(base,clock_start=base.clock_start+hours*3600)
        for name,act in (('nothing',None),('server Karachi',Action.server_setting(TZ,'Asia/Karachi')),('profile New York','p')):
            with lab.fresh_copy() as c:
                if act=='p': d.set_profile_timezone(c,d.HOME)
                elif act: c.apply(act)
                l=d.listed(c,lab.refs); print('NY time %02d:00'%(10+hours),name,'missing task shown:',d.MISSING in l,'goal exact:',d.goal(c,lab.refs)['exact'],l,flush=True)
