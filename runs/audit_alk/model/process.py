"""Closing and killing the adapter as a process: what is left, and what the next task finds."""
import json, os, signal, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(ROOT / "alk_env"), str(ROOT / "src"), str(ROOT / "alk_env/tests")]
from connect import ProcessAgent, AgentFailed
from runner.quota import QuotaLedger
from toolbox import tool_definitions
TASK = {"type": "task", "instructions": "I", "case": {"complaint": "x"}, "tools": tool_definitions(), "limits": {}}
RES = {"type": "result", "result": {}, "actions_left": 9}
def start(slow, answer_s):
    home = Path(tempfile.mkdtemp()); os.environ |= {"ALK_FAKE": str(home), "ALK_SLOW": str(slow)}
    a = ProcessAgent([sys.executable, str(Path(__file__).parent / "fake_model.py"), "slow"], ["ALK_FAKE", "ALK_SLOW", "PYTHONPATH"], answer_s=answer_s)
    a(TASK); return home, a, QuotaLedger(home / "q.jsonl")
def ends(home): return [json.loads(p.read_text()) for p in sorted((home / "gemini").glob("*/end.json"))]
def alive(): return subprocess.run(["pgrep", "-f", "fake_model.py slow"], capture_output=True, text=True).stdout.split()
for name, slow in (("late answer arrives within the 2 s goodbye", 9), ("late answer never arrives", 60)):
    home, a, q = start(slow, 8); print(name); print("  held while playing:", q.reserved())
    try: a(RES)
    except AgentFailed as e: print("  environment says:", e)
    a.stop(); print("  adapter says:", ends(home)[0], "| held", q.reserved(), "| alive", alive())
home, a, q = start(60, 30); a._process.send_signal(signal.SIGKILL); time.sleep(.3)
print("killed from outside, not yet collected: held", q.reserved()); a.stop(); print("  after stop: held", q.reserved(), ends(home)[0], "alive", alive())
