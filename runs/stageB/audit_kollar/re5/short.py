import json
from arms.common import shorten
r={"experiment_id":"e10","symptom_present":False,"hypothesis_status":{f"h{i}":"REFUTED" for i in range(1,12)},"check_responses":[{"status":200,"body":[{"id":i,"t":"x"*200,"n":{"a":[1]*9}} for i in range(300)]}],"refuted_by":{f"h{i}":f"e{i}: expected present, was absent" for i in range(1,12)}}
for lim in (20000,8000,4000,2500,1500):
    try: x=json.loads(shorten(json.dumps(r),lim))
    except Exception as e: print(lim,type(e).__name__,e); continue
    print(lim,len(x["hypothesis_status"]),str(x["refuted_by"])[:170])
