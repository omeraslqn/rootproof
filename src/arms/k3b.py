"""K3b: K3 with the proposals and the rejection feedback of K4, but no experiments.

Compared with K4 it leaves out only the investigation. The model answers, and if
the gate rejects the proposal it sees the gate's reasons, in the words K4 gets,
and may answer once more. Further calls only repair a reply without a proposal or
with a mistake in its form; the toolbox gives such a proposal back.
"""

from __future__ import annotations

import json

from .common import (
    FORM_RULE, GATE_MEASUREMENT, KNOWLEDGE, MALFORMED, REJECTED, SINGLE_PROMPTS, SINGLE_TASK, TOOL_CHOICE,
    case_message, close_unproven, compact, decode_bodies, json_proposal, only, rejection,
    text_call, with_arguments,
)

ONE_ANSWER = "You have one answer and no experiments. Work from the case below.\n"
TWO_ANSWERS = """\
You have no experiments, 2 proposals and 6 replies. Work from the case below. A \
gate in code measures each definite proposal on its own copies and accepts or \
rejects it. After a rejection you see its reasons and may send one more proposal, \
again with all of its fields. Every reply must contain one propose_verdict call.
""" + FORM_RULE + "\n"
assert ONE_ANSWER in SINGLE_TASK

PROMPTS = {
    **SINGLE_PROMPTS,
    "system": KNOWLEDGE + SINGLE_TASK.replace(ONE_ANSWER, TWO_ANSWERS).replace(
        "propose_verdict once with", "propose_verdict with"),
    "rejected": REJECTED,
    "malformed": MALFORMED,
    "gate_measurement": GATE_MEASUREMENT,
    "no_tool_call": "Your reply contained no proposal, so nothing happened. Call propose_verdict.",
}


def run(case, tools, llm) -> None:
    messages = [{"role": "system", "content": PROMPTS["system"]},
                {"role": "user", "content": case_message(case)}]
    definitions = only(llm.tool_definitions, "propose_verdict")
    while llm.calls_left:
        reply = llm.chat(messages, tools=definitions, tool_choice=TOOL_CHOICE)
        messages.append(reply.message)  # unchanged: may carry signatures
        data = None if reply.tool_calls else json_proposal(reply.text or "")
        if not reply.tool_calls and data is None:
            messages.append({"role": "user", "content": PROMPTS["no_tool_call"]})
        for call in reply.tool_calls or ([text_call(data)] if data else []):
            result = json.loads(llm.run_tool(with_arguments(call, decode_bodies(call.arguments))))
            if result.get("accepted") or result["budget_left"]["proposals"] == 0:
                return
            result["model_calls_left"] = llm.calls_left
            if result.get("accepted") is False:
                result["notice"] = rejection(result)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": compact(result)}
                            if reply.tool_calls else {"role": "user", "content": compact(result)})
    close_unproven(tools)
