import sys
from pathlib import Path
sys.path.insert(0,'src')
from gate import CodeGate
from runner.batch import Settings, load_arm, run_batch
from runner.__main__ import all_worlds
out=Path('/Users/user/devpost/runs/audit_stage3/k1/trial'); out.parent.mkdir(parents=True,exist_ok=True)
w=all_worlds()
run_batch({'k1':load_arm('k1')}, w, 1, Settings(out, lambda lab,rec: CodeGate(lab,rec,workers=1)))
