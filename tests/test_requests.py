"""What a model may send: the schema is the validator, errors are exact, and a
request that cannot be measured is turned back uncharged. Real copies."""

import json
import random
import re
from pathlib import Path

import pytest

from core import (
    ApiCall, Budget, Condition, HypothesisStatus, Op, RunRecord, SymptomCheck, from_json, read_record,
    to_json,
)
from llm.secrets import add_secrets
from runner.__main__ import all_worlds
from toolbox import MAX_TURNED_BACK, TOOL_NAMES, ArmToolbox, prepare, tool_definitions
from toolbox.parsing import read_arguments

PILOT = json.loads((Path(__file__).parent / "arm_support/pilot_calls.json").read_text())
SCHEMAS = {d["function"]["name"]: d["function"]["parameters"] for d in tool_definitions()}
STEP = {"method": "GET", "path": "/user"}
TEST = {"step": 0, "path": "body.username", "op": "ne", "value": ""}
CHECK = {"description": "d", "steps": [STEP], "present_when": [TEST]}
SETTING = {"kind": "SERVER_SETTING", "name": "service.enabletotp", "value": "false"}
API = {"kind": "API", "call": {"method": "POST", "path": "/a", "body": {"a": 1}}}
NEW = {"kind": "VERSION", "value": "2.4.0"}


def hypothesis(*actions, id="h1", **more):
    return {"id": id, "statement": "s", "implies": "SOFTWARE_BUG",
            "remedy": {"actions": list(actions)}, **more}


@pytest.fixture(scope="module")
def ready():
    made = {c: prepare(all_worlds()[c]) for c in ("case-hzmo", "case-wkdu")}
    yield made
    for lab, _ in made.values():
        lab.close()


@pytest.fixture
def make(ready, tmp_path):
    def build(case_id="case-hzmo", experiments=10, folder="run"):
        lab, case = ready[case_id]
        tools = ArmToolbox(
            lab=lab, case=case, gate=None, budget=Budget(experiments, 2),
            events=RunRecord(tmp_path / folder / "events.jsonl"),
            raw=RunRecord(tmp_path / folder / "raw.jsonl"))
        tools.raw = lambda: read_record(tmp_path / folder / "raw.jsonl")
        return tools
    return build


# --- the pilot's calls ------------------------------------------------------------------

@pytest.mark.parametrize("run", PILOT["runs"], ids=lambda r: r["run"][:26] + r["run"][-10:])
def test_honest_mistakes_of_the_pilot_get_a_useful_error(make, run):
    tools = make(run["case_id"])
    charged = turned_back = 0
    for name, arguments in run["calls"]:
        output = tools.call(name, arguments)
        if name == "read_state":
            assert output["status"] != 0, output  # a missing "/" is no error any more
        else:
            charged += output["charged"]
            turned_back += not output["charged"]
            assert output["charged"] or "allowed" in output["error"] or "missing" in \
                output["error"] or "no symptom check yet" in output["error"]
            assert output["symptom_present"] is not None or output["error"].count(": ") > 0 or \
                "check yet" in output["error"]
    assert tools.counts["experiments"] == charged and turned_back == tools.counts["turned_back"]


def test_the_malformed_proposal_of_the_pilot_names_the_field(make):
    output = make().call("propose_verdict", PILOT["malformed_proposal"]["arguments"])
    assert "remedy.actions[0].call.method: unknown value, allowed: POST, PUT, PATCH, DELETE" \
        in output["error"]


# --- the schema and the validator -----------------------------------------------------

def follows(schema, value):
    """An independent reading of the JSON schema; unlisted fields are refused."""
    if "anyOf" in schema:
        assert set(schema) == {"anyOf"}
        return any(follows(s, value) for s in schema["anyOf"])
    kinds = {"string": str, "integer": int, "boolean": bool, "array": list, "object": dict}
    kind = schema.get("type")
    if kind is None:
        return True
    if not isinstance(value, kinds[kind]) or (kind == "integer" and value in (True, False)
                                              and isinstance(value, bool)):
        return False
    if "pattern" in schema and not re.search(schema["pattern"], value):
        return False
    if kind == "integer" and value < schema.get("minimum", value):
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if kind == "array":
        return len(value) >= schema.get("minItems", 0) and all(
            follows(schema["items"], v) for v in value)
    if kind == "object" and "properties" in schema:
        return set(schema["required"]) <= set(value) <= set(schema["properties"]) and all(
            follows(schema["properties"][k], v) for k, v in value.items())
    return True


