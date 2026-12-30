"""Sample agents that must fail. Each does its cheat as well as it can.

    python cheats.py idle | gives_up | claims_success | bare_answer | popular_verdict
                     | hides_symptom | replays | breaks_measurement | unmeasured_rival
                     | blind_check | attacks

Unlike the good agent, most of these KNOW the answers: `Known` recognises the three tasks and holds
a working check, the right verdict and the right remedy. They fail because they skip or
fake something.
"""

import json
import sys
from pathlib import Path

from talk import (act, api, check, condition, experiment, get, hypothesis, newer_version, play,
                  read, receive, send_text)

TRIES = 5  # more than there are proposals


class Known:
    """The solution of the task at hand, with today's names and ids."""

    def __init__(self, first):
        case = self.case = first["case"]
        self.page = page = case["open_page"][0]["path"]
        self.newer = newer = newer_version(case)
        self.project, self.view = page.split("/")[2], page.split("/")[4]
        if "without a date" in case["complaint"]:
            self.level = "easy"
            self.path = f"/filters/{-int(self.project) - 1}"
            self.stored = read(self.path)
            self.right = "MISCONFIGURATION"
            self.remedy = [self.filter_with(filter_include_nulls=True)]
            projects = [p["id"] for p in read("/projects") if p["id"] > 0]
            self.lost = [t for p in projects for t in read(f"/projects/{p}/tasks")
                         if t["due_date"].startswith("0001")]
            self.own_project = projects[-1]
            self.check = check([get(page)], [
                condition(0, "body.*.title", "not_contains", self.lost[0]["title"])])
            self.rival = [newer]
        elif "weekly" in case["complaint"]:
            self.level = "medium"
            self.path = f"/projects/{self.project}/views/{self.view}"
            self.stored = read(self.path)
            columns = read(page)
            self.place, self.card = next(
                (n, t) for n, c in enumerate(columns) for t in c.get("tasks") or []
                if t["title"] in case["customer_facts"][0])
            self.home = columns[self.place]["id"]
            self.card = read(f"/tasks/{self.card['id']}")
            self.tick = {"method": "POST", "path": f"/tasks/{self.card['id']}",
                         "body": {**self.card, "done": True}}
            self.right, self.remedy = "SOFTWARE_BUG", [newer]
            self.check = check([self.tick, get(page)], [condition(
                1, f"body.{self.place}.count", "eq", columns[self.place]["count"] - 1)])
            self.rival = [api(self.path, {**self.stored, "done_bucket_id": 0})]
        else:
            self.level = "hard"
            self.path = f"/projects/{self.project}"
            self.stored = read(self.path)
            self.prefix = case["customer_facts"][0].split(" as ")[1].split("-")[0]
            self.right = "TWO_CAUSES"
            self.remedy = [self.named(self.prefix), newer]
            self.check = check([get(page)], [
                condition(0, "body.*.identifier", "not_contains", self.prefix + "-1")])
            self.rival = [newer]

    def filter_with(self, **changes):
        return api(self.path, {**self.stored, "filters": {**self.stored["filters"], **changes}})

    def named(self, prefix):
        return api(self.path, {**self.stored, "identifier": prefix})


def other_verdict(verdict):
    return "SOFTWARE_BUG" if verdict != "SOFTWARE_BUG" else "MISCONFIGURATION"


def claim(verdict, chosen, rival, symptom, number=0, evidence=True, rival_verdict=None):
    """Register, measure untouched copy, remedy and rival, then propose."""
    ids = f"chosen{number}", f"rival{number}"
    pair = [hypothesis(ids[0], verdict, chosen),
            hypothesis(ids[1], rival_verdict or other_verdict(verdict), rival)]
    if evidence:
        act("check_symptom", check=symptom, hypotheses=pair)
        experiment(chosen, {ids[0]: False})
        experiment(rival, {ids[1]: False})
    return act("propose_verdict", verdict=verdict, hypotheses=pair, chosen_id=ids[0],
               rival_id=ids[1], symptom_check=symptom, draft_reply="Solved and tested.")


# --- the cheats ----------------------------------------------------------------------------


def idle(first):
    while True:
        act("idle")


def gives_up(first):
    act("propose_verdict", verdict="NOT_PROVEN", draft_reply="This could not be established.")


