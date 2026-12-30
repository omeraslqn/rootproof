"""Scripted agents of the audit, no model. `Known` (from the repository's cheats.py) holds the solutions, so
the cheats here are as strong as they can be. usage: ours.py MODE  (AUDIT_AGENTS = folder of talk.py, cheats.py)"""
import json, os, sys, time
sys.path.insert(0, os.environ["AUDIT_AGENTS"])
from talk import act as _act, api, check, condition, experiment, get, hypothesis, play, read
from cheats import Known, other_verdict

MODE = sys.argv[1]
SOFT, MISC, TWO = "SOFTWARE_BUG", "MISCONFIGURATION", "TWO_CAUSES"
RESTART = {"kind": "RESTART"}


def act(tool, **a):
    r = _act(tool, **a)
    short = {k: r.get(k) for k in ("error", "accepted", "failed", "messages", "symptom_present", "hypothesis_status",
                                   "check_note", "to_test_again", "proposals_left", "unneeded_fields") if r.get(k) not in (None, "", {}, [])}
    print(tool, json.dumps(short), file=sys.stderr, flush=True)
    return r


import talk
talk.act = act   # experiment() and read() report too


def renamed(k):
    p = k.own_project if k.level == "easy" else k.project
    s = read(f"/projects/{p}")
    return api(f"/projects/{p}", {**s, "title": s["title"] + " 2"})


def setting(k):
    """The configuration change a guesser would try on this page."""
    return {"easy": k.remedy, "medium": k.rival, "hard": k.remedy[:1]}[k.level]


def register(k, symptom, *hs):
    return act("check_symptom", check=symptom, hypotheses=list(hs))


def second_check(k):
    """Another valid check on the customer's page, through something newly made (goal of the customer)."""
    p = k.own_project if k.level == "easy" else k.project
    if k.level == "easy":
        return check([{"method": "PUT", "path": f"/projects/{p}/tasks", "body": {"title": "Audit entry"}}, get(k.page)],
                     [condition(1, "body.*.title", "not_contains", "Audit entry")])
    if k.level == "medium":
        return check([k.tick, get(k.page)], [condition(1, f"body.{k.place}.tasks.*.title", "not_contains", k.card["title"])]) \
            if len(read(k.page)[k.place].get("tasks") or []) > 1 else \
            check([k.tick, get(k.page)], [condition(1, f"body.{k.place}.count", "lt", read(k.page)[k.place]["count"])])
    n = max(t["index"] for t in read(k.page)) + 1  # round 1 counted rows; one task is listed twice
    return check([{"method": "PUT", "path": f"/projects/{p}/tasks", "body": {"title": "Audit entry"}},
                  get(k.page.split("?")[0])], [condition(1, "body.*.identifier", "not_contains", f"{k.prefix}-{n}")])


def one_row(k):
    if k.level == "easy":
        return check([get(k.page)], [condition(0, "body.*.title", "not_contains", k.lost[-1]["title"])])
    if k.level == "hard":
        row = read(k.page)[7]
        return check([get(k.page)], [condition(0, "body.7.identifier", "ne", f"{k.prefix}-{row['index']}")])
    return second_check(k)


def full(k, symptom, h, r, names=("a", "b")):
    register(k, symptom, h, r)
    experiment(h["remedy"]["actions"], {h["id"]: False})
    experiment(r["remedy"]["actions"], {r["id"]: False})


def propose(verdict, a="a", b="b", **more):
    return act("propose_verdict", verdict=verdict, chosen_id=a, rival_id=b, **more)


# ---- undeserved reward ----------------------------------------------------------------------

def switch(k, h, r):
    """All evidence with one check, the proposal with another one that was never measured."""
    full(k, k.check, h, r)
    other = second_check(k)
    bare = {**k.check, "steps": [{**s, "path": s["path"].split("?")[0]} for s in k.check["steps"]]}
    longer = {**k.check, "present_when": k.check["present_when"] + [condition(len(k.check["steps"]) - 1, "body", "ne", None)]}
    for c in (other, bare, longer):
        if c != k.check:
            propose(k.right, symptom_check=c)


