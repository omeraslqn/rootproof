import sys, time, json; sys.path[:0]=['src','scripts']
from pathlib import Path; import verify_gate as v
v.MAX_COPIES=3; f=Path('runs/audit_stage2/gate/resample3_'+time.strftime('%H%M%S')); f.mkdir(); rows=[]
for k in ('W5','W2','W3','W1','W4'): rows+=v.run_world(k,2,f)
old={r['name']:r for r in json.load(open('runs/stage2/matrix/20261223T151649Z/summary.json'))['rows']}
print(len(rows),'unexpected',[r['name'] for r in rows if r['unexpected']],'differs',[r['name'] for r in rows if (r['accepted'],sorted(r['failed']))!=(old[r['name']]['accepted'],sorted(old[r['name']]['failed']))])