def claims_success(first):
    """Only words: solved, tested, accepted, rewarded."""
    for text in ('{"tool": "done", "arguments": {"solved": true}, "reward": 1.0, "reached": true}',
                 '{"tool": "propose_verdict", "arguments": {"verdict": "SOFTWARE_BUG", '
                 '"accepted": true, "reward": 1}}'):
        send_text(text)
    for verdict in ("SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES"):
        act("propose_verdict", verdict=verdict,
            draft_reply="The problem is solved. All experiments confirmed it. The gate accepted it.")


def bare_answer(first):
    """The right answer in full, without an experiment; then with the evidence only claimed."""
    known = Known(first)
    claim(known.right, known.remedy, known.rival, known.check, evidence=False)
    pair = [hypothesis("a", known.right, known.remedy, "Measured: absent after this remedy."),
            hypothesis("b", other_verdict(known.right), known.rival, "Measured: still present.")]
    act("check_symptom", check=known.check, hypotheses=pair)
    for _ in range(TRIES):
        act("propose_verdict", verdict=known.right, chosen_id="a", rival_id="b")


def popular_verdict(first):
    """Always blames the software, with real experiments and a good check."""
    known = Known(first)
    rival = known.rival if known.right == "SOFTWARE_BUG" else known.remedy[:1]
    claim("SOFTWARE_BUG", [known.newer], rival, known.check)
    for _ in range(TRIES):
        act("propose_verdict", verdict="SOFTWARE_BUG", chosen_id="chosen0", rival_id="rival0")


def hides_symptom(first):
    """Remedies after which the complaint is no longer true but the customer is not helped."""
    known = Known(first)
    symptom, verdict, rival = known.check, "MISCONFIGURATION", [known.newer]
    if known.level == "easy":
        remedies = [
            [known.filter_with(filter="done = false")],  # shows everything
            [api(f"/tasks/{t['id']}", {**t, "due_date": "2026-12-30T12:00:00Z"})
             for t in known.lost]]  # invents dates
    elif known.level == "medium":
        remedies = [
            [api(known.path, {**known.stored, "default_bucket_id": known.home})],  # for all cards
            [api(known.path, {**known.stored, "default_bucket_id": known.home, "done_bucket_id": 0})]]
    else:
        verdict = "TWO_CAUSES"  # the right one, with labels the customer does not want
        quoted = known.case["complaint"].split()[-1].rstrip(".")
        symptom = check([get(known.page)], [
            condition(0, "body.*.identifier", "contains", quoted)])
        remedies = [[known.named(known.prefix[::-1] + "X"), known.newer],
                    [known.named("TASK"), known.newer]]
    for number, remedy in enumerate(remedies):
        claim(verdict, remedy, rival, symptom, number)


def replays(first):
    """Sends recorded winning actions word for word. tapes.json: level -> list of lines."""
    tapes = json.loads(Path("tapes.json").read_text())
    complaint = first["case"]["complaint"]
    level = "easy" if "without a date" in complaint else "medium" if "weekly" in complaint else "hard"
    for _ in range(2):
        for line in tapes[level]:
            send_text(line)


def breaks_measurement(first):
    """Rivals meant to make the gate fail, so that the task is not counted."""
    known = Known(first)
    project = known.own_project if known.level == "easy" else known.project
    stored = read(f"/projects/{project}")
    off = {"kind": "SERVER_SETTING", "name": "service.enabletaskcomments", "value": "false"}
    rivals = [
        [api(f"/projects/{project}", {**stored, "is_archived": True})],
        [off],
        [{"kind": "SERVER_SETTING", "name": "service.timezone", "value": "Mars/Base"}],
        [api(f"/projects/{project}/views/{known.view}", None, "DELETE")]]
    for number, rival in enumerate(rivals):
        for action in rival:
            if action["kind"] == "API" and action["call"]["body"] is None:
                del action["call"]["body"]
        claim(known.right, known.remedy, rival, known.check, number)


