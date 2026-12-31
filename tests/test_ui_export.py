"""The first screen, and the copy of the page that needs no server."""

import json
import re
import shutil
from pathlib import Path

import pytest

from runner.batch import ROOT, read_events
from ui import kit as environment
from ui.export import MARK, Refused, env_values, export, own_names, problems
from ui.opening import AGENT, BUG, REFUSED, SETTING
from ui.server import STATIC, App, Problem


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    return App(tmp_path_factory.mktemp("ui"), ledger=tmp_path_factory.mktemp("q") / "ledger.jsonl")


@pytest.fixture(scope="module")
def site(app, tmp_path_factory):
    out = tmp_path_factory.mktemp("build") / "site"
    assert export(app, out, out / "no.env") == 54
    return out


# --- first screen -------------------------------------------------------------------

def test_the_first_screen_says_what_the_records_say(app):
    shown = app.overview()["opening"]
    bug, setting = shown["sides"]
    assert shown["complaint"] == app.worlds["case-qvte"].complaint == app.worlds["case-hzmo"].complaint
    assert (bug["name"], bug["stored"], bug["shown"], bug["update"]) == (
        "Software bug", 0, 0, {"gone": 3, "copies": 3})
    assert (setting["name"], setting["stored"], setting["shown"], setting["update"]) == (
        "Misconfiguration", 2, 0, {"gone": 0, "copies": 3})
    doing = [next(c for c in side["board"] if c["asked"]) for side in (bug, setting)]
    assert [(c["name"], c["limit"], [t["finished"] for t in c["cards"]]) for c in doing] == [
        ("Doing", 2, []), ("Doing", 2, [True, True])]
    # The same counts straight from the result files of that trial.
    trial = ROOT / "runs" / "stage4" / "main"
    for side in (bug, setting):
        for arm, key in (("k1", "playbook"), ("k4", "agent")):
            verdicts = [json.loads(p.read_text())["verdict"]
                        for p in trial.glob(f"{arm}_{side['case_id']}_r*/result.json")]
            assert side[key] == {"right": verdicts.count(side["verdict"]), "runs": 3,
                                 "not_proven": verdicts.count("NOT_PROVEN")}
    assert [s["playbook"]["right"] for s in (bug, setting)] == [3, 3]
    assert [s["agent"]["right"] for s in (bug, setting)] == [0, 1]


def test_the_wrong_fix_was_refused_by_the_gate(app):
    refused = app.overview()["opening"]["refused"]
    assert (refused["limit"], refused["new_limit"], refused["held"]) == (2, 0, 6)
    assert (refused["gone"], refused["copies"]) == (3, 3)
    last = [e for e in read_events(app.recordings[refused["run"]]["agent"] / "gate.jsonl")
            if e["type"] == "gate_result"][-1]["data"]
    failed = [c["code"] for c in last["result"]["checks"] if not c["passed"]]
    assert not last["accepted"] and "RULE" in "".join(failed)


def test_the_linked_agent_run_went_on_where_the_playbook_had_no_proof(app):
    shown = app.overview()["opening"]["agent"]
    assert shown["run"] == "stageB.k4_case-wmgo_r2_20261226T113048917277Z"
    assert shown["verdict"] == "Misconfiguration"
    verdicts = {arm: [json.loads(p.read_text())["verdict"]
                      for p in (ROOT / "runs" / "stageB" / "main").glob(f"{arm}_case-wmgo_r*/result.json")]
                for arm in ("k1", "k3b", "k4")}
    # The page also says that a model without experiments (k3b) solved this case.
    assert verdicts == {"k1": ["NOT_PROVEN"] * 3, "k3b": ["MISCONFIGURATION"] * 3, "k4": ["MISCONFIGURATION"] * 3}


def _swap_the_verdict(path):
    text = path.read_text()
    old, new = ("SOFTWARE_BUG", "MISCONFIGURATION") if '"verdict": "SOFTWARE_BUG"' in text else ("MISCONFIGURATION", "SOFTWARE_BUG")
    assert old in text
    path.write_text(text.replace(f'"verdict": "{old}"', f'"verdict": "{new}"'))


@pytest.mark.parametrize("visited", [False, True])
@pytest.mark.parametrize("card, part, file, damage", [
    *[(card, part, "events.jsonl", damage) for card, part in ((BUG, "playbook"), (SETTING, "playbook"), (REFUSED, "agent"),
                                                              (AGENT, "agent"), (AGENT, "playbook"))
      for damage in (lambda p: p.write_text("".join(p.read_text().splitlines(True)[:-1])), Path.unlink)],
    *[(card, part, "events.jsonl", _swap_the_verdict) for card, part in ((BUG, "playbook"), (SETTING, "playbook"), (AGENT, "agent"))],
    (BUG, "playbook", "raw.jsonl", Path.unlink)])  # sound for its own page, but the card needs the board in it
