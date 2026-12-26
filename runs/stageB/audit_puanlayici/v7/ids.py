"""Account identifiers taken from commit bf2772c; prints only counts, files and commits, never a value."""
import json,re,subprocess as sp,collections,os
g=lambda *a:sp.run(['git',*a],capture_output=True).stdout
C='bf2772c'; base='runs/stageB/pilot1/scores/'
names=[n for n in g('ls-tree','-r','--name-only',C,base).decode().split() if n.endswith(('http.jsonl','.json'))]
F={'project','project_id','queue_id','queue_item','annotator','organization','organization_id','workspace','workspace_id','org_id','org_user_id','user_id','owner_id','created_by_id'}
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
print('distinct identifiers',len(ids),collections.Counter(tuple(sorted(v)) for v in ids.values()))
forms={f for i in ids for f in (i,i.replace('-',''))}
hit=[]
LOW=re.compile(b'|'.join(re.escape(f.lower().encode()) for f in sorted(forms)))
skip=('.git','.venv','node_modules')
for r,ds,fs in os.walk('.'):
    ds[:]=[d for d in ds if d not in skip and d not in('yeni_dunyalar','heldout')]
    for f in fs:
        p=os.path.join(r,f)
        if f.startswith('.env') or not os.path.isfile(p): continue
        try:b=open(p,'rb').read().lower()
        except OSError: print('unreadable',p); continue
        if LOW.search(b): hit.append(p)
print('working tree files with one:',hit)
# every blob of the object store once, with its paths and the commits that hold it
low=re.compile(b'|'.join(re.escape(f.lower().encode()) for f in sorted(forms)))
kind={f.lower():'/'.join(sorted(ids[i])) for i in ids for f in (i,i.replace('-',''))}
objs=[l.split() for l in g('cat-file','--batch-all-objects','--batch-check').decode().splitlines()]
blobs=[o[0] for o in objs if o[1]=='blob']; bad={}
for n in range(0,len(blobs),200):
    out=sp.run(['git','cat-file','--batch'],input='\n'.join(blobs[n:n+200]).encode(),capture_output=True).stdout; at=0
    while at<len(out):
        e=out.index(b'\n',at); h,_,size=out[at:e].split(); body=out[e+1:e+1+int(size)]; at=e+2+int(size)
        m={kind[x.decode()] for x in low.findall(body.lower())}
        if m: bad[h.decode()]=m
print('blobs',len(blobs),'blobs with one',len(bad))
seen=set()
for c in g('rev-list','--all','--reflog').decode().split():
    r=collections.Counter()
    for l in g('ls-tree','-r',c).decode().splitlines():
        meta,p=l.split('\t',1); h=meta.split()[2]
        if h in bad:
            seen.add(h)
            r[(re.sub(r'/(k3b|k4)_case[^/]*','/RUN',p),','.join(sorted(bad[h])))]+=1
    if r: print(c[:7],dict(r))
print('blobs in no commit:',len(set(bad)-seen))
# any account-like field with a UUID value left anywhere under runs/ or docs/, whatever the value
import re,glob
U=r'[0-9a-f]{8}(?:-?[0-9a-f]{4}){3}-?[0-9a-f]{12}'
rx=re.compile(r'\\*"(\w*(?:project|organi[sz]ation|org|workspace|annotator|user|owner|member|account|queue|created_by|tenant)(?:_?\w*)?)\\*":\s*\\*"'+U,re.I)
left=collections.Counter()
for r,ds,fs in os.walk('.'):
    ds[:]=[d for d in ds if d not in skip and d not in('yeni_dunyalar','heldout','vendor')]
    for f in fs:
        if f.startswith('.env'): continue
        p=os.path.join(r,f)
        for m in rx.finditer(open(p,encoding='utf-8',errors='ignore').read()): left[(p if len(p)<70 else p[:35]+'...'+os.path.basename(p)[-40:],m.group(1))]+=1
print('account-like UUID fields left:',dict(left))
