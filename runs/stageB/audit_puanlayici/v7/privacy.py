"""Counts only; never prints a matched value."""
import re,glob,json,os,getpass,socket,collections
R='runs/stageB/pilot1/scores/'
full=[w for w in re.split(r'\W+',os.popen('git log -1 --format=%an').read()) if len(w)>3]
pats={'email':r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+','login name':re.escape(getpass.getuser()),
 'home path':r'/Users/[^/"\s]+','host name':re.escape(socket.gethostname().split('.')[0]),
 'git name part':'|'.join(map(re.escape,full)) or 'ZZZ',
 'google key':r'AIza[\w-]{20,}','bearer/jwt':r'eyJ[\w-]{10,}\.|Bearer [\w.-]{10,}','sk/fi key':r'\b(?:sk|fi|tk)[-_][A-Za-z0-9]{16,}',
 'hex32+ near key':r'(?i)(?:api|secret)[-_ ]?key"?\s*[:=]\s*\\?"[^"\\]{12,}'}
files=[f for f in glob.glob(R+'**/*',recursive=True) if os.path.isfile(f)]
for n,p in pats.items():
    c=collections.Counter()
    for f in files:
        k=len(re.findall(p,open(f,encoding='utf-8').read(),0 if n!='git name part' else re.I))
        if k: c[f[len(R):].split('/')[0]]+=k
    print(n,dict(c))
keys=collections.Counter()
def walk(o,src):
    if isinstance(o,dict):
        for k,v in o.items():
            if re.search(r'user|email|organi|workspace|annotator|created_by|owner|host|machine|ip$|name$',k,re.I) and v not in (None,'',[],{}):
                keys[(src,k,'[PERSONAL]' if v=='[PERSONAL]' else type(v).__name__)]+=1
            walk(v,src)
    elif isinstance(o,list): [walk(v,src) for v in o]
for f in files:
    s=f[len(R):].split('/')[0]
    if f.endswith('.jsonl'): [walk(json.loads(l),s) for l in open(f)]
    elif f.endswith('.json'): walk(json.load(open(f)),s)
for k,v in sorted(keys.items()): print(k,v)
