"""Account identifiers taken from commit bf2772c; prints only counts, files and commits, never a value."""
import json,subprocess as sp,collections,os
g=lambda *a:sp.run(['git',*a],capture_output=True).stdout
C='bf2772c'; base='runs/stageB/pilot1/scores/'
names=[n for n in g('ls-tree','-r','--name-only',C,base).decode().split() if n.endswith(('http.jsonl','.json'))]
F={'annotator','organization','organization_id','workspace','workspace_id','org_id','org_user_id','user_id','owner_id','created_by_id'}
ids=collections.defaultdict(set)
def w(o):
    if isinstance(o,dict):
        for k,v in o.items():
            if k in F and isinstance(v,str) and v and not v.startswith('['): ids[v].add(k)
            w(v)
    elif isinstance(o,list): [w(v) for v in o]
for n in names:
    t=g('show',f'{C}:{n}').decode()
    for d in (t.splitlines() if n.endswith('l') else [t]): w(json.loads(d))
print('distinct identifiers',len(ids),[sorted(v) for v in ids.values()])
forms={f for i in ids for f in (i,i.replace('-',''))}
hit=[]
skip=('.git','.venv','node_modules')
for r,ds,fs in os.walk('.'):
    ds[:]=[d for d in ds if d not in skip and d not in('yeni_dunyalar','heldout')]
    for f in fs:
        p=os.path.join(r,f)
        if f.startswith('.env') or not os.path.isfile(p): continue
        try:b=open(p,'rb').read().lower()
        except OSError: print('unreadable',p); continue
        if any(x.lower().encode() in b for x in forms): hit.append(p)
print('working tree files with one:',hit)
where=set()
for i in forms:
    for c in g('log','--all','--reflog','--format=%h','-S'+i).decode().split(): where.add(c)
print('commits that add or remove one:',where)
trees=[c for c in g('rev-list','--all','--reflog').decode().split() if any(sp.run(['git','grep','-qiF','-e',i,c],capture_output=True).returncode==0 for i in forms)]
print('commits whose tree holds one:',[g('log','-1','--format=%h %s',c).decode().strip() for c in trees])