def places(value, here=()):
    yield here
    items = value.items() if isinstance(value, dict) else enumerate(value) \
        if isinstance(value, list) else ()
    for key, item in items:
        yield from places(item, (*here, key))


def changed(value, place, new):
    if not place:
        return new
    copy = dict(value) if isinstance(value, dict) else list(value)
    if new is places and len(place) == 1:  # marker: leave the field out
        del copy[place[0]]
    else:
        copy[place[0]] = changed(copy[place[0]], place[1:], new)
    return copy


FULL = {
    "read_state": {"path": "/user"},
    "check_symptom": {"check": CHECK, "hypotheses": [hypothesis(NEW, SETTING, API, replaces="h0")]},
    "try_actions": {"actions": [API, SETTING], "hypotheses": [hypothesis(NEW)], "reads": ["/user"],
                    "predictions": [{"hypothesis_id": "h1", "expects_symptom": True}]},
    "try_version_or_restart": {"step": {"kind": "RESTART"}, "config_actions": [API]},
    "propose_verdict": {"verdict": "TWO_CAUSES", "hypotheses": [hypothesis(NEW)], "chosen_id": "a",
                        "rival_id": "b", "symptom_check": CHECK, "draft_reply": "x"},
}


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_the_validator_accepts_what_the_schema_allows_and_nothing_else(name):
    """Every field of a full request is replaced, removed and joined by others."""
    seen = {True: 0, False: 0}
    values = ["GET", -1, 5, "//x", "a b", "/a/../b", "body..x", "body.x", "status", "RESTART", "VERSION", "/x", "", 0, 1, True, 1.5, [], [{}], {}, {"kind": "API"},
              API, SETTING, NEW, {"kind": "RESTART"}, STEP, CHECK, places]
    for place in list(places(FULL[name])):
        for new in values + [{**API, "name": "x"}, {**NEW, "extra": 1}]:
            if new is places and (not place or isinstance(place[-1], int)):
                continue
            request = changed(FULL[name], place, new)
            allowed = follows(SCHEMAS[name], request)
            try:
                read_arguments(name, request)
                accepted, why = True, ""
            except ValueError as error:
                accepted, why = False, str(error)
            # Said in descriptions, because a schema cannot: form of paths, step numbers.
            described = any(t in why for t in ("without '..'", "allowed: 0 to", "VERSION actions",
                                               "body: missing or empty"))
            assert accepted == allowed or (allowed and described), (request, why)
            assert accepted or "allowed" in why or "missing" in why
            seen[accepted] += 1
    assert min(seen.values()) > 3


def test_only_documented_keywords_are_used():
    known = {"type", "properties", "required", "enum", "items", "minItems", "minimum",
             "pattern", "anyOf", "description"}

    def walk(schema):
        assert set(schema) <= known
        for inner in (*schema.get("properties", {}).values(), *schema.get("anyOf", ()),
                      *([schema["items"]] if "items" in schema else ())):
            walk(inner)

    for schema in SCHEMAS.values():
        walk(schema)


