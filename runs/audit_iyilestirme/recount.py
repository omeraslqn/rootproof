"""Independent recount for docs/arastirma/iyilestirme_kanit.md. Reads raw records and truth files only; no model calls.
Run from the repository root: python3 runs/audit_iyilestirme/recount.py"""
import json, glob, os, statistics as st
from collections import Counter, defaultdict
TR = {k: v['verdict'] for k, v in json.load(open('src/scorer/truth.json')).items()}
TR.update({k: v['verdict'] for k, v in json.load(open('src/scorer/heldout_truth.json'))['worlds'].items()})
FIRM = {'SOFTWARE_BUG', 'MISCONFIGURATION', 'TWO_CAUSES'}

def rows(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
def act(a):
    if a['kind'] != 'API': return (a['kind'], a.get('name'), a.get('value'))
    c = a['call']; return ('API', c['method'], c['path'], json.dumps(c.get('body'), sort_keys=True))
def load(pattern):
    out = []
    for d in sorted(glob.glob(pattern)):
        ev = rows(d + '/events.jsonl'); s = ev[0]['data']; end = ev[-1]['data'] if ev[-1]['type'] == 'end' else {}
        P, cur = [], None
        for i, e in enumerate(ev):
            if e['type'] == 'proposal':
                p = e['data'].get('proposal'); cur = {'i': i, 'p': p, 'v': (p or {}).get('verdict'), 'fb': None}; P.append(cur)
            if e['type'] == 'gate_feedback' and cur: cur['fb'] = e['data']['feedback']
        out.append(dict(d=d, name=os.path.basename(d), arm=s['arm'], case=s['case_id'], r=s['repeat'], truth=TR[s['case_id']],
            ev=ev, end=end, by=end.get('decided_by'), status=end.get('status'), P=P, llm=rows(d + '/llm.jsonl')))
    return out
def wrong(v, t): return v in FIRM and v != t
def acts(p):
    h = {x['id']: x for x in p['hypotheses']}.get(p['chosen_id']); return [act(a) for a in h['remedy']['actions']] if h else []
def http(R): return sum(e['data'].get('http_attempts', 0) for x in R for e in x['ev'] if e['type'] == 'llm')

def defs(R):
    """Several definitions of 'first claim', to see whether the chosen one matters."""
    c = Counter()
    for x in R:
        t = x['truth']; P = x['P']; read = [p for p in P if p['v']]
        c['runs'] += 1
        c['A strict: very first proposal, unreadable = no claim'] += bool(P and wrong(P[0]['v'], t))
        c['B first readable verdict'] += bool(read and wrong(read[0]['v'], t))
        judged = [p for p in read if p['fb'] and 'FORM' not in p['fb']['failed'] and 'MEASUREMENT' not in p['fb']['failed']]
        c['C first proposal not returned for form or measurement'] += bool(judged and wrong(judged[0]['v'], t))
        firm = [p for p in read if p['v'] in FIRM]
        c['D first firm verdict, abstentions skipped'] += bool(firm and wrong(firm[0]['v'], t))
        c['E any wrong firm verdict in the run'] += any(wrong(p['v'], t) for p in read)
        c['first readable is NOT_PROVEN'] += bool(read and read[0]['v'] == 'NOT_PROVEN')
        c['first readable is firm'] += bool(read and read[0]['v'] in FIRM)
        c['no readable proposal'] += not read
        c['first proposal unreadable'] += bool(P and not P[0]['v'])
        c['first readable NOT_PROVEN although a firm answer exists'] += bool(read and read[0]['v'] == 'NOT_PROVEN' and t != 'NOT_PROVEN')
        c['WRONG FIRM VERDICT ACCEPTED'] += any(wrong(p['v'], t) and p['fb'] and p['fb']['accepted'] for p in read) or wrong(x['end'].get('verdict'), t)
        c['right firm verdict at the end'] += t != 'NOT_PROVEN' and x['end'].get('verdict') == t
    return c

def show(title, R):
    print('\n##', title)
    for k, v in defs(R).items(): print(f'  {v:3d}  {k}')

M = load('runs/stageB/main/k*_*')
print('# main test'); 
for a in ('k1', 'k4', 'k3b'):
    R = [x for x in M if x['arm'] == a]
    print(a, 'folders', len(R), 'status', dict(Counter(x['status'] for x in R)), 'decided_by', dict(Counter(str(x['by']) for x in R)),
          'playbook cases', dict(Counter(x['case'] for x in R if x['by'] == 'playbook')))
for a in ('k4', 'k3b'):
    broken = [x for x in M if x['arm'] == a and x['status'] != 'completed']
    R = [x for x in M if x['arm'] == a and x['by'] != 'playbook' and x['status'] == 'completed']
    show(f'main {a}, finished runs where the model stage ran: {len(R)}', R)
    print('  not finished:', [(x['name'][:16], x['status'], [p['v'] for p in x['P']]) for x in broken])
    print('  wrong first readable, per case:', dict(Counter(x['case'] + '/' + x['truth'] for x in R if (q := [p for p in x['P'] if p['v']]) and wrong(q[0]['v'], x['truth']))))
    for x in R:
        print('   ', x['case'], 'r%d' % x['r'], 'truth', x['truth'], '| end', x['end'].get('verdict'), '|',
              ' ; '.join(f"{p['v'] or 'UNREADABLE'} -> {'accepted' if p['fb'] and p['fb']['accepted'] else ','.join(p['fb']['failed']) if p['fb'] else 'none'}" for p in x['P']))
    n = [sum(e['data'].get('http_attempts', 0) for e in x['ev'] if e['type'] == 'llm') for x in R]
    ll = [len(x['llm']) for x in R]
    print('  llm.jsonl rows per run: mean %.2f min %d max %d total %d (with unfinished %d)' % (st.mean(ll), min(ll), max(ll), sum(ll), sum(ll) + sum(len(x['llm']) for x in broken)))
    print('  http_attempts in events: total', sum(n))
    tok = [sum(e['data']['tokens']['total'] for e in x['ev'] if e['type'] == 'llm') for x in R]
    print('  tokens mean %.0f' % st.mean(tok), 'experiments', sum(e['type'] == 'experiment' for x in R for e in x['ev']),
          'charged', sum(e['type'] == 'experiment' and bool(e['data']['result'].get('charged')) for x in R for e in x['ev']))

print('\n# accepted firm verdicts of k4: did the exact remedy remove the symptom in its own experiment before the proposal?')
for x in M:
    if x['arm'] != 'k4' or x['by'] == 'playbook': continue
    for p in x['P']:
        if p['v'] in FIRM and p['fb'] and p['fb']['accepted']:
            want = sorted(acts(p['p'])); same = []; near = []
            for e in x['ev'][:p['i']]:
                if e['type'] != 'experiment': continue
                r = e['data']['result']; got = sorted(act(a) for a in r['actions'])
                if got == want: same.append(r['symptom_present'])
                elif [g[:3] for g in got] == [w[:3] for w in want]: near.append(r['symptom_present'])
            print(' ', x['name'][:15], p['v'], 'right' if p['v'] == x['truth'] else 'WRONG', '| same remedy, symptom_present:', same, '| same address, other body:', near)

print('\n# worlds with NOT_PROVEN: update alone tried by k4 before the first readable claim')
for x in M:
    if x['arm'] == 'k4' and x['truth'] == 'NOT_PROVEN':
        q = [p for p in x['P'] if p['v']][0]
        res = [e['data']['result']['symptom_present'] for e in x['ev'][:q['i']] if e['type'] == 'experiment' and [act(a) for a in e['data']['result']['actions']] == [('VERSION', None, '2.4.0')]]
        print(' ', x['name'][:15], 'symptom after update:', res, '| ever proposed the update:', any(p['p'] and ('VERSION', None, '2.4.0') in acts(p['p']) and p['v'] in FIRM for p in x['P']))
print('\n# what k3b proposed first in those worlds')
for x in M:
    if x['arm'] == 'k3b' and x['truth'] == 'NOT_PROVEN':
        q = [p for p in x['P'] if p['v']][0]; print(' ', x['name'][:16], q['v'], acts(q['p']))
print('\n# jfwk r3 of k4: experiments with a symptom gone, and the first readable proposal')
x = [x for x in M if x['arm'] == 'k4' and x['case'] == 'case-jfwk' and x['r'] == 3][0]
for i, e in enumerate(x['ev'], 1):
    if e['type'] == 'experiment' and e['data']['result']['symptom_present'] is False: print('  line', i, 'symptom gone,', len(e['data']['result']['actions']), 'action(s)')
    if e['type'] == 'proposal': print('  line', i, 'proposal', (e['data'].get('proposal') or {}).get('verdict') or 'UNREADABLE')

O = load('runs/stage4/main/k3_*') + load('runs/stage4/main/k4_*')
print('\n# old five cases')
for a in ('k3', 'k4'):
    R = [x for x in O if x['arm'] == a]; show(f'stage 4 {a}', R); print('  requests', sum(len(x['llm']) for x in R), 'events http', http(R))
Q = [(n, x) for n in (1, 2, 3) for x in load(f'runs/stageB/pilot{n}/batch/k*_*')]
for a in ('k3b', 'k4'):
    R = [x for n, x in Q if x['arm'] == a]; show(f'pilots 1-3 {a}', R)
    print('  per pilot (first readable wrong):', {n: defs([x for m, x in Q if m == n and x['arm'] == a])['B first readable verdict'] for n in (1, 2, 3)}, 'requests', sum(len(x['llm']) for x in R))
