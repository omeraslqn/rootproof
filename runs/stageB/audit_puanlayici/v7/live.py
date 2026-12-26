"""GET only: reads the scores of the ten traces from the server now. Keys stay in the process."""
import sys,json,re,glob,importlib.util,requests
from pathlib import Path
from dotenv import dotenv_values
R=Path('/Users/user/devpost'); sys.path.insert(0,str(R/'src'))
from llm.tracing import trace_target
S=R/'runs/stageB/pilot1/scores'
env={k:v for k,v in dotenv_values(R/'.env').items() if v}; T=trace_target(env)
print('target',T.name)
lab={v:k for k,v in json.load(open(S/'labels.json')).items()}
s=requests.Session(); s.trust_env=False; n=bad=extra=0
for name,r in json.load(open(S/'scores.json'))['runs'].items():
    a=s.get(T.api_url+'/model-hub/scores/for-source/',params={'source_type':'trace','source_id':r['trace_id']},headers=T.headers,timeout=30,allow_redirects=False)
    if a.status_code!=200: print(name[:14],'HTTP',a.status_code); bad+=5; continue
    got=[(lab.get(x['label_id']),x['value'],x['score_source']) for x in a.json()['result']]
    extra+=len(got)-5
    for l,v in r['scores'].items():
        n+=1; bad+=got.count((l,{'selected':[v['value']]},'api'))!=1
print('values on server',n,'differences',bad,'extra scores',extra)
secret=[v for k,v in env.items() if re.search('KEY|SECRET|TOKEN',k) and len(v)>7]
files=[Path(f) for d in ('runs/stageB/pilot1','docs','scripts') for f in glob.glob(str(R/d/'**/*'),recursive=True) if Path(f).is_file() and 'yeni_dunyalar' not in f]
print('secrets checked',len(secret),'files',len(files),'files holding one',sum(any(k.encode() in f.read_bytes() for k in secret) for f in files))
