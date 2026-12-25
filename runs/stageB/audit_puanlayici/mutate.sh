# Break one rule at a time in a temporary copy of src; do my checks and the builder's tests notice?
R=/Users/user/devpost; A=$R/runs/stageB/audit_puanlayici; export PYTHONDONTWRITEBYTECODE=1
m() { T=$(mktemp -d); cp -R $R/src $R/tests $R/pyproject.toml $T/; F=$T/src/scorer/protocol.py
  $R/.venv/bin/python - "$F" "$1" "$2" <<'P'
import sys; f,a,b=sys.argv[1:]; s=open(f).read(); assert a in s, a; open(f,"w").write(s.replace(a,b,1))
P
  x=$(cd $A && PYTHONPATH=$T/src $R/.venv/bin/python fuzz.py 0 60 2>&1 | tail -1 | cut -c1-45)
  e=$(cd $A && PYTHONPATH=$T/src $R/.venv/bin/python edges.py 2>&1 | grep -c '^DIFF')
  p=$(cd $T && PYTHONPATH=$T/src $R/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_scorer_protocol.py 2>&1 | tail -1)
  echo "[$1] -> [$2] | fuzz: $x | edges DIFF: $e (3 without a mutation) | builder: $p"; rm -rf $T; }
m 'Lead(runs=8' 'Lead(runs=7'; m 'worlds=3, other' 'worlds=2, other'; m 'Lead(runs=4' 'Lead(runs=5'; m 'WORLD_LEAD = 2' 'WORLD_LEAD = 1'
m 'worlds=2, never_behind=True' 'worlds=2'; m 'worlds=3, other_cause=True' 'worlds=3'; m 'all(n.status == MET for n in counts)' 'counts[0].status == MET'
m 'return WRONG if ruling and not ruling["valid"] else DISPUTED' 'return DISPUTED'; m 'cases = self._cases(True, without)' 'cases = [c for c in self.truth if c not in without]'
