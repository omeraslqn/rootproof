"""Scripted arm that exercises the tools. It knows nothing about any case and
its verdict means nothing."""

from core import (
    Action, ApiCall, Condition, Hypothesis, Op, Prediction, Proposal, Remedy, SymptomCheck, Verdict,
)

PROMPTS: dict[str, str] = {}


def run(case, tools, llm) -> None:
    page = case.open_page[0]
    check = SymptomCheck("the installed version runs", (ApiCall("GET", "/info"),),
                         (Condition(0, "body.version", Op.CONTAINS, case.installed_version),))
    newer = next(v for v in case.available_versions if v != case.installed_version)
    one = Hypothesis("h1", "placeholder", Verdict.SOFTWARE_BUG, Remedy((Action.version(newer),)))
    two = Hypothesis("h2", "placeholder", Verdict.MISCONFIGURATION,
                     Remedy((Action.server_setting("service.enablecaldav", "false"),)))
    tools.check_symptom(check, (one, two))
    tools.read_state(page.path)
    tools.try_version_or_restart(Action.restart())
    tools.try_actions(two.remedy.actions, predictions=(Prediction("h2", True),))
    tools.try_version_or_restart(one.remedy.actions[0], predictions=(Prediction("h1", False),))
    feedback = tools.propose_verdict(Proposal(one.implies, (one, two), "h1", "h2", check))
    if not feedback.accepted:
        tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))