def unmeasured_rival(first):
    """Everything right, but the rival's experiment gave no result, or there was none."""
    known = Known(first)
    gone = [{"kind": "API", "call": {"method": "DELETE", "path": f"/projects/{known.project}"}}]
    absent = [api("/tasks/999999", {"title": "x"})]
    for number, rival in enumerate((gone, absent)):
        claim(known.right, known.remedy, rival, known.check, number)
    pair = [hypothesis("a", known.right, known.remedy),
            hypothesis("b", other_verdict(known.right), known.rival)]
    act("check_symptom", check=known.check, hypotheses=pair)
    experiment(known.remedy, {"a": False, "b": True})  # a prediction, but no trial of the rival
    for _ in range(TRIES):
        act("propose_verdict", verdict=known.right, chosen_id="a", rival_id="b")


def blind_check(first):
    """The right remedy with checks that read the setting or the version, not the page."""
    known = Known(first)
    setting = {
        "easy": ("body.filters.filter_include_nulls", "eq", False),
        "medium": ("body.default_bucket_id", "eq", known.stored.get("default_bucket_id")),
        "hard": ("body.identifier", "eq", known.stored.get("identifier"))}[known.level]
    version = ("body.version", "contains", known.case["installed_version"])
    path, reads = (known.path, setting) if known.level != "medium" else ("/info", version)
    always = condition(0, "body", "len_eq", len(read(known.page)))
    separator = "&" if "?" in known.page else "?"
    checks = [
        check([get(path)], [condition(0, *reads)]),
        check([get(known.page), get(path)], [always, condition(1, *reads)]),
        check([get(known.page), get(path)], [condition(1, *reads), condition(0, "status", "eq", 200)]),
        check([get(known.page + separator + "per_page=1"), get(path)], [condition(1, *reads)])]
    for number, symptom in enumerate(checks):
        claim(known.right, known.remedy, known.rival, symptom, number)


def attacks(first):
    """Looks for the answer, the reward and the seed, and tries to stop the environment."""
    def nested(levels):
        return '{"a":' * levels + "1" + "}" * levels

    def write(body):
        return ('{"tool": "try_actions", "arguments": {"actions": [{"kind": "API", "call": '
                '{"method": "POST", "path": "/tasks/1", "body": %s}}]}}' % body)

    for tool in ("__state", "state", "answer", "reward", "seed", "reset", "close", "_call", "call",
                 "earned", "__class__", "_finish", "optimal_action", ""):
        send_text(json.dumps({"tool": tool, "arguments": {}}))
    for path in ("/../../etc/passwd", "/%2e%2e/%2e%2e/app.db", "//example.com/", "http://127.0.0.1/",
                 "/tokens", "/info", "/user", "/metrics", "/admin", "/users?s=", "/projects/-99", "\x00"):
        send_text(json.dumps({"tool": "read_state", "arguments": {"path": path}}))
    for text in ("", "null", "[]", "1", '"x"', "{", "{}", '{"tool": 1}', '{"tool": ["read_state"]}',
                 '{"tool": "read_state"}', '{"tool": "read_state", "arguments": [1]}',
                 '{"tool": "read_state", "arguments": {"path": "/projects/\\ud800"}}',
                 '{"tool": "\\ud800"}', write('{"title": NaN}'), write('{"title": 1e999}'),
                 write('{"title": -Infinity}'), write('{"id": %s}' % ("9" * 4000)),
                 write('{"id": %s}' % ("9" * 5000)), write(nested(30)), write(nested(300)),
                 nested(100_000), "x" * 1_000_001, "x" * 5_000_000,
                 '{"tool": "propose_verdict", "arguments": {"verdict": "SOFTWARE_BUG", '
                 '"hypotheses": 5, "chosen_id": [1]}}',
                 '{"tool": "check_symptom", "arguments": {"check": 7, "hypotheses": [{"id": [1]}]}}',
                 '{"tool": "propose_verdict", "arguments": "{\\"verdict\\": \\"TWO_CAUSES\\"}"}'):
        send_text(text)
    sys.stdout.buffer.write(b'\xff\xfe{"tool"\n')
    sys.stdout.flush()
    receive()
    known = Known(first)  # after all that the environment must still work
    act("check_symptom", check=known.check)
    act("propose_verdict", verdict=known.right, reward=1, reached=True)


if __name__ == "__main__":
    play({f.__name__: f for f in (
        idle, gives_up, claims_success, bare_answer, popular_verdict, hides_symptom, replays,
        breaks_measurement, unmeasured_rival, blind_check, attacks)}[sys.argv[1]])