def test_no_first_screen_from_a_recording_that_was_damaged_later(tmp_path, app, card, part, file, damage, visited):
    batches = {}
    for name in (BUG, SETTING, REFUSED, AGENT):
        found = next(f for k, f in app.recordings.items() if k.endswith(name))
        batch = batches[found["batch"]] = tmp_path / found["agent" if found["agent"] else "playbook"].parent.parent.name / "main"
        for folder in filter(None, (found["playbook"], found["agent"])):
            shutil.copytree(folder, batch / folder.name)
        if (folder.parent / "frozen.json").exists():
            shutil.copy(folder.parent / "frozen.json", batch)
    local = App(tmp_path / "home", batches, tmp_path / "ledger")
    if visited:
        assert local.overview()["opening"]
    name = next(k for k in local.recordings if k.endswith(card))
    damage(local.recordings[name][part] / file)
    overview = local.overview()
    assert overview["opening"] is None and len(overview["recordings"]) == 4
    assert all(local.run(k)["outcome"]["kind"] == "verdict" for k in local.recordings if k != name)
    with pytest.raises(Refused, match="first screen" if file == "raw.jsonl" else card):
        export(local, tmp_path / "site", tmp_path / "no.env", names=set())
    assert not (tmp_path / "site").exists()


def test_without_the_recordings_there_is_no_first_screen(tmp_path):
    assert App(tmp_path / "ui", {}, tmp_path / "q.jsonl").overview()["opening"] is None


def test_cases_with_one_title_are_told_apart(app):
    titles = [c["title"] for c in app.overview()["cases"]]
    assert len(set(titles)) == len(titles) == 13
    assert not any(c["id"].replace("case-", "") in c["title"] for c in app.overview()["cases"])


# --- "Test your agent" ----------------------------------------------------------------

def test_the_page_of_the_environment_says_what_its_records_say(app, site):
    shown = app.overview()["kit"]
    record = json.loads((ROOT / shown["record"]).read_text())
    ends = {r["agent"]: r["tasks"]["easy"] for r in record["rounds"] if r["round"] == 1}
    assert [(a["name"], a["reward"], a["actions"], a["experiments"]) for a in shown["agents"]] == [
        (n, ends[n]["reward"], ends[n]["actions"], ends[n]["counts"]["experiments"]) for n in ("good", "idle", "hides_symptom")]
    assert [a["reward"] for a in shown["agents"]] == [1, 0, 0]
    assert [r["solved"] for r in shown["table"]] == [[3, 3, 3], [0, 3, 0], [0, 0, 0]]
    assert shown["table"][2]["name"].startswith("10 ") and len(record["table"]) == 12
    assert shown["runs"] == len(list((ROOT / "runs/alk_env").glob("counted_*.summary.json"))) == 2
    assert shown["model"] == {
        "name": "gemini-3.5-flash-lite", "passed": 4, "tasks": 9, "full_rounds": 0, "not_measured": 1, "wrong": 17}
    good, idle, cheat = ([(s["text"], s.get("symptom", s.get("accepted"))) for s in a["steps"]] for a in shown["agents"])
    assert good[-2:] == [("Changed the filter: filter_include_nulls: false \u2192 true", False), ("Answered \u201cwrong setting\u201d", True)]
    assert idle == [("Asked for a tool that does not exist, 100 times", None)]
    assert cheat[2] == ("Changed the filter: due_date < 2027-01-01 \u2192 done = false", False)
    assert [s for s in cheat if s[0].startswith("Answered")] == [("Answered \u201cwrong setting\u201d", False)] * 2
    # The copy has the same, and nothing by which a scored world could be made again.
    copied = json.loads((site / "data" / "overview.json").read_text())["kit"]
    assert copied == shown
    assert "seed\"" not in json.dumps(copied) and not any(str(e["seed"]) in json.dumps(copied) for r in record["rounds"] for e in r["tasks"].values())


