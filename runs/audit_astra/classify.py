"""Sort agent runs by how much of the chain is on record. Rule is in the comments."""
import json,sys
sys.argv=sys.argv[:1]; sys.path.insert(0,'runs/audit_astra')
from chain import R
out={'COMPLETE':[],'PART':[],'NONE':[],'NOT STARTED':[]}
for r in R:
    if not r['hyp'] and r['n']<10 and not r['lines']: out['NOT STARTED'].append(r['name']);continue
    ch=(r['props'][-1][1] or {}).get('chosen_id') if r['props'] else None
    right=r['verdict']==r['truth']!='NOT_PROVEN'
    h=r['hyp']; first=next(iter(h),None)
    # contradicted: a prediction that the run's experiment did not meet
    con=[c for c in r['contra']]
    lead=[c for c in con if c[2]==first]
    own=[c for c in con if not c[3]]                       # its own remedy failed: expected absent, saw present
    later=[k for k,v in h.items() if con and v[0]>con[0][0]]
    new=lead and ch in h and h[ch][0]>lead[0][0] and (h[ch][2],h[ch][3])!=(h[first][2],h[first][3])
    flags=dict(contradicted=len(con),lead_contradicted=len(lead),own_remedy_failed=len(own),new_hyp_after=len(later),chosen_is_new_and_different=bool(new),right_firm=right)
    k='COMPLETE' if new and right else 'PART' if con else 'NONE'
    out[k].append((r['name'],r['verdict'],r['truth'],flags))
for k,v in out.items():
    print('##',k,len(v)); [print('  ',x) for x in v]
