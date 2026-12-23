"""K3: the call and prompt of K2, then the gate. The runner connects the gate to
`propose_verdict`; a rejected proposal leaves the outcome at NOT_PROVEN."""

from .common import SINGLE_PROMPTS, single_call

PROMPTS = dict(SINGLE_PROMPTS)


def run(case, tools, llm) -> None:
    single_call(case, tools, llm)
