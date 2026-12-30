#!/bin/zsh
# The whole test suite in three parallel parts, without Gemini and Future AGI:
# empty environment, .env unreadable, no network but localhost (full_offline.sb).
# Part a opens up to 4 copies at once and b up to 2, so b follows a; c opens none.
# In the run 20261225T200101Z a and b still ran together: 5 copies at the peak.
cd "${0:A:h}/../../.."
here=runs/stageB/tests; stamp=$(date -u +%Y%m%dT%H%M%SZ)
a=(gate_worlds heldout_worlds index_date_worlds project_order reply requests toolbox runner)
b=(failed_measurements issue_draft limit_worlds trap ui ui_export ui_portable vikunja_env)
c=(arm_k1 arms_llm core evidence gate llm make_public push_scores recount scorer scorer_protocol setup_judge)
diff <(print -l $a $b $c | sort) <(ls tests/test_*.py | sed 's|tests/test_||;s|\.py||' | sort) || { echo "a test file is in no part"; exit 1; }
part() {
  local log=$here/full_$1_$stamp.txt
  { git rev-parse HEAD; git status --short src tests; } > $log
  sandbox-exec -D ENV_FILE=$PWD/.env -f $here/full_offline.sb env -i PATH=$PATH HOME=$HOME TMPDIR=$TMPDIR LANG=en_US.UTF-8 \
    PYTHONPATH=src:tests .venv/bin/python -m pytest -v -ra --durations=5 tests/test_${^@[2,-1]}.py >> $log 2>&1
  local rc=$?
  echo "$1 exit $rc: $(tail -1 $log)" | tee -a $here/full_summary_$stamp.txt
  return $rc
}
# Every second: Vikunja servers below this script, and servers of anyone else.
.venv/bin/python - $$ $here/full_peak_$stamp.txt <<'P' &
import subprocess, sys, time
root, out, peak = int(sys.argv[1]), sys.argv[2], (0, 0)
while True:
    rows = [l.split(None, 2) for l in subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,command="],
            text=True, capture_output=True).stdout.splitlines()]
    parent = {int(p): int(q) for p, q, _ in rows}
    mine = other = 0
    for p, _, command in rows:
        if "vikunja-v" in command.split()[0] and command.split()[-1] == "web":
            p = int(p)
            while p > 1 and p != root:
                p = parent.get(p, 0)
            mine, other = mine + (p == root), other + (p != root)
    peak = max(peak[0], mine), max(peak[1], other)
    open(out, "w").write(f"peak copies of this run: {peak[0]}; of other processes: {peak[1]}\n")
    time.sleep(0.5)
P
monitor=$!
{
  part a $a
  first=$?
  part b $b
  second=$?
  (( first == 0 && second == 0 ))
} & pa=$!
part c $c & pc=$!
failed=0
wait $pa || failed=1
wait $pc || failed=1
kill $monitor
cat $here/full_peak_$stamp.txt | tee -a $here/full_summary_$stamp.txt
echo "all parts ended"
exit $failed
