"""Write what each arm is told in all five worlds, for reading by eye."""
import sys, json
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap3
from core import to_json
from toolbox import *; from toolbox.leakscan import scan, notes
from runner.__main__ import all_worlds
for i,w in all_worlds().items():
    with SeededLab(w) as lab:
        a=build_case(lab); b=build_case(lab)
        json.dump(to_json(a),open(f"{R}/runs/audit_stage3/tools/{i}.json","w"),indent=1,ensure_ascii=False,sort_keys=True)
        print(i,"repeatable",to_json(a)==to_json(b),"scan",scan(a,case=a,docs=notes()),"chars",len(json.dumps(to_json(a))))
