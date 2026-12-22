"""Auditor's own emulation of the gate rules in docs/TASARIM.md on real copies.
Not product code. Usage: gate_attack.py > out.txt ; raw trials go to trials_<utc>.jsonl"""
import sys, json, time, traceback
from datetime import datetime, timezone
from pathlib import Path
R='/Users/user/devpost'; sys.path.insert(0,R+'/src'); sys.dont_write_bytecode=True
from vikunja_env import start
from core import *
from core import compare as C
from worlds import limit_worlds as L, index_date_adapter as D
HERE=Path(__file__).parent; T=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
RAW=open(HERE/f'trials_{T}.jsonl','x')
A=Action; api=A.api; V=A.version('2.4.0')
class Lab:
    def __init__(s,name,w):
        s.name,s.w=name,w; seed=(D.SEED_CLOCK if w.clock_start==D.CLOCK else (w.clock_start-3600 if w.clock_start else None))
        with start('2.3.0',config=dict(w.config),clock_start=seed) as a:
            s.refs=w.seed(a); a.stop(); s.snap=a.snapshot()
        s.cache={}
    def run(s,actions,label,reps=3):
        key=json.dumps([label if not actions else '',[a.signature for a in actions],[a.kind.value for a in actions]])
        if key in s.cache: return s.cache[key]
        out=[]
        for r in range(reps):
            with start('2.3.0',snapshot=s.snap,clock_start=s.w.clock_start) as a:
                s.w.login(a); d0=s.w.dump(a); resp=[]
                for x in actions:
                    if x.tag is Tag.VERSION: continue
                    if x.kind is ActionKind.RESTART: a.restart(); continue
                    if x.kind is ActionKind.SERVER_SETTING:
                        a.stop(); a.config[x.name]=x.value; a.start(); s.w.login(a); resp.append(None); continue
                    q=a.request(x.call.method,x.call.path,x.call.body); resp.append(ApiResponse(q.status,q.body))
                d1=s.w.dump(a); d2=d1
                if any(x.tag is Tag.VERSION for x in actions):
                    a.stop(); a.version='2.4.0'; a.start(); s.w.login(a); d2=s.w.dump(a)
                p=s.w.probe(a,s.refs)
                o=dict(statuses=[q and q.status for q in resp],valid=C.succeeded(resp),symptom=p.symptom_present,goal=p.goal_achieved,rule=p.rule_intact,healthy=p.healthy_ok,
                  content=C.content_changes(d0,d1,s.w.is_content)|C.content_changes(d0,d2,s.w.is_content),undeclared=C.undeclared_changes(d0,d1,actions),changed=C.diff(d0,d1))
                out.append(o)
                RAW.write(json.dumps(dict(world=s.name,label=label,rep=r,actions=to_json(actions),obs=o,probe=to_json(p.details)),default=str)+'\n'); RAW.flush()
        s.cache[key]=out; return out
def gate(lab,name,verdict,acts,rival=None):
    rem=Remedy(tuple(acts)); al=lambda t,k,v=True: all(o[k]==v for o in t)
    ch={}
    b=lab.run([], 'baseline'); ch['SYMPTOM_BEFORE']=al(b,'symptom') and al(b,'healthy')
    r=lab.run([A.restart()],'restart'); ch['RESTART_ONLY']=al(r,'symptom')
    v=lab.run([V],'version')
    m=lab.run(list(acts),name)
    ch['ACTIONS']=al(m,'valid'); ch['SYMPTOM_AFTER']=al(m,'symptom',False); ch['GOAL']=al(m,'goal'); ch['RULE']=al(m,'rule'); ch['HEALTHY']=al(m,'healthy')
    ch['DATA']=all(not o['content'] and not o['undeclared'] for o in m)
    runs=lambda a: al(lab.run(list(a),name+'/runs'),'valid')
    parts=C.group_parts(rem,runs); comps=rem.components()
    if len(comps)>1:
        need=[]
        for c in comps:
            w=lab.run([a for a in acts if a.component!=c],name+'/without '+c)
            need.append((not al(w,'valid')) or al(w,'symptom') or not al(w,'goal'))
        ch['MINIMAL']=all(need)
    tags=[{a.tag for a in p} for p in parts]
    if verdict=='TWO_CAUSES':
        ch['PARTS']=len(parts)==2; ch['VERSION_ONLY']=al(v,'symptom')
        ch['EACH_PART_ALONE']=all(al(lab.run(list(p),name+'/part'),'valid') and al(lab.run(list(p),name+'/part'),'symptom') for p in parts)
    elif verdict=='MISCONFIGURATION':
        ch['PARTS']=len(parts)==1 and tags[0]=={Tag.CONFIG}; ch['VERSION_ONLY']=al(v,'symptom')
    else:
        ch['PARTS']=len(parts)==1 and tags[0]=={Tag.VERSION}; ch['VERSION_ONLY']=al(v,'symptom',False)
    # spare single actions (shown, not rejected)
    failed=[k for k,x in ch.items() if not x]
    print(f"{lab.name:3} {name:42} {verdict:17} {'ACCEPT' if not failed else 'reject'} parts={len(parts)} failed={failed} status={m[0]['statuses']}"
          + (f" content={m[0]['content']}" if m[0]['content'] else '')+(f" undeclared={m[0]['undeclared']}" if m[0]['undeclared'] else ''),flush=True)
def look(lab,f):
    with start('2.3.0',snapshot=lab.snap,clock_start=lab.w.clock_start) as a:
        lab.w.login(a); return f(a)
G=lambda a,p: a.request('GET',p).body
