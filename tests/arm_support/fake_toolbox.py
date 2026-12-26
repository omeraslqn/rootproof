"""FAKE tools for offline tests. No application runs here and every answer is
invented; nothing in this file says how a real case behaves.

    tools = FakeToolbox(demo_case())
    arm.run(tools.case, tools, None)
    print(tools.log, tools.accepted)

By default a GET returns the entry of `case.state` with exactly that path (else
404), any other call returns 200 with an empty object, no action changes
anything, and every definite proposal is accepted if its form and hypotheses are in order.
To script something else, pass

    respond(call, actions) -> ApiResponse   reply to one ApiCall on a copy to
                                            which `actions` were applied
    changes(actions) -> list                content of reads["data_changes"]
    rejections=[("GOAL",), ("VERDICT",)]    codes for the first, second proposal

Budgets, hypothesis status, check evaluation and refusals follow the real tools,
and results have the real types. Here every experiment is charged, also one that
the real tools turn back unrun. Paging notes, shortened bodies and failed
measurements are not imitated.
"""

from core import (
    FEEDBACK_TEXT, ActionKind, ApiCall, ApiResponse, Budget, BudgetExceeded, Case,
    CheckCode, CheckError, Tag, action_problem,
    symptom_present,
)
from toolbox import ToolFeedback, ToolResult
from toolbox.evidence import CheckedLedger, decided_part, echoed
from toolbox.parsing import unreadable


def demo_case() -> Case:
    """An invented case about nothing in particular."""
    return Case(
        case_id="case-demo", complaint="My display name looks wrong.",
        installed_version="1.0.0", available_versions=("1.0.0", "1.1.0"),
        now="2030-01-01T12:00:00Z", open_page=(ApiCall("GET", "/user"),),
        state={"/user": {"id": 1, "name": "sample", "username": "sample"}},
        server_settings={"service.example": "true"})


class FakeToolbox:
    def __init__(self, case, respond=None, changes=None, rejections=(), experiments=10,
                 proposals=2, investigates=True, form_repairs=0):
        self.case, self.log, self.accepted, self.finished = case, [], None, False
        self.budget, self.ledger = Budget(experiments, proposals), CheckedLedger()
        self._respond = respond or self._from_state
        self._changes = changes or (lambda actions: [])
        self._rejections, self._investigates = list(rejections), investigates
        self._check, self._count, self.form_repairs = None, 0, form_repairs

    def _from_state(self, call, actions):
        if call.method != "GET":
            return ApiResponse(200, {})
        for path, body in self.case.state.items():
            if path.lstrip("/") == call.path.lstrip("/"):
                return ApiResponse(200, body)
        return ApiResponse(404, {"message": "not found"})

    def _open(self):
        if self.finished:
            raise BudgetExceeded("the run is over")

    def read_state(self, path):
        self._open()
        if not self._investigates:
            raise BudgetExceeded("this arm cannot read state")
        try:
            reply = self._respond(ApiCall("GET", path), ())
        except ValueError as problem:
            reply = ApiResponse(0, {"error": str(problem)})
        self.log.append(("read_state", path))
        return reply

    def check_symptom(self, check, hypotheses=()):
        return self._experiment("check_symptom", (), hypotheses, (), (), None, check)

    def try_actions(self, actions, hypotheses=(), predictions=(), reads=()):
        wrong = None
        if any(a.tag is not Tag.CONFIG for a in actions):
            wrong = "use try_version_or_restart for a version change or a restart"
        return self._experiment("try_actions", actions, hypotheses, predictions, reads, wrong)

    def try_version_or_restart(self, step, config_actions=(), hypotheses=(), predictions=(),
                               reads=()):
        wrong = None
        if step.tag is Tag.CONFIG or any(a.tag is not Tag.CONFIG for a in config_actions):
            wrong = "step must be one VERSION or RESTART action, after config actions"
        return self._experiment("try_version_or_restart", (*config_actions, step), hypotheses,
                                predictions, reads, wrong)

    def _experiment(self, tool, actions, hypotheses, predictions, reads, wrong, new_check=None):
        self._open()
        self.budget.spend_experiment()
        self._count += 1
        name, actions, check = f"e{self._count}", tuple(actions), new_check or self._check
        present, done, seen, shown, echo = None, [], [], {}, False
        problems = [p for a in actions if (p := action_problem(a, self.case))]
        error = wrong or (problems[0] if problems else None)
        if error is None:
            try:
                for hypothesis in hypotheses:
                    self.ledger.add(hypothesis)
                self.ledger.predict(name, tuple(predictions))
            except ValueError as problem:
                error = str(problem)
        if error is None:
            for number, action in enumerate(actions, 1):
                if action.kind is ActionKind.API:
                    done.append(self._respond(action.call, actions[: number - 1]))
                    if not 200 <= done[-1].status < 300:
                        error = (f"action {number} of {len(actions)} did not succeed, "
                                 "so nothing after it was run")
                        break
            config = tuple(a for a in actions if a.tag is Tag.CONFIG)
            if config:
                shown["data_changes"] = self._changes(config)
        if error is None:
            shown.update({p: self._respond(ApiCall("GET", p), actions) for p in reads})
            if check is None:
                error = "no symptom check yet; use check_symptom first"
        if error is None:
            seen = [self._respond(step, actions) for step in check.steps]
            try:
                present = symptom_present(check, seen)
                if problem := unreadable(check, seen, not actions):
                    raise CheckError(problem)
                echo = not present and echoed(check, seen, actions, shown.get("data_changes", ()))
            except CheckError as problem:
                if actions and (rest := decided_part(check, seen)):
                    present = False
                    echo = echoed(rest, seen, actions, shown.get("data_changes", ()))
                else:
                    present, error = None, f"the check cannot be evaluated: {problem}"
        self.ledger.observe(name, present, check, actions, echo)
        if new_check is not None and present is not None:
            self._check = new_check
        self.log.append((tool, actions, present, error))
        return ToolResult(name, actions, present, tuple(done), tuple(seen), shown,
                          self.ledger.status, error, check_note=self.ledger.check_note,
                          to_test_again=self.ledger.to_test_again,
                          refuted_by=self.ledger.refuted_by)

    def propose_verdict(self, proposal):
        self._open()
        self.budget.spend_proposal()
        left, codes = self.budget.proposals_left, ()
        if proposal.verdict.definite:
            if proposal.problems(self.case):
                codes = (CheckCode.FORM,)
            elif self._investigates and self.ledger.problems(proposal):
                codes = (CheckCode.HYPOTHESIS,)
            elif self._rejections:
                codes = tuple(CheckCode(c) for c in self._rejections.pop(0))
        if not codes:
            self.accepted = proposal
        if codes == (CheckCode.FORM,) and self.form_repairs:
            self.form_repairs -= 1
            self.budget.refund_proposal()
            left = self.budget.proposals_left
        self.finished = not codes or left == 0
        self.log.append(("propose_verdict", proposal, codes))
        return ToolFeedback(not codes, codes, tuple(FEEDBACK_TEXT[c] for c in codes), left)