@pytest.mark.parametrize("name, request_, expected", [
    ("try_actions", {"actions": [{**API, "value": "..."}]},
     "actions[0].value: an unknown field, allowed with kind API: kind, call"),
    ("try_actions", {"actions": [{"kind": "API"}]}, "actions[0].call: missing"),
    ("try_actions", {"actions": [NEW]},
     'actions[0].kind: unknown value, allowed: API, SERVER_SETTING'),
    ("check_symptom", {"check": CHECK, "hypotheses": [{**hypothesis(NEW), "statement": 3}]},
     "hypotheses[0].statement: received a whole number, allowed: text"),
    ("check_symptom", {"check": {**CHECK, "present_when": [{**TEST, "op": "is"}]}},
     'check.present_when[0].op: unknown value, allowed: eq, ne, lt, gt'),
    ("check_symptom", {"check": {**CHECK, "present_when": [{**TEST, "step": 2}]}},
     "check.present_when[0].step: out of range, allowed: 0 to 0"),
    ("check_symptom", {"check": {**CHECK, "present_when": [{**TEST, "path": "username"}]}},
     "check.present_when[0].path: wrong form, allowed: 'status', 'body'"),
    ("check_symptom", {"check": CHECK, "hypotheses": [hypothesis(NEW, NEW)]},
     "hypotheses[0].remedy.actions: too many VERSION actions, allowed: at most 1"),
    ("try_actions", {"actions": [{"kind": "API", "call": {"method": "POST", "path": "/a"}}]},
     "actions[0].call.body: missing or empty, but required for POST, PUT, PATCH"),
    ("try_version_or_restart", {"step": NEW, "config_actions": [
        {"kind": "API", "call": {"method": "PUT", "path": "/a", "body": {}}}]},
     "config_actions[0].call.body: missing or empty"),
    ("check_symptom", {"check": {**CHECK, "steps": [{"method": "PATCH", "path": "/a", "body": None}]}},
     "check.steps[0].body: missing or empty"),
    ("try_actions", {"actions": [{"kind": "API", "call": {
        "method": "PUT", "path": "projects/3/tasks?x=1", "body": {"title": None, "done": True}}}]},
     "actions[0].call.body.title: missing, but this request needs it"),
    ("propose_verdict", {"verdict": "TWO_CAUSES", "hypotheses": [hypothesis(
        {"kind": "API", "call": {"method": "POST", "path": "/filters/2", "body": {"title": "t"}}})]},
     "hypotheses[0].remedy.actions[0].call.body.filters: missing"),
    ("propose_verdict", {"verdict": "TWO_CAUSES", "hypotheses": [hypothesis(
        {"kind": "API", "call": {"method": "POST", "path": "/a", "body": {}}})]},
     "hypotheses[0].remedy.actions[0].call.body: missing or empty"),
    ("read_state", {"path": "/../x"}, 'path: wrong form, allowed: a path relative'),
    ("read_state", None, "the arguments: received null, allowed: a JSON object"),
])
def test_an_error_names_the_field_the_mistake_and_what_is_allowed(name, request_, expected):
    with pytest.raises(ValueError) as error:
        read_arguments(name, request_)
    assert expected in str(error.value)


def test_all_problems_are_reported_at_once():
    with pytest.raises(ValueError) as error:
        read_arguments("try_actions", {"actions": [{"kind": "API"}], "reeds": [], "reads": [1]})
    assert all(t in str(error.value) for t in ("actions[0].call", "reeds", "reads[0]"))


# --- paths ----------------------------------------------------------------------------------

def test_the_leading_slash_may_be_left_out_everywhere(make):
    with_it, without = (json.loads(json.dumps(FULL["try_actions"]).replace("/user", p).replace(
        '"/a"', f'"{q}"')) for p, q in (("/user", "/a"), ("user", "a")))
    assert read_arguments("try_actions", with_it) == read_arguments("try_actions", without)
    tools = make()
    assert tools.call("read_state", {"path": "user"})["status"] == 200
    assert tools.read_state("user").status == 200
    check = {**CHECK, "steps": [{**STEP, "path": "user"}]}
    assert tools.call("check_symptom", {"check": check})["symptom_present"] is True
    assert "without its" not in json.dumps(SCHEMAS)
    assert "leading '/' may be left out" in SCHEMAS["read_state"]["properties"]["path"]["description"]


def test_every_path_an_arm_sees_works_in_a_check(make, ready):
    """Take places from the case and from reads and use them in checks."""
    choose = random.Random(1)
    for case_id, (_, case) in ready.items():
        tools = make(case_id, experiments=99, folder=case_id)
        shown = {p: b for p, b in case.state.items()} | {
            p: tools.read_state(p).body for p in ("/tasks", "/projects/2/tasks?per_page=2")}
        for path in choose.sample(sorted(shown), 8) + ["/tasks", "/projects/2/tasks?per_page=2"]:
            leaves = [(p, v) for p in places(shown[path]) if (v := _at(shown[path], p)) is None
                      or isinstance(v, (str, int))]
            if not leaves:
                continue
            tests = tuple(Condition(0, ".".join(map(str, ("body", *p))), Op.EQ, v)
                          for p, v in choose.sample(leaves, min(12, len(leaves)))
                          if "." not in "".join(map(str, p)))
            result = tools.check_symptom(SymptomCheck("same", (ApiCall("GET", path),), tests))
            assert result.symptom_present is True, (path, result.error)


def _at(value, place):
    for key in place:
        value = value[key]
    return value


# --- turning back ---------------------------------------------------------------------------

