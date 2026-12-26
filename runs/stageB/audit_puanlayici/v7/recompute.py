"""Own recount of the 50 values; imports nothing of the project."""
import json, re, glob, os, uuid
P='runs/stageB/pilot1/'; S=P+'scores/'
truth=json.load(open('src/scorer/truth.json'))
L=lambda f:[json.loads(x) for x in open(f) if x.strip()]
DEF={'SOFTWARE_BUG','MISCONFIGURATION','TWO_CAUSES'}
def comp(a):
    if a['kind']=='VERSION': return 'version'
    if a['kind']=='API': return 'api:'+re.sub(r'/\d+(?=/|$)','/{id}',a['call']['path'].split('?')[0])
    return a['kind'].lower()+':'+str(a['name'])
def ok(case,acts):
    w=truth[case]
    if {comp(a) for a in acts} not in [set(r) for r in w['remedies']]: return False
    last={comp(a):a['call']['body'] or {} for a in acts if a.get('call')}
    return all(last[c].get(k) in v for c,f in w.get('must_set',{}).items() if c in last for k,v in f.items())
def one(d):
    case=re.search(r'case-\w{4}',d).group(); ev=L(d+'/events.jsonl')
    end=ev[-1]['data']; assert ev[-1]['type']=='end'; start=ev[0]['data']
    props=[]; bad=0; reached=None; cur=None
    for e in ev:
        if e['type']=='proposal':
            cur=e['data']; props.append(cur)
            bad+= 'malformed' in cur or 'proposal' not in cur
        if e['type']=='gate_feedback':
            f=e['data']['feedback']
            if 'FORM' in f['failed'] and 'proposal' in cur: bad+=1
            if f['accepted']: reached=cur['proposal']
    acts=None
    if reached: acts=next((h['remedy']['actions'] for h in reached['hypotheses'] if h['id']==reached['chosen_id']),None)
    v=end['verdict']; T=truth[case]['verdict']
    right=v==T and (v not in DEF or (acts is not None and ok(case,acts)))
    wrong=reached is not None and reached['verdict'] in DEF and reached['verdict']!=T
    # own check, last one put to use
    use=[];ask=None
    for e in ev:
        if e['type']=='prediction': ask=e['data'].get('check')
        if e['type']=='experiment' and e['data']['result']['symptom_present'] is not None and ask:
            r=e['data']['result']; use.append((json.dumps(ask,sort_keys=True),r['actions'],r['symptom_present']))
    own='not measured'; allchecks={}
    for c,a,p in use: allchecks.setdefault(c,[]).append(('before' if not a else 'accepted' if ok(case,a) else 'other',p))
    if use:
        t=allchecks[use[-1][0]]
        b=[p for k,p in t if k=='before']; f=[p for k,p in t if k=='accepted']
        own='no' if (False in b or True in f) else 'yes' if b and f else 'not measured'
    log=L(d+'/llm.jsonl'); tc=L(d+'/trace_checks.jsonl')
    files=all(os.path.isfile(d+'/'+n) for n in 'events.jsonl gate.jsonl raw.jsonl llm.jsonl spans.jsonl result.json replay.json trace_checks.jsonl'.split())
    base=(end['status']=='completed' and files and end['seed_sha256_after']==start['seed_sha256'] and not end['leaks']
          and any(c['confirmed'] and not c.get('missing_spans') for c in tc))
    ec='yes' if base and len(log)==end['llm']['http_requests'] else 'no'
    y=lambda b:'yes' if b else 'no'
    tid={c['trace_id'] for c in tc if c['confirmed']}
    info=dict(log=len(log),model=end['llm']['model_calls'],http=end['llm']['http_requests'],
              llm_events=sum(e['type']=='llm' for e in ev),checks=list(allchecks.values()))
    return {'verdict_right':y(right),'no_wrong_verdict_sent':y(not wrong),
      'proposal_form_valid':'not measured' if not props else y(not bad),
      'own_check_notices_fix':own,'evidence_complete':ec},tid,info
labels={v:k.removeprefix('rootproof_') for k,v in json.load(open(S+'labels.json')).items()}
sc=json.load(open(S+'scores.json'))['runs']; http=L(S+'http.jsonl')
bulk={}
for h in http:
    if h['path'].endswith('/bulk/') and h['http']==200:
        bulk[h['body']['source_id']]={labels[s['label_id']]:s['value']['selected'] for s in h['body']['scores']}
n=bad=0
for d in sorted(glob.glob(P+'batch/k*')):
    m,tid,info=one(d); name=os.path.basename(d); (t,)=tid; t=str(uuid.UUID(t))
    assert sc[name]['trace_id']==t
    rb=json.load(open(S+'read_back/'+name+'.json'))['result']
    rb={labels[s['label_id']]:(s['value']['selected'],s['score_source']) for s in rb if s['label_id'] in labels}
    tr=json.dumps(json.load(open(S+'traces/'+name+'.json'))); assert t in tr or t.replace('-','') in tr
    for k,v in m.items():
        n+=1; same=v==sc[name]['scores']['rootproof_'+k]['value'] and bulk[t][k]==[v] and rb[k]==([v],'api')
        bad+=not same
        if not same: print('DIFF',name,k,v,sc[name]['scores']['rootproof_'+k]['value'],bulk[t][k],rb.get(k))
    print(name[:14],*m.values(),info)
print('values',n,'differences',bad)
