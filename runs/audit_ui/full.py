import sys,time,json; sys.path.insert(0,sys.argv[1]); from live import ask,follow
from pathlib import Path
for spec in sys.argv[2:]:
    mode,_,stop=spec.partition(':'); (Path(sys.argv[1])/'mode').write_text(mode)
    st,r=ask('POST','/api/start',{'case_id':'case-wmgo','mode':'full'}); print('=====',mode,stop,st,r)
    s=follow(r['id'],float(stop) if stop else None,170); o=s['outcome'] or {}
    print(s['state'],o.get('kind'),o.get('verdict'),o.get('reason'),o.get('path'),'note',s['note'],'trace',s['trace'])
    for i in s['items'][-3:]: print('   ',i['kind'],i['status'],i['title'][:150],'=>',i['result'],[l for l in i['lines'] if l['label']=='Reason'])
    t=json.dumps(s); print('   leaks: key',any(k in t for k in('FAKEKEY','FAKEFI')),'draft','DRAFTDRAFT' in t,'home','/Users/user' in t); time.sleep(1)