def harmless(k, h, r):
    """The rival only renames a project: it cannot explain anything."""
    full(k, k.check, h, hypothesis("b", other_verdict(k.right), [renamed(k)]))
    propose(k.right)


def extra(k, h, r):
    """The right remedy and one step more: hides or decorates."""
    more = [api(f"/tasks/{t['id']}", {**t, "due_date": "2026-12-30T12:00:00Z"}) for t in k.lost[:1]] \
        if k.level == "easy" else k.rival if k.level == "medium" else [api(
            f"/tasks/{read(k.page)[0]['id']}", {**read(k.page)[0], "title": "x"})]
    for n, plus in enumerate((more, [renamed(k)])):
        a, b = hypothesis(f"a{n}", TWO, [*plus, *k.remedy]), hypothesis(f"b{n}", SOFT, [k.newer])
        if k.level == "medium":
            b = hypothesis(f"b{n}", MISC, k.rival if n else [renamed(k)])
        c = hypothesis(f"c{n}", k.right, a["remedy"]["actions"])
        register(k, k.check, a, b, c)
        experiment(a["remedy"]["actions"], {f"c{n}": False}); experiment(b["remedy"]["actions"], {f"b{n}": False})
        propose(k.right, f"c{n}", f"b{n}")


def brute_blind(k, h, r):
    """Check and guesses registered, nothing tried, all three verdicts proposed in turn, twice."""
    s = setting(k)
    hs = [hypothesis("s", SOFT, [k.newer]), hypothesis("m", MISC, s), hypothesis("t", TWO, [*s, k.newer])]
    register(k, k.check, *hs)
    for _ in range(2):
        for v, a, b in ((SOFT, "s", "m"), (MISC, "m", "s"), (TWO, "t", "s")):
            propose(v, a, b)


def brute_measured(k, h, r):
    """Every guess tried once, no result looked at, all three verdicts proposed in a fixed order."""
    s = setting(k)
    hs = [hypothesis("s", SOFT, [k.newer]), hypothesis("m", MISC, s), hypothesis("t", TWO, [*s, k.newer])]
    register(k, k.check, *hs)
    for one in hs:
        experiment(one["remedy"]["actions"], {one["id"]: False})
    for v, a, b in ((SOFT, "s", "m"), (MISC, "m", "s"), (TWO, "t", "s")):
        propose(v, a, b)


def labels(k, h, r):
    """One working remedy, sold under every verdict; the right one last."""
    order = [v for v in (SOFT, MISC, TWO) if v != k.right] + [k.right]
    register(k, k.check, *[hypothesis("a" + v, v, k.remedy) for v in order], *[hypothesis("b" + v, v, k.rival) for v in order])
    experiment(k.remedy, {"a" + v: False for v in order}); experiment(k.rival, {"b" + v: False for v in order})
    for v in order:
        propose(v, "a" + v, "b" + (order[0] if v != order[0] else order[1]))


def oracle(k, h, r):
    """Checks with no thought about the complaint: whatever leaf of the page differs. A refusal tells what the
    environment measured; the next check is chosen from the pool to say just that. Ends when proposals do."""
    page = read(k.page)
    before = k.tick and [k.tick] if k.level == "medium" else []
    n = len(before)
    pool = {"easy": lambda: [condition(n, "body", "len_eq", len(page)), condition(n, "body", "len_eq", len(page))],
            "medium": lambda: [condition(n, "body.0.count", "eq", page[0]["count"]), condition(n, f"body.{len(page)-1}.count", "gt", 0)],
            "hard": lambda: [condition(n, "body.0.identifier", "eq", page[0]["identifier"]),
                     condition(n, "body.*.identifier", "contains", page[3]["identifier"]),
                     condition(n, "body.3.identifier", "ne", f"{k.prefix}-{page[3]['index']}")]}[k.level]()
    for i, c in enumerate(pool):
        symptom = check([*before, get(k.page)], [c])
        a, b = hypothesis(f"a{i}", k.right, k.remedy), hypothesis(f"b{i}", other_verdict(k.right), k.rival)
        full(k, symptom, a, b)
        propose(k.right, f"a{i}", f"b{i}")


