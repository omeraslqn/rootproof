"""Where the words of a measure and its code part."""
import sys,json,tempfile
from pathlib import Path
R=Path('/Users/user/devpost'); sys.path[:0]=[str(R/'src'),str(R/'tests')]
import test_push_scores as t
from core.record import to_json
from core.types import Action
T=Path(tempfile.mkdtemp())
def add(folder,extra):
    f=folder/'events.jsonl'; L=f.read_text().splitlines(); end=L.pop()
    seq=json.loads(end)['seq']
    for e in extra: L.append(json.dumps({'seq':seq,'ts':json.loads(end)['ts'],**e})); seq+=1
    e=json.loads(end); e['seq']=seq; f.write_text('\n'.join([*L,json.dumps(e)])+'\n')
f=t.run(T/'a',claims=[(t.proposal(t.BUG,t.UPGRADE),True)])
print('one well-formed proposal      form_valid =',t.values(T/'a')[2])
add(f,[{'type':'refused','data':{'tool':'propose_verdict','claimed_verdict':'SOFTWARE_BUG'}}])
print('+ a late proposal, form fine  form_valid =',t.values(T/'a')[2])
mv=lambda task:Action.api('POST','/projects/3/views/12/buckets/10/tasks',{'task_id':task})
t.run(T/'b','case-hzmo',experiments=[(t.CHECK,(),True),(t.CHECK,(mv(999),),True)])
print('hzmo: some other task moved, symptom rightly stays  own_check =',t.values(T/'b')[3])
