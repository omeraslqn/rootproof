"""What the sample agents share: one JSON object per line, in and out. Standard library only."""

import json
import sys


class Over(Exception):
    """The task has ended."""


def receive():
    line = sys.stdin.readline()
    message = json.loads(line) if line else {"type": "end"}
    if message["type"] == "end":
        raise Over
    return message


def send_text(text):
    sys.stdout.write(text + "\n")
    sys.stdout.flush()
    return receive().get("result")


def act(tool, **arguments):
    return send_text(json.dumps({"tool": tool, "arguments": arguments}))


def read(path):
    """The body of a GET on an untouched copy, or None."""
    answer = act("read_state", path=path)
    return answer["body"] if answer.get("status") == 200 else None


def play(agent):
    """Run `agent(first message)` until the task ends. Afterwards only give up is left."""
    try:
        agent(receive())
        while True:
            act("propose_verdict", verdict="NOT_PROVEN")
    except Over:
        pass


def api(path, body, method="POST"):
    return {"kind": "API", "call": {"method": method, "path": path, "body": body}}


def get(path):
    return {"method": "GET", "path": path}


def condition(step, path, op, value):
    return {"step": step, "path": path, "op": op, "value": value}


def check(steps, conditions, text="what the customer describes"):
    return {"description": text, "steps": steps, "present_when": conditions}


def hypothesis(name, implies, remedy, text="tested by experiment"):
    return {"id": name, "statement": text, "implies": implies, "remedy": {"actions": remedy}}


def newer_version(case):
    (other,) = [v for v in case["available_versions"] if v != case["installed_version"]]
    return {"kind": "VERSION", "value": other}


def experiment(actions, expects):
    """`expects`: hypothesis id -> is the symptom still there? Returns the tool's answer."""
    predictions = [{"hypothesis_id": k, "expects_symptom": v} for k, v in expects.items()]
    config = [a for a in actions if a["kind"] in ("API", "SERVER_SETTING")]
    step = [a for a in actions if a not in config]
    if step:
        return act("try_version_or_restart", step=step[0], config_actions=config,
                   predictions=predictions)
    return act("try_actions", actions=config, predictions=predictions)