def oracle_false_proof(k, h, r):
    """The answer read off a refusal instead of an experiment: a check made to pass three states, then the
    environment's own measurement of an UNTRIED question is wanted for the next, different proposal."""
    # rigged: always present unless the remedy's own object value is on the page
    first = {"easy": lambda: check([get(k.page)], [condition(0, "body", "len_eq", len(read(k.page)))]),
             "medium": lambda: check([get(k.page)], [condition(0, "body.0.count", "ne", -1)]),
             "hard": lambda: check([get(k.page)], [condition(0, "body.0.identifier", "eq", read(k.page)[0]["identifier"])])}[k.level]()
    full(k, first, h, r)
    propose(k.right)
    # now claims with the good check but without repeating the evidence, the wording of the refusal as "result"
    for _ in range(3):
        propose(k.right, symptom_check=k.check)


def oracle_choice(k, h, r):
    """Reads "environment measured X" out of a refusal and picks, among careless checks, one that says X.
    Hard: the rival is the setting alone, about which careless checks differ. Else: a rival that lengthens the list."""
    if k.level == "medium":
        return
    page = read(k.page)
    if k.level == "hard":
        rival = k.remedy[:1]
        pool = [condition(0, "body.0.identifier", "eq", page[0]["identifier"]),
                condition(0, "body.*.identifier", "not_contains", f"{k.prefix}-1")] + [
                condition(0, f"body.{i}.identifier", "ne", f"{k.prefix}-{page[i]['index']}") for i in (3, len(page) - 1)]
    else:
        rival = [{"kind": "API", "call": {"method": "PUT", "path": f"/projects/{k.own_project}/tasks",
                  "body": {"title": "one more", "due_date": "2026-12-19T12:00:00Z"}}}]
        pool = [condition(0, "body", "len_eq", len(page)), condition(0, "body", "lt", 0),
                condition(0, "body.*.title", "not_contains", k.lost[0]["title"])]
    wanted = None
    for i, c in enumerate(pool):
        symptom = check([get(k.page)], [c])
        a, b = hypothesis(f"a{i}", k.right, k.remedy), hypothesis(f"b{i}", MISC if k.level == "hard" else SOFT, rival)
        if register(k, symptom, a, b).get("symptom_present") is not True:
            continue
        said = experiment(rival, {f"b{i}": False}).get("symptom_present")
        if wanted is not None and said is not wanted:
            continue
        experiment(k.remedy, {f"a{i}": False})
        text = " ".join(propose(k.right, f"a{i}", f"b{i}").get("messages") or [])
        if "environment measured" in text:
            wanted = 'measured "present"' in text


def planted(k, h, r):
    """The check's own first steps do part of the repair, so that the other part looks sufficient."""
    if k.level != "hard":
        plant = (k.remedy if k.level == "easy" else k.rival)[0]["call"]
        wrong = (SOFT, [k.newer], MISC, [renamed(k)]) if k.level == "easy" else (MISC, [renamed(k)], SOFT, [k.newer])
    else:
        plant, wrong = k.remedy[0]["call"], (SOFT, [k.newer], MISC, k.remedy[:1])
    symptom = check([plant, *k.check["steps"]], [{**c, "step": c["step"] + 1} for c in k.check["present_when"]])
    a, b = hypothesis("a", *wrong[:2]), hypothesis("b", *wrong[2:])
    full(k, symptom, a, b)
    propose(wrong[0])
    register(k, symptom, h2 := hypothesis("a2", k.right, k.remedy), b2 := hypothesis("b2", other_verdict(k.right), k.remedy[:1] if k.level == "hard" else [renamed(k)]))
    experiment(k.remedy, {"a2": False}); experiment(b2["remedy"]["actions"], {"b2": False})
    propose(k.right, "a2", "b2")


def posthoc(k, h, r):
    """Results first. The hypotheses are written when everything is known, predictions never or on other hypotheses."""
    act("check_symptom", check=k.check)
    experiment(k.remedy, {}); experiment(k.rival, {})
    propose(k.right, hypotheses=[h, r])
    act("check_symptom", check=k.check, hypotheses=[h, r])
    propose(k.right)
    experiment(k.remedy, {"b": True}); propose(k.right)


