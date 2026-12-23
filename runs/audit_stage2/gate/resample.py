"""Builder's own trials again, all of round 1 for every world, records kept in the auditor's folder."""
import sys, time, json; sys.path[:0]=['src','scripts']
from pathlib import Path; import verify_gate as v
v.MAX_COPIES=3; f=Path('runs/audit_stage2/gate/resample_'+time.strftime('%H%M%S')); f.mkdir(); rows=[]
for k in v.WORLDS: rows+=v.run_world(k,1,f)
old={r['name']:r for r in json.load(open('runs/stage2/matrix/20261223T063621Z/summary.json'))['rows'] if r['round']==1}
print(len(rows),'unexpected',[r['name'] for r in rows if r['unexpected']],'differs from claim',[r['name'] for r in rows if (r['accepted'],sorted(r['failed']))!=(old[r['name']]['accepted'],sorted(old[r['name']]['failed']))])
