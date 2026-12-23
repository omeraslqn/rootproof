"""Which of the reads used in missing.py really answer 200, and do they show the extra data?"""
import sys; sys.path[:0]=['src','scripts','runs/audit_stage2/gate']
import re
src=open('runs/audit_stage2/gate/missing.py').read().split("with SeededLab(WORLDS['W5'])")[0]; exec(src)
with SeededLab(WORLDS['W5']) as lab:
    p=lab.refs['project']
    with lab.fresh_copy() as c:
        t=c.request('GET','/projects/%d/tasks'%p).body[0]['id']; b=everything(c); prepare(c,p,t); a=everything(c)
        print('extra data visible in:',sorted({k.split(' ')[0] for k in diff(b,a)}))
        for q in ('/teams','/notifications','/labels','/tokens','/user/settings/avatar','/projects/%d/shares'%p,'/projects/%d/webhooks'%p,'/projects/%d/users'%p,'/projects/%d/teams'%p,'/tasks/%d/attachments'%t,'/tasks/%d/reactions'%t): print(q,c.request('GET',q).status)
        print('subscription shown', c.request('GET','/projects/%d'%p).body.get('subscription') is not None)
