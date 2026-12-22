"""Probe: startup time of an empty instance and exit code per signal. Prints JSONL."""
import json
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from vikunja_env import start

for version in ("2.3.0", "2.4.0"):
    for sig in (signal.SIGTERM, signal.SIGINT):
        for run in range(3):
            began = time.monotonic()
            with start(version) as app:
                ready = time.monotonic() - began
                app._process.send_signal(sig)
                code = app._process.wait(20)
                print(json.dumps({
                    "at": datetime.now(timezone.utc).isoformat(), "version": version,
                    "run": run + 1, "startup_seconds": round(ready, 3),
                    "signal": sig.name, "exit_code": code, "log_tail": app.log_tail(3)}))
