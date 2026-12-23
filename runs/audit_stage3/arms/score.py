import sys; from pathlib import Path
S=Path(sys.argv[1]); sys.path[:0]=[str(S/'src')]
from scorer.score import Score
for b in('main','faults','cap','claims'):
    p=Path(__file__).parent/'chain'/b
    if not p.exists(): continue
    s=Score(p,repeats=4,arms=['k2','k3','k4'])
    print('==',b,'warnings',s.warnings[:3])
    for a in('k2','k3','k4'):
        print(a,[(n.name,n.value,n.of) for n in s.arm_numbers(a) if any(w in n.name for w in('wrong','cap','right verdict','failed or'))])
        if b!='main':
            for r in s.all_runs(a): print('   ',r.slot,r.status,[(c.verdict,c.accepted,c.failed) for c in r.claims])
