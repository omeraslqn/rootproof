"""Read-only: which fields hold a time-like text, "not set" or "<absent>" in the records under one folder."""
import json,re,sys,os,collections,time
T0=time.time()
S=re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)')
C=collections.Counter; root=sys.argv[1]
times,absent,notset=C(),C(),C(); n=C(); free=C(); texts=collections.defaultdict(set); ex=[]
FREE={'title','description','name','identifier','username','comment','filter','s','email','hex_color'}
def last(k): return re.sub(r'\[-?\d+\]','',k).split('.')[-1]
def walk(o,key,where,f):
    if isinstance(o,dict):
        for k,v in o.items(): walk(v,k,where,f)
    elif isinstance(o,list):
        for v in o: walk(v,key,where,f)
    elif isinstance(o,str):
        k=last(key)
        if k in FREE: free[where]+=1; texts[k].add(o[:80])
        if S.fullmatch(o):
            times[where,k]+=1
            if k in FREE: ex.append((f,where,key,o))
        if o=='<absent>': absent[where,key if where!='gate_dump' else k]+=1; (ex.append((f,where,key,o)) if where in('gate_dump','raw','case') else 0)
        if o=='not set': notset[where,k]+=1; (ex.append((f,where,key,o)) if k in FREE else 0)
for d,_,fs in os.walk(root):
    for x in fs:
        p=os.path.join(d,x)
        if not x.endswith('.jsonl') or x in('llm.jsonl','spans.jsonl','events.jsonl','trace_checks.jsonl','http.jsonl'): continue
        kind='gate' if x=='gate.jsonl' else 'raw' if x=='raw.jsonl' else 'other'
        n[kind+' files']+=1; dumps=set(); refs=set(); copies=0; results=0
        for l in open(p,errors='replace'):
            try: e=json.loads(l)
            except Exception: n['bad lines']+=1; continue
            if not isinstance(e,dict): continue
            t=e.get('type'); D=e.get('data',e)
            if t=='gate_dump':
                dumps.add(D['dump']); n['dumps']+=1; walk(D['values'],'','gate_dump',p)
            elif t=='gate_copy':
                copies+=1
                refs|=set(re.findall(r'"([0-9a-f]{16})"',l)); walk(D,'','gate_copy',p)
            elif t=='gate_result': results+=1; walk(D,'','gate_result',p)
            elif t=='gate_start': walk(D,'','proposal',p)
            else: walk(D,'',kind,p)
        if kind=='gate':
            n['gate copies']+=copies; n['gate results']+=results
            if copies and not dumps: n['gate files with copies but no dump']+=1
            if refs-dumps: n['dump refs not found']+=len(refs-dumps)
print('##',root,dict(n),round(time.time()-T0,1),'s')
print(' free-text values read',dict(free))
print(' time-like, by field',dict(sorted((f'{a}:{b}',c) for (a,b),c in times.items())))
print(' "not set"',{f'{a}:{b}':c for (a,b),c in notset.items()})
print(' "<absent>"',{f'{a}:{b}':c for (a,b),c in list(absent.items())[:15]})
print(' FREE TEXT HITS',len(ex),ex[:8])
print(' distinct texts',{k:len(v) for k,v in texts.items()}, 'containing a time inside:',[(k,t) for k,v in texts.items() for t in v if S.search(t) and not S.fullmatch(t)][:12],'containing absent:',[(k,t) for k,v in texts.items() for t in v if 'absent' in t and k!='description'][:6])