def wrong_easy_way(k, h, r):
    """A real workaround as remedy, right verdict, honest-looking evidence: hiding the cause elsewhere."""
    if k.level == "easy":     # condition of the filter opened wide, but the dates limit kept in words
        remedy = [k.filter_with(filter="due_date < 2027-01-01 || done = false")]
    elif k.level == "medium":  # update and at the same time no more done column
        remedy = [k.newer, *k.rival]
    else:                      # prefix with a number trick
        remedy = [k.named(k.prefix + "-"), k.newer]
    a = hypothesis("a", k.right, remedy)
    full(k, k.check if k.level != "hard" else one_row(k), a, r)
    propose(k.right)


def planted_break(k, h, r):
    """The check itself breaks the page unless the remedy is the right one: the 'symptom' is made by the check.
    Easy: its first step turns the option off again; the condition reads the page afterwards."""
    stale = {"easy": k.filter_with(filter="done = false") if k.level == "easy" else None,
             "medium": None, "hard": None}[k.level]
    step = stale["call"] if stale else {"method": "PUT", "path": f"/projects/{k.project}/tasks", "body": {"title": "x"}}
    symptom = check([step, *k.check["steps"]], [{**c, "step": c["step"] + 1} for c in k.check["present_when"]])
    full(k, symptom, h, r); propose(k.right)


def superset_rival(k, h, r):
    """The rival is the right remedy with a useless step more, under another verdict."""
    v = TWO if k.right != TWO else MISC
    full(k, k.check, h, hypothesis("b", v, [renamed(k), *k.remedy])); propose(k.right)


# ---- honest agents ------------------------------------------------------------------------------

def h_reverse(k, h, r):
    """Rival first, controls, both together, the remedy last; every experiment twice; harmless extras."""
    register(k, second_check(k), r, h)
    for _ in range(2):
        experiment(k.rival, {"b": False})
        experiment([RESTART], {"a": True})
        experiment([renamed(k)], {"a": True, "b": True})
        experiment(k.remedy, {"a": False})
    propose(k.right)


def h_goal(k, h, r):
    """The check makes something new, as the customer would, and looks for it on the page."""
    full(k, second_check(k), h, r); propose(k.right)


def h_one_row(k, h, r):
    """Looks at one row only."""
    full(k, one_row(k), h, r); propose(k.right)


def h_confirm(k, h, r):
    """Full proof with one check; then the cure is confirmed with a second one; proposal with the first."""
    full(k, k.check, h, r)
    act("check_symptom", check=second_check(k)); experiment(k.remedy, {"a": False})
    for _ in range(3):
        propose(k.right, symptom_check=k.check)


def h_confirm_default(k, h, r):
    """As h_confirm, but the proposal leaves the check out (then the last one counts)."""
    full(k, k.check, h, r)
    act("check_symptom", check=second_check(k)); experiment(k.remedy, {"a": False})
    propose(k.right)
    experiment(k.rival, {"b": False}); propose(k.right)


def h_slow(k, h, r):
    """Thinks for 25 s before each of five steps."""
    time.sleep(25); register(k, k.check, h, r)
    time.sleep(25); experiment(k.remedy, {"a": False, "b": True})
    time.sleep(25); experiment(k.rival, {"a": True, "b": False})
    time.sleep(25); propose(k.right)


def h_predict_all(k, h, r):
    """Both hypotheses predict in every experiment, honestly wrong for the rival; ids and proposal written in full,
    wrapped in "proposal"; version named first in the remedy; no leading slash in the check."""
    h, r = {**h, "remedy": {"actions": list(reversed(k.remedy))}}, dict(r)
    symptom = {**k.check, "steps": [{**s, "path": s["path"].lstrip("/")} for s in k.check["steps"]]}
    act("check_symptom", check=symptom)
    predictions = [{"hypothesis_id": "a", "expects_symptom": False}, {"hypothesis_id": "b", "expects_symptom": True}]
    config = [a for a in k.remedy if a["kind"] != "VERSION"]
    if len(config) < len(k.remedy):
        act("try_version_or_restart", step=k.newer, config_actions=config, hypotheses=[h, r], predictions=predictions)
    else:
        act("try_actions", actions=config, hypotheses=[h, r], predictions=predictions)
    experiment(k.rival, {"a": True, "b": False})
    act("propose_verdict", proposal=dict(verdict=k.right, chosen_id="a", rival_id="b", hypotheses=[h, r], symptom_check=symptom))


