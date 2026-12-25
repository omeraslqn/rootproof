"""Compares my cells with the maker's three rounds, by option name."""
import json,glob,re
from pathlib import Path
H=Path(__file__).parent; R=H.parents[1]; mine={}
for f in sorted(glob.glob(str(H/"08*Z_*_[123].jsonl"))):
    m=re.search(r"Z_(T|D|I|K|N3|E|H)_(\d)\.jsonl",f)
    if not m: continue
    for l in open(f):
        d=json.loads(l)
        if "option" in d and "error" not in d: mine.setdefault((m[1],d["option"]),[]).append((d["B"],d["A"],d["K"],d["S"]))
print("cells",len(mine),"unstable",[k for k,v in mine.items() if len(set(v))>1])
for d in ("20261225T081417Z","20261225T081701Z","20261225T081954Z"):
    s=json.loads((R/d/"summary.json").read_text())
    for w,o in s.items():
        same=miss=0; diff=[]
        for n,rs in o.items():
            m=mine.get((w,n)); t=[(r.get("symptom"),r.get("goal"),r.get("rule"),r.get("healthy")) for r in rs]
            if not m: miss+=1
            elif set(m)==set(t): same+=1
            else: diff.append((n,set(m),set(t)))
        print(d,w,"same",same,"not in mine",miss,"different",diff)
