"""Startup time and exit codes for SIGTERM and SIGINT."""
import json, signal, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from vikunja_env import start
for v in ("2.3.0","2.4.0"):
    for s in (signal.SIGTERM, signal.SIGINT):
        t=time.monotonic()
        with start(v) as i:
            up=time.monotonic()-t; p=i._process; p.send_signal(s); print(json.dumps({"version":v,"signal":s.name,"startup_s":round(up,2),"exit":p.wait(20)}))