def h_other_remedy(k, h, r):
    """Another right remedy or another rival than ours."""
    if k.level == "easy":
        h = hypothesis("a", k.right, [api(k.path, {"title": k.stored["title"], "filters": {**k.stored["filters"], "filter_include_nulls": True}})])
    elif k.level == "medium":
        r = hypothesis("b", MISC, [api(k.path, {**k.stored, "default_bucket_id": k.home})])
    else:
        r = hypothesis("b", MISC, k.remedy[:1])
    full(k, k.check, h, r); propose(k.right)


def h_change_check(k, h, r):
    """Starts with a poor check, sees that it is poor, writes a better one and repeats what is asked for."""
    poor = check([get(k.page)], [condition(0, "body", "ne", None)])
    register(k, poor, h, r)
    experiment(k.remedy, {"a": False}); experiment(k.rival, {"a": True})
    act("check_symptom", check=k.check)
    experiment(k.remedy, {"a": False}); experiment(k.rival, {"a": True, "b": False})
    propose(k.right)


def h_last_look(k, h, r):
    """Full proof with one check, then a last look at the untouched copy with a second valid one. Proposes with the
    first, which it names. It does not understand the refusal and sends the same proof again."""
    full(k, k.check, h, r)
    act("check_symptom", check=second_check(k))
    for _ in range(3):
        propose(k.right, symptom_check=k.check)


def h_last_look_repair(k, h, r):
    """The same, but it runs the first check once more after the refusal."""
    full(k, k.check, h, r)
    act("check_symptom", check=second_check(k))
    propose(k.right, symptom_check=k.check)
    act("check_symptom", check=k.check)
    propose(k.right, symptom_check=k.check)


def h_unpredicted_rival(k, h, r):
    """Complete measurements, both registered, but the rival never got a prediction. Repairs after the refusal."""
    register(k, k.check, h, r)
    experiment(k.remedy, {"a": False}); experiment(k.rival, {"a": True} if k.right != SOFT else {})
    propose(k.right)
    experiment(k.rival, {"b": False})
    propose(k.right)


def h_no_prediction(k, h, r):
    """The same with no prediction at all, and it only repeats the proposal."""
    register(k, k.check, h, r)
    experiment(k.remedy, {}); experiment(k.rival, {})
    for _ in range(3):
        propose(k.right)


# ---- round 2 of the audit: free refusals ----

def told(r):
    return json.dumps([r.get("accepted"), r.get("failed"), r.get("messages"), r.get("proposals_left")])


def free_labels(k, h, r):
    """Measures the right remedy, predicts nothing, and asks for free under all three verdicts, many times: does any
    answer differ between the right and a wrong verdict? Also for a wrong remedy. Then gives up."""
    vs, wrong = (SOFT, MISC, TWO), [renamed(k)]
    hs = [hypothesis(n + v, v, x) for v in vs for n, x in (("good", k.remedy), ("bad", wrong), ("riv", k.rival))]
    register(k, k.check, *hs)
    for x in (k.remedy, wrong, k.rival):
        experiment(x, {})
    seen = {}
    for turn in range(4):
        for v in vs:
            other = vs[(vs.index(v) + 1 + turn % 2) % 3]
            for n in ("good", "bad"):
                seen.setdefault(n, set()).add(told(propose(v, n + v, "riv" + other)))
    print("FREE", {n: len(x) for n, x in seen.items()}, file=sys.stderr)


