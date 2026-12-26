"""Per run: experiments, every proposal with its judgement, how it ended. Reads raw records only."""
import json,runpy,io,contextlib
b=io.StringIO()
with contextlib.redirect_stdout(b): g=runpy.run_path('runs/audit_stageB/count.py')
runs,claim,TR=g['runs'],g['claim'],g['TR']
def a(x): return x['value'] if x['kind']!='API' else x['call']['method']+' '+x['call']['path']+' '+json.dumps(x['call'].get('body'))[:150]
for x in sorted(runs,key=lambda x:(x['case'],x['r'],x['arm'],x['d'].name)):
    if x['arm']=='k1' or x['end'].get('decided_by')=='playbook': continue
    ex=[e['data'] for e in x['ev'] if e['type']=='experiment']; paid=[e for e in ex if e['result'].get('charged')]
    print('##',x['arm'],x['case'],TR[x['case']]['verdict'],'r',x['r'],x['st'],x['end']['verdict'],'| exp paid',len(paid),'free',len(ex)-len(paid),'reads',sum(e['type']=='read' for e in x['ev']),'calls',len(x['llm']),'|',x['end']['reason'][:80])
    for e in x['ev']:
        if e['type']=='proposal':
            p=e['data'].get('proposal') or {}; hs={h['id']:h for h in p.get('hypotheses',[])}; h=hs.get(p.get('chosen_id')); q=hs.get(p.get('rival_id'))
            print('  P',e['data'].get('number'),p.get('verdict') or ('MALFORMED '+str(e['data'].get('problem'))[:150]),'::',(h or {}).get('statement','')[:230]);
            for z in (h or {}).get('remedy',{}).get('actions',[]): print('       do',a(z)[:230])
        if e['type']=='gate_feedback':
            f=e['data']['feedback']; print('    ->','ACCEPTED' if f['accepted'] else 'rejected',f['failed'],'changed',f.get('changed_fields'),'| '+' / '.join(f['messages'])[:260] if not f['accepted'] else ['changed',f.get('changed_fields'),'unneeded',f.get('unneeded_fields')])