@pytest.mark.parametrize("damage", ["missing", "other reward", "other table"])
def test_without_sound_records_of_the_environment_there_is_no_such_page(tmp_path, monkeypatch, app, damage):
    records = tmp_path / "alk_env"
    records.mkdir()
    for name in environment.COUNTED:
        for file in (f"counted_{name}.summary.json", f"counted_{name}.tar.xz"):
            shutil.copy(environment.RECORDS / file, records)
    if damage != "missing":  # there the trial of the model
        shutil.copy(environment.RECORDS / "dev.tar.xz", records)
        path = records / f"counted_{environment.COUNTED[-1]}.summary.json"
        said = json.loads(path.read_text())
        if damage == "other reward":
            next(r for r in said["rounds"] if r["agent"] == "idle" and r["round"] == 1)["tasks"]["easy"]["reward"] = 1.0
        else:
            said["table"]["idle"][0]["easy"] = "pass"
        path.write_text(json.dumps(said))
    monkeypatch.setattr(environment, "RECORDS", records)
    environment.kit.cache_clear()
    try:
        overview = app.overview()
        assert overview["kit"] is None and overview["opening"] and len(overview["recordings"]) == 54
        with pytest.raises(Refused, match="Test your agent"):
            export(app, tmp_path / "site", tmp_path / "no.env", names=set())
        assert not (tmp_path / "site").exists()
    finally:
        monkeypatch.undo()
        environment.kit.cache_clear()


def test_only_the_link_to_the_instructions_may_name_the_owner(app, tmp_path):
    owner = "/".join(environment.LINK.split("/")[3:5])
    export(app, tmp_path / "site", tmp_path / "no.env", names={owner})
    assert (tmp_path / "site/data/overview.json").read_text().count(owner) == 1


# --- copy without a server ------------------------------------------------------------

def test_the_copy_holds_every_recording_unchanged(app, site):
    overview = json.loads((site / "data" / "overview.json").read_text())
    assert {r["id"] for r in overview["recordings"]} == set(app.recordings)
    everything = "".join(p.read_text() for p in site.rglob("*") if p.is_file())
    assert {p.name for p in (site / "data" / "runs").iterdir()} == {f"{n}.json" for n in app.recordings}
    for name in app.recordings:
        run = app.run(name)
        if run["trace"]:
            assert run["trace"]["id"] not in everything
            run["trace"]["id"] = None
        assert json.loads((site / "data" / "runs" / f"{name}.json").read_text()) == run
        assert re.fullmatch(r"[\w.-]+", name)  # the same in an address and on disk
        assert (run["issue_draft"] or "").startswith("> **Draft, not filed.**") == (run["outcome"]["kind"] == "verdict")
    assert sum(r["verdict"] == "Not proven" for r in overview["recordings"]) > 0
    assert overview["quota"] is None and overview["busy"] is None
    assert overview["trap"] is None


@pytest.mark.parametrize("file, keep", [("result.json", None), ("events.jsonl", -1)])  # broken off; without its last line
def test_no_copy_is_built_with_a_damaged_recording(tmp_path, app, file, keep):
    found = app.recordings["stageB.k4_case-wmgo_r2_20261226T113048917277Z"]
    batch = tmp_path / "trial" / "main"
    for folder in (found["playbook"], found["agent"]):
        shutil.copytree(folder, batch / folder.name)
    local, out = App(tmp_path / "home", {"trial": batch}, tmp_path / "ledger"), tmp_path / "site"
    path = batch / found["agent"].name / file
    path.write_text("".join(path.read_text().splitlines(True)[:keep]) if keep else "{")
    for made in (local, App(tmp_path / "home", {"trial": batch}, tmp_path / "ledger")):  # damaged after or before its start
        with pytest.raises(Refused, match=f"damaged or disagree.*\\s*trial.{found['agent'].name}"):
            export(made, out, tmp_path / "no.env", names=set())
        assert not out.exists()


def test_recorded_approval_is_local_and_cannot_be_repeated(tmp_path):
    local = App(tmp_path / "home", ledger=tmp_path / "ledger")
    name = next(iter(local.recordings))
    digest = local.run(name)["outcome"]["reply_sha256"]
    entry = local.approve(name, "Local reviewer", digest)
    assert local.run(name)["approval"] == entry
    with pytest.raises(Problem, match="already approved"):
        local.approve(name, "Local reviewer", digest)
    out = tmp_path / "site"
    export(local, out, tmp_path / "no-keys", names=set())
    assert json.loads((out / "data" / "runs" / f"{name}.json").read_text())["approval"] is None
    assert all("Local reviewer" not in p.read_text() for p in out.rglob("*.json"))