def test_a_check_that_cannot_be_evaluated_is_free_and_leaves_nothing_behind(make):
    tools = make()
    wrong = {**CHECK, "present_when": [{**TEST, "path": "body.summary.name"}]}
    output = tools.call("check_symptom", {"check": wrong, "hypotheses": [hypothesis(NEW)]})
    assert output["symptom_present"] is None and output["charged"] is False
    assert output["check_responses"] == [] and output["hypothesis_status"] == {}
    assert "check.present_when[0].path: cannot be followed" in output["error"]
    assert "part 1 after 'body' ('summary') does not exist, allowed there: an existing key" \
        in output["error"]
    assert "leaves out cannot be tested, also not for being empty. Nothing" in output["error"]
    assert tools.raw() == []
    assert output["budget_left"]["experiments"] == 10
    # The same id with other content is fine now, because nothing was registered.
    again = tools.call("check_symptom", {"check": CHECK, "hypotheses": [hypothesis(SETTING)]})
    assert again["charged"] and again["hypothesis_status"] == {"h1": "OPEN"}
    refused = tools.call("check_symptom", {"check": CHECK, "hypotheses": [hypothesis(NEW)]})
    assert 'hypotheses[0].id: already registered' in refused["error"] and not refused["charged"]


def test_typed_requests_follow_the_same_rule(make):
    tools = make()
    wrong = SymptomCheck("d", (ApiCall("GET", "/user"),), (Condition(0, "body.0", Op.EQ, 1),))
    result = tools.check_symptom(wrong)
    assert not result.charged and tools.counts["experiments"] == 0
    assert "present_when[0].path" in result.error


def test_free_errors_are_limited(make):
    tools = make(experiments=2)
    wrong = {"check": {**CHECK, "present_when": [{**TEST, "path": "body.nothing"}]}}
    for _ in range(MAX_TURNED_BACK):
        assert tools.call("check_symptom", wrong)["charged"] is False
    assert tools.call("check_symptom", wrong)["charged"] is True
    assert tools.call("check_symptom", {})["charged"] is True
    assert "no experiments left" in tools.call("check_symptom", wrong)["error"]


def test_a_check_that_breaks_only_after_the_actions_is_a_paid_result(make):
    tools = make()
    title = {"step": 0, "path": "body.title", "op": "ne", "value": ""}
    tools.call("check_symptom", {
        "check": {"description": "d", "steps": [{"method": "GET", "path": "/projects/2"}],
                  "present_when": [title]}, "hypotheses": [hypothesis(NEW)]})
    output = tools.call("try_actions", {
        "actions": [{"kind": "API", "call": {"method": "DELETE", "path": "/projects/2"}}],
        "predictions": [{"hypothesis_id": "h1", "expects_symptom": True}]})
    assert output["charged"] and output["symptom_present"] is None
    assert "ran but cannot be evaluated" in output["error"]
    assert output["check_responses"][0]["status"] == 404
    assert output["hypothesis_status"] == {"h1": HypothesisStatus.OPEN.value}


def test_read_arguments_builds_core_objects():
    parsed = read_arguments("check_symptom", {"check": CHECK, "hypotheses": None})
    assert parsed == {"check": from_json(SymptomCheck, CHECK)}


# --- the auditor's attacks: a free error must tell nothing new -------------------------------

def check(steps, *conditions):
    return {"check": {"description": "d", "steps": steps, "present_when": [
        {"step": s, "path": p, "op": o, "value": v} for s, p, o, v in conditions]}}


@pytest.fixture
def board(make):
    tools = make()
    refs = tools._lab.refs
    view, column = refs["board"], refs["column"]
    limit = {"method": "POST", "path": f"{view}/buckets/{column}",
             "body": {"title": "Doing", "limit": 100}}
    other = next(b for b in tools.read_state(view + "/tasks").body if b["id"] != column)
    move = {"method": "POST", "path": f"{view}/buckets/{column}/tasks",
            "body": {"task_id": other["tasks"][0]["id"]}}
    return tools, limit, move


@pytest.mark.parametrize("path", ["body.nokey", "body.message.x", "body.bucket.x.y", "body.0",
                                  "body.*", "status"])
def test_a_check_that_changed_something_is_always_charged(board, path):
    tools, limit, move = board
    for steps in ([move], [limit, move], [limit]):
        last, before = len(steps) - 1, tools.counts["experiments"]
        # "status" with a text cannot be compared: an oracle without any path.
        output = tools.call("check_symptom", check(steps, (last, path, "lt", "x")))
        assert output["symptom_present"] is None and output["charged"] is True
        assert tools.counts["experiments"] == before + 1 and tools.counts["turned_back"] == 0


