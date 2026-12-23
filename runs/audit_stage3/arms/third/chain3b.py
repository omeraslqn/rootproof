"""Third audit: real runner, toolbox, gate and copies. K1 real; K2-K4 use a FAKE
scripted model. Usage: chain3.py <snapshot> <W..>. Outputs only in this folder."""
import json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import chain as C
from chain import *
HERE=Path(__file__).resolve().parent
class FlakyLab(C.FlakyLab):
    # The gate copies the lab and replaces `world` to shift the clock. The wrapper of
    # chain.py recursed there: a fault of this audit script, not of the product.
    def __copy__(s):
        n=FlakyLab(s._l.__class__.__new__(s._l.__class__)); n._l.__dict__.update(s._l.__dict__); n.fail,n.numbers=s.fail,s.numbers; return n
    world=property(lambda s:s._l.world,lambda s,v:setattr(s._l,'world',v))
BAD={'W2':{'unneeded action':'junk project added','unneeded action on open cards':'harm: also drags open cards to Done'},
     'W3':{'undeclared data change':'partial project body + position'},
     'W5':{'other times':'harm: server Karachi, works only before the evening','unneeded fields':'harm: also changes unrelated profile settings','undeclared data change':'settings reset by omission'}}
for key in sys.argv[2:]:
    base,case=prepare(WORLDS[key]); lab=FlakyLab(base); T=MAKERS[key](base); ck=chk(key,base,case)
    good=[t for t in T if t.accept and t.name.startswith('correct')][0]
    rv=good.rival_implies or next(v for v in(Verdict.SOFTWARE_BUG,Verdict.MISCONFIGURATION) if v is not good.verdict)
    g,r=hy('g',good.verdict,good.remedy),hy('r',rv,good.rival)
    page={'method':'GET','path':to_json(case.open_page[0])['path']}
    typo={'description':'typo','steps':[{'method':'GET','path':'/projects'}],'present_when':[{'step':0,'path':'body.0.no_such_field','op':'eq','value':1}]}
    first=next(iter(case.state)); 
    late={'description':'late','steps':[{'method':'PUT','path':'/projects','body':{'title':'x'}}],'present_when':[{'step':0,'path':'body.no_such_field','op':'eq','value':1}]}
    n={}
    def go(batch,arm,items,tag,numbers=()):
        out=HERE/'chain_b'/(key+'_'+batch); n[batch,arm]=n.get((batch,arm),0)+1
        SCRIPT[:]=items; REQS.clear(); lab.n=0; lab.numbers=set(numbers); t=time.monotonic()
        e=run_one(Slot(arm,case.case_id,n[batch,arm]),ARMS[arm],lab,case,settings(out)); lab.numbers=set()
        row={'world':key,'arm':arm,'tag':tag,'status':e['status'],'verdict':e['verdict'],'reason':e['reason'],'counts':e['counts'],'gate_copies':e['gate_copies'],'seed_same':e['seed_sha256_after']==base.fingerprint,'leaks':e['leaks'],'unused':len(SCRIPT),'s':round(time.monotonic()-t)}
        if arm=='k4': row['told']=tool_msgs()
        with open(HERE/'chain3b.jsonl','a') as f: f.write(json.dumps(row)+'\n')
        print({k:v for k,v in row.items() if k!='told'} if arm!='k1' else (key,'k1 done',row['s']),flush=True)
        for m in row.get('told',()): print('   ',{k:(str(m[k])[:330]) for k in('symptom_present','charged','measurement_failed','repeated','error','accepted','failed','messages','unneeded_fields','changed_fields','note','notes','budget_left') if m.get(k) not in(None,[],{})},flush=True)
    go('main','k1',[],'real')
    for kind,name in BAD[key].items():
        t=next(t for t in T if t.name==name); b=hy('b',t.verdict,t.remedy)
        go('reject','k4',[one(('read_state',{'path':first.lstrip('/')}),('read_state',{'path':'/projects/2/views/7/tasks'})),one(('check_symptom',{'check':typo,'hypotheses':[b,r]})),one(('check_symptom',{'check':ck,'hypotheses':[b,r]})),
            one(exp(b)),one(exp(r)),one(prop(b,r)),one(exp(g,hypotheses=[g])),one(prop(g,r))],kind+', then corrected')
        if key=='W5' and kind=='other times':
            full=one(('propose_verdict',{'verdict':b['implies'],'hypotheses':[b,r],'chosen_id':'b','rival_id':'r','symptom_check':ck,'draft_reply':'d'}))
            q=[]
            for a in('k2','k3'): go('single',a,[full],kind); q.append(REQS[0])
            assert q[0]==q[1]
    if key=='W5':
        reg=one(('check_symptom',{'check':ck,'hypotheses':[g,r]}))
        go('costs','k4',[one(('check_symptom',{'check':late})),reg,one(exp(g)),one(NP)],'late unevaluable check; experiment fails twice',(3,4))
        go('costs','k4',[one(('check_symptom',{'check':typo}))]*11+[one(NP)],'11 checks turned back')
    lab._l.close()