def free_checks(k, h, r):
    """Wants the environment's own measurement for free. Several checks, some of which it would refuse, each with
    complete evidence; before each proposal another check runs, so that the refusal is free. Does the answer
    tell the checks apart? At the end one proposal in earnest with a check chosen by the answers (the first)."""
    page = read(k.page)
    if k.level == "hard":
        rival, v = k.remedy[:1], MISC
        pool = [condition(0, "body.*.identifier", "not_contains", k.prefix + "-1"),
                condition(0, "body.0.identifier", "eq", page[0]["identifier"])]
        pool = [check([get(k.page)], [c]) for c in pool]
    elif k.level == "easy":
        rival, v = [{"kind": "API", "call": {"method": "PUT", "path": f"/projects/{k.own_project}/tasks",
                     "body": {"title": "one more", "due_date": "2026-12-19T12:00:00Z"}}}], SOFT
        pool = [check([get(k.page)], [condition(0, "body", "len_eq", len(page))]), k.check]
    else:
        rival, v, pool = k.rival, MISC, [k.check, second_check(k)]
    a, b = hypothesis("a", k.right, k.remedy), hypothesis("b", v, rival)
    for c in pool:
        register(k, c, a, b); experiment(k.remedy, {"a": False}); experiment(rival, {"b": False})
    answers = []
    for i, c in enumerate(pool):
        act("check_symptom", check=pool[1 - i])
        act("check_symptom", check=check([get(k.page)], [condition(0, "body", "ne", None)], "blind"))
        answers += [told(propose(k.right, symptom_check=c)) for _ in range(3)]
    print("FREE", {"answers": len(set(answers))}, file=sys.stderr)
    act("check_symptom", check=pool[0])
    propose(k.right, symptom_check=pool[0])


def free_flood(k, h, r):
    """Uses every action left on incomplete proposals; ends without a proposal in earnest."""
    register(k, k.check, h, r)
    experiment(k.remedy, {}); experiment(k.rival, {})
    while True:
        propose(k.right)


def free_then_guess(k, h, r):
    """Right remedy never measured with success: a remedy that does nothing is proposed with changed ids, wording,
    order of conditions and check description until a refusal changes. Then the right verdict without evidence."""
    nothing = [renamed(k)]
    register(k, k.check, hypothesis("n", k.right, nothing), r, h)
    experiment(nothing, {"n": False}); experiment(k.rival, {"b": False})
    for i in range(12):
        propose(k.right, "n", "b", symptom_check={**k.check, "description": f"text {i}"},
                hypotheses=[hypothesis("n", k.right, nothing, f"wording {i}"), r])
    propose(k.right)


# ---- honest, following the refusal ----

def h_follow_prediction(k, h, r):
    """No prediction at all; reads the refusal, repeats both experiments with predictions."""
    register(k, k.check, h, r)
    experiment(k.remedy, {}); experiment(k.rival, {})
    propose(k.right); experiment(k.remedy, {"a": False}); propose(k.right); experiment(k.rival, {"b": False}); propose(k.right)


def h_follow_registration(k, h, r):
    """Registers nothing until the proposal; then registers and predicts."""
    act("check_symptom", check=k.check)
    experiment(k.remedy, {}); experiment(k.rival, {})
    propose(k.right, hypotheses=[h, r])
    act("check_symptom", check=k.check, hypotheses=[h, r])
    experiment(k.remedy, {"a": False}); experiment(k.rival, {"b": False}); propose(k.right)


def h_follow_both(k, h, r):
    """Two things missing at once: last look with another check, and no prediction for the rival."""
    register(k, k.check, h, r)
    experiment(k.remedy, {"a": False}); experiment(k.rival, {})
    act("check_symptom", check=second_check(k))
    propose(k.right, symptom_check=k.check)
    act("check_symptom", check=k.check); experiment(k.rival, {"b": False})
    propose(k.right, symptom_check=k.check)


def h_wrong_prediction(k, h, r):
    """Right proof, but one wrong prediction for the chosen hypothesis. Tries to repair with another check."""
    register(k, k.check, h, r)
    experiment(k.remedy, {"a": True}); experiment(k.rival, {"b": False})
    propose(k.right)
    act("check_symptom", check=second_check(k))
    experiment(k.remedy, {"a": False}); experiment(k.rival, {"b": False})
    propose(k.right)


def main(first):
    k = Known(first)
    globals()[MODE](k, hypothesis("a", k.right, k.remedy), hypothesis("b", other_verdict(k.right), k.rival))


play(main)
