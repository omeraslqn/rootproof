"""Does the app accept a column id that the view does not have, and what would the reply say?"""
import re
from runner.__main__ import heldout_worlds
from runner.reply import Names,_column
from toolbox import prepare
lab,case=prepare(heldout_worlds()['case-ysoa'])
try:
    n=Names(case.state); print({k:v for k,v in n.titles.items() if k[0]=='column'})
    path=next(p for p in case.state if re.search(r'/projects/2/views$',p)); v=next(x for x in case.state[path] if x['id']==8)
    for bad in (9999,1):
        with lab.fresh_copy() as c:
            r=c.request('POST','/projects/2/views/8',{**v,'default_bucket_id':bad}); print(bad,'HTTP',r.status,(r.body or {}).get('default_bucket_id'),'| reply says:',_column(n,'default_bucket_id',bad))
finally: lab.close()