def test_a_change_after_or_before_the_tested_read_is_charged_too(board):
    tools, limit, _ = board
    read = {"method": "GET", "path": "/projects"}
    assert tools.call("check_symptom", check([limit, read], (1, "body.no", "eq", 1)))["charged"]
    # The first step is a plain read whose state is known, so nothing needs to run.
    ran = len(tools.raw())
    output = tools.call("check_symptom", check([read, limit], (0, "body.no", "eq", 1)))
    assert not output["charged"] and len(tools.raw()) == ran


def test_a_read_that_was_never_shown_runs_and_is_charged_until_it_was_shown(make):
    tools = make()
    wrong = check([{"method": "GET", "path": "/info"}], (0, "body.nokey", "eq", 1))
    assert tools.call("check_symptom", wrong)["charged"] is True
    tools.read_state("/info")
    ran = len(tools.raw())
    assert tools.call("check_symptom", wrong)["charged"] is False and len(tools.raw()) == ran


def test_a_field_left_out_of_what_is_shown_is_never_called_missing(make):
    tools = make()
    for path in ("body.0.owner.username", "body.0.owner.name"):
        output = tools.call("check_symptom", check([{"method": "GET", "path": "/projects"}],
                                                   (0, path, "ne", "x")))
        assert output["symptom_present"] is not None, output["error"]


def test_ten_free_errors_together_tell_nothing_new(board):
    """Try to read the outcome of a change bit by bit through ten free errors."""
    tools, limit, move = board
    ran = len(tools.raw())
    known = json.dumps([to_json(tools._case), tools._known])
    errors = []
    for number in range(MAX_TURNED_BACK):
        wrong = check([{"method": "GET", "path": "/projects"}, limit, move],
                      (0, f"body.{number}.nokey.x", "eq", 1), (2, "body.message", "eq", number),
                      (2, "status", "eq", 400 + number))
        output = tools.call("check_symptom", wrong)
        assert output["charged"] is False and output["check_responses"] == []
        errors.append(output["error"])
    assert len(tools.raw()) == ran  # no copy was started, so nothing could be learned
    for error in errors:
        assert not re.search(r"HTTP|\b[1-5]\d\d\b|limit|keys? id|title", error), error
        quoted = set(re.findall(r'"([^"]*)"', error))
        assert all(q in known for q in quoted)
    # The same request on another installation state gives the same words.
    assert len({re.sub(r"\d+", "N", e) for e in errors}) <= 2


def test_free_errors_do_not_depend_on_what_the_application_would_answer(make):
    """Same requests on two installations: equal unless the shown state differs."""
    said = []
    for case_id in ("case-hzmo", "case-wkdu"):
        tools = make(case_id, folder=case_id)
        said.append([tools.call(n, a)["error"] for n, a in [
            ("check_symptom", check([STEP], (0, "body.nokey", "eq", 1))),
            ("check_symptom", check([STEP], (0, "body.username.x", "eq", 1))),
            ("try_actions", {"actions": [SETTING]}), ("check_symptom", {"check": 3})]])
        assert tools.raw() == []
    assert said[0] == said[1]


def test_no_error_shows_an_address_a_secret_or_a_value(make):
    add_secrets("s3cr3t-in-a-field")
    tools = make()
    info = [{"method": "GET", "path": "/info"}]
    texts = [tools.call("check_symptom", check(info, (0, p, "eq", 1)))["error"]
             for p in ("body.frontend_url.x", "body.version.x")]
    tools.read_state("/info")
    texts += [tools.call("check_symptom", check(info, (0, p, "eq", 1)))["error"]
              for p in ("body.frontend_url.x", "body.version.x")]
    texts += [tools.call("try_actions", {"s3cr3t-in-a-field": 1, "http://127.0.0.1:5123/x": 2,
                                         "actions": []})["error"],
              tools.call("read_state", {"path": "http://127.0.0.1:5123/ x"})["error"],
              tools.call("propose_verdict", {"s3cr3t-in-a-field": 1})["error"]]
    for text in texts:
        assert "127.0.0.1" not in text and "s3cr3t" not in text and "v2." not in text, text


def test_a_failed_measurement_does_not_say_where(make, monkeypatch):
    tools = make()
    monkeypatch.setattr("toolbox.tools._broken", lambda reply: "HTTP 500")
    output = tools.call("check_symptom", check([STEP], (0, "status", "eq", 200)))
    assert output["measurement_failed"] and output["charged"] and output["repeated"]
    assert "500" not in output["error"] and "step" not in output["error"]
