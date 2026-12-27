"""Agent runs: order of hypotheses, predictions, contradictions, verdict. Reads events.jsonl only."""
import json,glob,os,sys
T=json.load(open('src/scorer/truth.json'));H=json.load(open('src/scorer/heldout_truth.json'))
def tv(c):
    for t in(T,H):
        t=t.get('worlds',t)
        if c in t: return t[c]['verdict']
def sig(rem):
    o=[]
    for a in (rem or {}).get('actions',[]):
        c=a.get('call')
        o.append(f"{c['method']} {c['path']} {json.dumps(c['body'],sort_keys=True)}" if c else f"{a['kind']} {a.get('value') or ''}".strip())
    return ' + '.join(o)
R=[]
for f in sorted(glob.glob('runs/stageB/main/k4_*/events.jsonl')+glob.glob('runs/stage4/main/k4_*/events.jsonl')+glob.glob('runs/ui/live/*/**/k4_*/events.jsonl',recursive=True)):
    E=[json.loads(l) for l in open(f)]
    name=f.split('/')[-2][:16]+(' UI' if 'ui/live' in f else ' S4' if 'stage4' in f else ' B'); case=name.split('_')[1]
    hyp={};order=[];contra=[];ins={};props=[];pred={}
    lines=[]
    for i,e in enumerate(E,1):
        d=e['data'];t=e['type']
        if t=='prediction':
            for h in d['hypotheses']:
                if h['id'] not in hyp: hyp[h['id']]=(i,d['experiment_id'],h['implies'],sig(h['remedy']),h['statement'],h.get('replaces'));order.append(h['id'])
            pred=d
        if t=='experiment':
            r=d['result'];x=r['experiment_id'];s=r['symptom_present'];st=r['hypothesis_status']
            lines.append(f"  {i} {x} {d['tool']} act=[{sig({'actions':r['actions']})[:150]}] seen={s} pred={[(p['hypothesis_id'],p['expects_symptom']) for p in pred.get('predictions',[])]} new={[h['id'] for h in pred.get('hypotheses',[])]} status={st} ERR={(r['error'] or '')[:50]}")
            if s is not None:
                for p in pred.get('predictions',[]):
                    if p['expects_symptom']!=s: contra.append((i,x,p['hypothesis_id'],p['expects_symptom'],s,sig({'actions':r['actions']})))
        if t=='proposal': props.append((i,d.get('proposal')))
        if t=='gate_feedback': lines.append(f"  {i} GATE accepted={d['feedback']['accepted']} {d['feedback']['failed']} proposal={(props[-1][1] or {}).get('verdict')} chosen={(props[-1][1] or {}).get('chosen_id')}")
        if t=='end': v=d.get('verdict')
    R.append(dict(name=name,f=f,case=case,verdict=v,truth=tv(case),hyp=hyp,contra=contra,props=props,lines=lines,n=len(E)))
if __name__=='__main__':
    for r in R:
        if len(sys.argv)>1 and sys.argv[1] not in r['name']: continue
        right=r['verdict']==r['truth']
        ch=r['props'][-1][1].get('chosen_id') if r['props'] and r['props'][-1][1] else None
        print('##',r['name'],'end',r['verdict'],'truth',r['truth'],'chosen',ch)
        for k,h in r['hyp'].items(): print('   hyp',k,'@',h[0],h[1],h[2],'|',h[3][:170],'| repl',h[5])
        for c in r['contra']: print('   CONTRA line',c[0],c[1],c[2],'expected present' if c[3] else 'expected absent','saw',c[4],'|',c[5][:90])
        if len(sys.argv)>1: print('\n'.join(r['lines']))
