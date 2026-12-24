"""Auditor: rerun the preparer's table and gate plan, output kept here."""
import sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.dont_write_bytecode = True
stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
import verify, gate_check
verify.OUT = HERE / f"table_{stamp}"; gate_check.OUT = HERE / f"gate_{stamp}"
which = sys.argv[1]; sys.argv = sys.argv[:1] + sys.argv[2:]
(verify if which == "table" else gate_check).main()