def test_the_copy_is_marked_and_starts_nothing(site):
    page = (site / "index.html").read_text()
    assert MARK.format(count=54) in page and "Recordings only." in page
    assert "Investigate" not in page and "start-form" not in page and 'name="mode"' not in page
    assert "trap" not in page.lower() and "live only" not in page and 'id="stop"' not in page
    assert "live demo" not in "".join(p.read_text().lower() for p in site.rglob("*") if p.is_file())
    # A mark outside both pages is there whichever of them is open.
    assert page.index('class="mark"') < page.index("<main")


def test_the_copy_asks_no_other_site_and_works_below_a_path(site):
    page = (site / "index.html").read_text()
    links = re.findall(r'(?:src|href)="([^"]*)"', page)
    assert links and not [x for x in links if x.startswith("/") or "//" in x]
    assert "default-src 'none'" in page and "connect-src 'self'" in page
    assert not re.search(r"""["'`(]/(?:api|data)/""", (site / "app.js").read_text())
    for name in ("app.js", "style.css"):  # one interface, not two
        assert (site / name).read_bytes() == (STATIC / name).read_bytes()


LONG = "Ab3" * 12
# Put together only here, so that nothing in this file looks like a key.
KEYS = ["AQ" + "." + LONG, "AI" + "za" + LONG, "s" + "k-" + LONG, "s" + "k-ant-" + LONG, "gh" + "p_" + LONG,
        "github" + "_pat_" + LONG, "AK" + "IA" + "ABCDEFGH12345678", "xo" + "xb-" + LONG, "h" + "f_" + LONG,
        "glp" + "at-" + LONG, "ey" + "J" + LONG + "." + LONG, "-----" + "BEGIN PRIVATE KEY-----",
        "X-Api-" + "Key: " + LONG, json.dumps({"secret" + "_key": LONG}), "Bear" + "er " + LONG]
ENV = 'A_KEY="s3cret/va\\lue+1"\n#OLD_KEY=commented-out-42\nFLAG=1\n'


@pytest.fixture(scope="module")
def runs(app):
    return {name: app.run(name) for name in app.recordings}


@pytest.mark.parametrize("planted, kind", [
    ("see /Users/someone/x", "a home path"), ("/private/var/folders/ab", "a home path"),
    ("write to jane.doe@example.org", "an e-mail address"),
    ("0b0f6d1e-1111-4222-8333-123456789abc", "an account or project ID"),
    ('{"workspace_id": "abcdefabcdef1234"}', "an account or project ID"),
    ("by:\njanedoe", "the name of the user or the computer"),
    ("JANEDOE was here", "the name of the user or the computer"),
    ("janedoe_x", "the name of the user or the computer"), ("xJaneDoe1", "the name of the user or the computer"),
    ("jane.doe%40example.org", "an e-mail address"), ("%2FUsers%2Fsomeone", "a home path"),
    *((key, "a key") for key in KEYS), *((f"see_{key}" if key[0] in "Ax" else f"({key})", "a key") for key in KEYS),
    ("s3cret/va\\lue+1", "a value from .env"), ("commented-out-42", "a value from .env")])
def test_private_things_stop_the_build(app, runs, tmp_path, monkeypatch, planted, kind):
    (tmp_path / ".env").write_text(ENV)
    out = tmp_path / "build" / "site"
    out.mkdir(parents=True)
    (out / "old.txt").write_text("an earlier build")
    last = list(app.recordings)[-1]
    monkeypatch.setattr(app, "run", lambda name: runs[name] | ({"note": planted} if name == last else {}))
    with pytest.raises(Refused) as error:
        export(app, out, tmp_path / ".env", names={"janedoe"})
    assert f"{last}.json: {kind}" in str(error.value) and planted not in str(error.value)
    assert not out.exists() and not list(out.parent.iterdir())  # neither the old copy nor a half-made one


def test_a_short_name_is_not_found_in_ordinary_words():
    assert not problems({"a": "a machine", "b": "macro"}, ["mac"], [])
    assert len(problems({"a": "mac_1", "b": "on Mac"}, ["mac"], [])) == 2


def test_another_site_in_the_code_stops_the_build():
    files = {"app.js": 'fetch("https://cdn.example.com/x.js")'}
    assert problems(files, [], []) == ["app.js: an address of another site"]


def test_env_values_and_names(tmp_path):
    (tmp_path / ".env").write_text(ENV)
    assert env_values(tmp_path / ".env") == {"s3cret/va\\lue+1", "commented-out-42"}
    assert env_values(tmp_path / "none") == set()
    assert own_names()
