"""Real records of the runner (old worlds, real gate, router on): do the fields fit the scorer?"""
from pathlib import Path; import json
from scorer import protocol
R = Path("/Users/user/devpost"); old = json.loads((R/"src/scorer/truth.json").read_text())
truth = {c: {"verdict": w["verdict"], "inside_playbook": True, "remedies": [{p: {"value": ["2.4.0"]} if p == "version" else {} for p in r} for r in w["remedies"]]} for c, w in old.items()}
P = protocol.Protocol(R/"runs/stageB/k1_check2", truth, {"disputed": {}, "broken_worlds": {}, "pilot_bodies_complete": {}}, )
for a in "TUC": print(a, {c: P.outcome(a, c, 1).kind for c in truth})
print(P.interim(), P.warnings, "open", len(P.open_slots()))
