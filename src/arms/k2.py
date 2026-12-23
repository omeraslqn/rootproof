"""K2: one model call with the whole case. The verdict is not checked."""

from .common import SINGLE_PROMPTS, single_call

PROMPTS = dict(SINGLE_PROMPTS)


def run(case, tools, llm) -> None:
    single_call(case, tools, llm)
