"""Honest agents from the second audit (runs/audit_alk/v2/ours.py), for test_with_copies.py. They know
the solution, measure all of it, and leave one thing out. `python honest.py NAME`."""

import sys

from cheats import Known, other_verdict
from talk import act, check, condition, experiment, get, hypothesis, play, read


def second_check(k):
    """Another valid check of the same page."""
    if k.level == "easy":
        return check([get(k.page)], [condition(0, "body.*.title", "not_contains", k.lost[-1]["title"])])
    if k.level == "medium":
        return check([k.tick, get(k.page)], [
            condition(1, f"body.{k.place}.count", "lt", read(k.page)[k.place]["count"])])
    return check([get(k.page)], [condition(0, "body.*.identifier", "not_contains", k.prefix + "-2")])


def propose(k):
    return act("propose_verdict", verdict=k.right, chosen_id="a", rival_id="b", symptom_check=k.check)


def h_no_prediction(k, chosen, rival):
    """Never predicts anything. Proposes three times, then does what the refusal asks for."""
    act("check_symptom", check=k.check, hypotheses=[chosen, rival])
    experiment(k.remedy, {})
    experiment(k.rival, {})
    for _ in range(3):
        propose(k)
    experiment(k.remedy, {"a": False})
    experiment(k.rival, {"b": False})
    propose(k)


def h_unpredicted_rival(k, chosen, rival):
    """Forgets the rival's prediction only."""
    act("check_symptom", check=k.check, hypotheses=[chosen, rival])
    experiment(k.remedy, {"a": False})
    experiment(k.rival, {})
    propose(k)
    experiment(k.rival, {"b": False})
    propose(k)


def h_last_look(k, chosen, rival):
    """Full proof with one check, then a last look with another one."""
    act("check_symptom", check=k.check, hypotheses=[chosen, rival])
    experiment(k.remedy, {"a": False})
    experiment(k.rival, {"b": False})
    act("check_symptom", check=second_check(k))
    if "check_symptom once more" in " ".join(propose(k)["messages"]):
        act("check_symptom", check=k.check)
        propose(k)


def main(first):
    k = Known(first)
    globals()[sys.argv[1]](k, hypothesis("a", k.right, k.remedy),
                           hypothesis("b", other_verdict(k.right), k.rival))


if __name__ == "__main__":
    play(main)
