import json,sys,re
sys.path.insert(0,'/Users/user/devpost/src')
from core.leaks import find_leaks
for A,B in(('limit_a','limit_b'),('date_a','date_b')):
    a,b=[json.load(open(f'visible_{x}.json')) for x in(A,B)]; print('####',A,B)
    for k in a:
        if k in('state','open_page_responses'): continue
        print(k,'SAME' if a[k]==b[k] else f'DIFF\n   {a[k]}\n   {b[k]}')
    print('open page responses equal',a['open_page_responses']==b['open_page_responses'])
    sa,sb=a['state'],b['state']; print('one side only',sorted(set(sa)^set(sb))); o=[]
    def d(p,x,y):
        if type(x)!=type(y): o.append((p,str(x)[:60],str(y)[:60]))
        elif isinstance(x,dict):
            for k in sorted(set(x)|set(y)): d(p+'.'+k,x.get(k),y.get(k))
        elif isinstance(x,list) and len(x)==len(y):
            for i,(u,v) in enumerate(zip(x,y)): d(p+f'[{i}]',u,v)
        elif x!=y: o.append((p,str(x)[:90],str(y)[:90]))
    for k in sorted(set(sa)&set(sb)): d(k,sa[k],sb[k])
    o=[z for z in o if not re.search('created|updated|done_at',z[0])]
    print('leaf differences',len(o)); [print('  ',z) for z in o[:28]]
    for n,x in((A,a),(B,b)):
        for c in x['open_page_responses'][0]: print('  ',n,c['title'],c.get('limit'),c.get('count'),[t['title'] for t in c.get('tasks') or []]) 
for n in('limit_a','limit_b','index','date_a','date_b'):
    print(n,'scan',find_leaks(open(f'visible_{n}.json').read(),case_text=True)[:8])
