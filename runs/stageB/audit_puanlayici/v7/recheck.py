"""Own counterexamples for the fixes; no network."""
import sys,json,tempfile,contextlib,io,re
from pathlib import Path
R=Path('/Users/user/devpost'); sys.path[:0]=[str(R/'src'),str(R/'tests')]
import test_push_scores as t
ps=t.ps; T=Path(tempfile.mkdtemp())
frozen=json.load(open(R/'runs/stageB/pilot2/scores/definitions.json')); d=ps.definitions()
print('committed definition equals the code now:',{k:frozen[k]==d[k] for k in d})
good=(t.proposal(t.BUG,t.UPGRADE),True)
for n,(kw,want) in enumerate([(dict(claims=[good],late=2),'yes'),(dict(claims=[(None,False),good],late=1),'no'),(dict(late=1),'not measured'),(dict(claims=[(None,False)]),'no')]):
    t.run(T/f'p{n}',**kw); print('form_valid',kw.get('late',0),t.values(T/f'p{n}')[2],'expected',want)
f=t.run(T/'log',requests=3); print('requests 3, model calls 1, 3 lines:',t.values(T/'log')[4])
(f/'llm.jsonl').write_text('{}\n'); print('failed attempts missing from the log:',t.values(T/'log')[4])
# the frozen hash: every project file the measures load
import runner.batch, core.record
used={str(Path(m.__file__).relative_to(R/'src')) for m in list(sys.modules.values()) if getattr(m,'__file__',None) and str(m.__file__).startswith(str(R/'src'))}
print('project modules loaded, not in USES:',sorted(used-set(ps.USES)))
h=ps.definitions(); ps.on_the_list=lambda *a:1; print('(monkeypatch of a name is not a file change)',h==ps.definitions())
# scores v1/v2 equal
a=json.load(open(R/'runs/stageB/pilot1/scores/scores.json'))['runs']; b=json.load(open(R/'runs/stageB/pilot1/scores_v2/scores.json'))['runs']
print('v2 values equal to v1:',sum(a[r]['scores'][k]['value']==b[r]['scores'][k+'_v2']['value'] for r in a for k in a[r]['scores']))
def go(*x):
    e=io.StringIO()
    with contextlib.redirect_stderr(e),contextlib.redirect_stdout(io.StringIO()): c=ps.main([str(i) for i in x])
    return c,e.getvalue()[:90]
ps.dotenv_values=lambda p:dict(t.KEYS,FI_BASE_URL='http://127.0.0.1:9',FI_TRACES_URL='http://127.0.0.1:9')
print('define again on the pilot2 folder:',go('define',T/'p0','--out',R/'runs/stageB/pilot2/scores'))
# masking
I='0d9c1f8e-1111-4222-8333-444455556666'; J=I.replace('4444','7777'); 
for name,v in {'uuid':{'organization':I,'x':'u/'+I.replace('-','')},'upper case':{'organization':I.upper()},'inside a text elsewhere':{'annotator':I,'notes':f'see {I}'},'nested object':{'organization':{'id':I}},'other name (created_by, member)':{'created_by':I,'member':J},'list':{'workspace':[I]},'as key':{'project':I,'m':{I:1}}}.items():
    s=json.dumps(ps.clean(v)); print('mask',name,'LEFT' if re.search('0d9c1f8e|33337777|8333-7777',s,re.I) else 'gone')
print('trace id kept:',ps.clean({'project':I,'trace':J})['trace']==J)
