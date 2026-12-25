"""Real keys, real worlds, real server; no model call. Prints no key and no value of .env."""
import json

from llm.tracing import trace_target
from runner.__main__ import GEMINI_MODEL, _environment, all_worlds
from runner.batch import load_arm
from llm.tracing import confirm_trace
from toolbox import prepare, tool_definitions
from toolbox.leakscan import notes, scan

env = _environment()
print("keys present:", {k: bool(env.get(k)) for k in ("GEMINI_API_KEY", "FI_API_KEY", "FI_SECRET_KEY")})
print("model:", GEMINI_MODEL)
target = trace_target(env)
print("trace target:", target.name)
found = confirm_trace("0" * 32, ["none"], target, timeout_s=8, poll_s=3)
print("trace API answers for an unknown trace:", found.get("last_status"), found.get("last_error"))
print("tools:", len(tool_definitions()))
for name in ("k4", "k3b"):
    arm = load_arm(name)
    print(name, "prompt leaks:", scan(dict(arm.prompts), case_text=False, docs=notes()))
for case_id, world in all_worlds().items():
    lab, case = prepare(world)
    with lab:
        print(case_id, "seeded, case leaks:", scan(case, case=case, docs=notes()),
              "size:", len(json.dumps(case.state)))
