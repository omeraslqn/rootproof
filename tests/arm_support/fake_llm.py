"""FAKE model for offline tests: replays replies you write yourself.

    llm = FakeLLM(tools, [reply(calls=[("read_state", {"path": "/user"})]), reply("done")])
    arm.run(tools.case, tools, llm)

`tools` is a `FakeToolbox`. The real object has the same four members.
"""

import json
from dataclasses import dataclass, field

from core import BudgetExceeded, to_json
from toolbox import TOOL_NAMES, tool_definitions
from toolbox.parsing import read_arguments


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict | None
    raw_arguments: str


@dataclass
class Reply:
    message: dict
    text: str
    tool_calls: list[ToolCall]
    finish_reason: str | None
    usage: dict = field(default_factory=dict)


def reply(text="", calls=()):
    made = [ToolCall(f"call_{i}", name, arguments, json.dumps(arguments))
            for i, (name, arguments) in enumerate(calls)]
    message = {"role": "assistant", "content": text}
    if made:
        message["tool_calls"] = [{"id": c.id, "type": "function", "function": {
            "name": c.name, "arguments": c.raw_arguments}} for c in made]
    return Reply(message, text, made, "tool_calls" if made else "stop")


class FakeLLM:
    def __init__(self, tools, replies, max_calls=25):
        self._tools, self._replies = tools, list(replies)
        self.calls_left, self.requests = max_calls, []
        self.tool_definitions = tool_definitions()

    def chat(self, messages, tools=None, tool_choice=None):
        if self.calls_left == 0:
            raise BudgetExceeded("no model calls left")
        self.calls_left -= 1
        self.requests.append({"messages": list(messages), "tools": tools,
                              "tool_choice": tool_choice})
        return self._replies.pop(0)

    def run_tool(self, call):
        try:
            output = self._run(call.name, call.arguments)
        except BudgetExceeded as error:
            output = {"error": str(error)}
        budget = self._tools.budget
        output["budget_left"] = {"experiments": budget.max_experiments - budget.experiments,
                                 "proposals": budget.proposals_left}
        return json.dumps(output, ensure_ascii=False)

    def _run(self, name, arguments):
        if name not in TOOL_NAMES:
            return {"error": f"unknown tool; the tools are {', '.join(TOOL_NAMES)}"}
        try:
            parsed = read_arguments(name, arguments)
        except (ValueError, TypeError) as error:
            if name == "propose_verdict":
                if self._tools.form_repairs:
                    self._tools.form_repairs -= 1
                else:
                    self._tools.budget.spend_proposal()
                self._tools.finished = self._tools.budget.proposals_left == 0
                return {"accepted": False, "failed": ["FORM"], "error": f"malformed request: {error}"}
            return {"error": f"malformed request: {error}"}  # experiments: not charged
        return to_json(getattr(self._tools, name)(**parsed))
