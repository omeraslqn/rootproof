"""The web page's server and what it shows. The recordings are the raw records of the
finished test; the one live run uses real Vikunja copies and no model."""

import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

import pytest

from runner.batch import ROOT
from runner.issue_draft import issue_draft, read_run
from runner.quota import DAILY_STOP, QuotaLedger
from runner.reply import Names
from ui.export import Refused, export
from ui.server import DAMAGED, FILES, STATIC, TITLES, App, Problem, make_server
from ui.view import CHECKS, VERDICTS, _over, action_text, build, detail_text

BATCHES = {"b": ROOT / "runs" / "stageB" / "main", "a": ROOT / "runs" / "stage4" / "main"}


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    return App(tmp_path_factory.mktemp("ui"), BATCHES, tmp_path_factory.mktemp("q") / "ledger.jsonl")


@pytest.fixture
def app(tmp_path):
    made = App(tmp_path / "ui", {}, tmp_path / "ledger.jsonl")
    yield made
    made.close()


@pytest.fixture
def web(recorded):
    server = make_server(recorded, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def ask(method, path, body=None, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        sent = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}",
                "Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}}
        connection.request(method, path, body if body is None or isinstance(body, str) else json.dumps(body),
                           {k: v for k, v in sent.items() if v is not None})
        reply = connection.getresponse()
        text = reply.read().decode()
        connection.close()
        return reply, text
    ask.address = server.server_address
    yield ask
    server.shutdown()
    server.server_close()


def named(app, part):
    return next(n for n in app.recordings if part in n)


# --- recordings -----------------------------------------------------------------------

def test_every_recording_shows_the_recorded_verdict_and_reply(recorded):
    assert len(recorded.recordings) == 24 + 30
    for name, found in recorded.recordings.items():
        shown = recorded.run(name)
        result = json.loads(((found["agent"] or found["playbook"]) / "result.json").read_text())
        assert shown["kind"] == "recording"
        assert shown["outcome"]["verdict"] == result["verdict"]
        assert shown["outcome"]["reply"] == result["reply"]
        assert (shown["outcome"]["evidence"] is None) == (result["verdict"] == "NOT_PROVEN")
        assert not [i for i in shown["items"] if i["status"] == "running"]


def test_the_models_draft_reply_is_never_returned(recorded):
    drafts = 0
    for name, found in recorded.recordings.items():
        run = recorded.run(name)
        text = json.dumps(run, ensure_ascii=False)  # with the text for the maintainers, which code wrote
        assert "draft_reply" not in text
        assert "draft" not in json.dumps({k: v for k, v in run.items() if k != "issue_draft"}, ensure_ascii=False)
        for folder in filter(None, (found["playbook"], found["agent"])):
            for line in (folder / "events.jsonl").read_text().splitlines():
                event = json.loads(line)
                draft = event["data"].get("unverified_draft_reply") if event["type"] == "proposal" else None
                if draft:
                    drafts += 1
                    assert json.dumps(draft, ensure_ascii=False)[1:-1] not in text
    assert drafts > 20


def test_steps_and_numbers_match_the_record(recorded):
    shown = recorded.run(named(recorded, "k4_case-wmgo_r1"))
    kinds = [i["kind"] for i in shown["items"]]
    calls = [line for i in shown["items"] for line in i["lines"] if line["label"].startswith("Model call")]
    assert len(calls) == 9 == shown["usage"]["model_calls"]
    assert kinds.count("experiment") == 7  # six ran, one was turned back
    assert kinds.count("handover") == 1
    refused, accepted = [i for i in shown["items"] if i["kind"] == "gate"]
    assert (refused["status"], accepted["status"]) == ("refused", "accepted")
    assert [c["code"] for c in refused["checks"] if not c["passed"]] == ["HYPOTHESIS"]
    evidence = shown["outcome"]["evidence"]
    assert evidence["columns"][0] == {"name": "Untouched", "copies": 3, "problem": 3, "goal": 0, "healthy": 3}
    assert evidence["columns"][-1] == {"name": "With the fix", "copies": 3, "problem": 0, "goal": 3, "healthy": 3}
    assert evidence["changes"] == [
        {"what": 'the option "include tasks that have no value set" of the saved filter \u201cThis year\u201d',
         "field": "filter[1].filters.filter_include_nulls", "old": "off", "new": "on"}]
    assert shown["outcome"]["path"] == [
        "Complaint", "Playbook: no proof", "Agent: 6 experiments", "2 claims", "Gate: 1 refused, 1 accepted",
        "Misconfiguration"]
    assert shown["trace"]["confirmed"] and shown["trace"]["target"] == "cloud"


def test_the_playbook_can_decide_alone(recorded):
    shown = recorded.run(named(recorded, "k4_case-dmfo_r1"))
    assert shown["outcome"]["by"] == "playbook" and shown["outcome"]["verdict"] == "SOFTWARE_BUG"
    assert not [i for i in shown["items"] if i["stage"] == "agent"]
    assert shown["usage"]["model_calls"] == 0 and shown["trace"] is None


def test_not_proven_says_what_was_tried(recorded):
    outcome = recorded.run(named(recorded, "k4_case-abzg_r1"))["outcome"]
    assert outcome["kind"] == "verdict" and outcome["evidence"] is None
    assert outcome["open"]["experiments"] == 10 and outcome["open"]["ideas"]


def test_an_idea_that_was_turned_back_does_not_replace_the_registered_one(recorded):
    shown = recorded.run(named(recorded, "k4_case-hudp_r1"))
    turned_back = [i for i in shown["items"] if i["status"] == "turned_back"]
    assert turned_back and all(i["title"].startswith("Asked to") and i["result"].startswith("Not run: ")
                               for i in turned_back)
    texts = {line["text"] for i in shown["items"] for line in i["lines"] if line["label"] == "Idea h1"}
    assert len(texts) == 1


def test_a_run_in_progress_shows_only_what_is_on_disk(recorded, tmp_path):
    """Cut the record anywhere: no verdict, and never more steps than before."""
    source = recorded.recordings[named(recorded, "k1_case-hzmo_r1")]["playbook"]
    lines = (source / "events.jsonl").read_text().splitlines(keepends=True)
    gate = (source / "gate.jsonl").read_text().splitlines(keepends=True)
    seen = 0
    for cut in range(1, len(lines)):
        folder = tmp_path / str(cut)
        folder.mkdir()
        (folder / "events.jsonl").write_text("".join(lines[:cut]) + lines[cut][:20])
        (folder / "gate.jsonl").write_text("".join(gate[:9]))
        shown = build(folder, None)
        assert shown["outcome"] is None and len(shown["items"]) >= seen
        seen = len(shown["items"])
        if json.loads(lines[cut - 1])["type"] == "proposal":
            assert shown["items"][-1]["status"] == "running" and not shown["items"][-1]["checks"]
            assert shown["items"][-1]["copies"] == sum('"type": "gate_copy"' in g for g in gate[:9])


def test_words():
    move = {"kind": "API", "call": {"method": "POST", "path": "/projects/3/views/12/buckets/10/tasks",
                                    "body": {"task_id": 5}}}
    names = Names({})
    assert action_text(move, names) == "move a task to a column"
    names.titles = {("task", 5): "Oil the gate", ("column", 10): "Done"}
    assert action_text(move, names) == "move the task \u201cOil the gate\u201d to the column \u201cDone\u201d"
    put = {"kind": "API", "call": {"method": "PUT", "path": "/labels", "body": None}}
    assert action_text(put, names) == "send the request PUT /labels"
    one = "symptom=True goal=False rule=True healthy=True"
    assert detail_text(f"{one} | {one}").startswith("problem seen on 2 of 2 copies, customer's goal reached on 0 of 2")
    assert detail_text(f"{one} | failed actions [0]") == f"{one} | failed actions [0]"
    from core.types import CheckCode, Verdict
    assert set(CHECKS) == {c.value for c in CheckCode} and set(VERDICTS) == {v.value for v in Verdict}


def test_every_step_is_told_in_plain_lines(recorded):
    """No paths, ids or codes outside the details, and silent refusals say why."""
    silent = 0
    for name in recorded.recordings:
        shown = recorded.run(name)
        for item in shown["items"]:
            assert item["title"], name
            if item["kind"] == "proposal":  # the claim is in the investigator's own words
                continue
            told = f"{item['title']} {item['result'] or ''}"
            assert not re.search(r"\w\[\d|[a-z]_[a-z]|\b[A-Z]+_[A-Z]+\b|hypotheses", told), told
            if item["kind"] in ("experiment", "gate"):
                assert item["result"] or item["status"] == "error", told
            if item["note"] and item["kind"] == "experiment":  # the gate's copies showed the opposite
                assert item["note"].startswith("This is the ") and item["status"] in ("present", "absent")
            elif item["note"]:
                silent += 1
                assert item["status"] == "refused"
    assert silent == 4  # refusals whose feedback leaves out a failed check, counted in the records


def test_every_verdict_comes_with_a_draft_for_the_maintainers(recorded):
    for name, found in recorded.recordings.items():
        run = recorded.run(name)
        if run["outcome"]["kind"] != "verdict":
            assert run["issue_draft"] is None
            continue
        assert run["issue_draft"] == issue_draft(read_run(found["agent"] or found["playbook"]))
        assert run["issue_draft"].startswith("> **Draft, not filed.**")
    page = (STATIC / "app.js").read_text()
    block = page[page.index("function issueDraft"):page.index("function trace(")]
    assert "Draft for the maintainers" in block and "nothing is sent" in block and "writeText(text)" in block
    assert "open:" not in block and "api(" not in block and "href" not in block  # closed; it only copies


def test_every_case_has_a_short_title(recorded):
    assert set(TITLES) == set(recorded.worlds)
    assert max(map(len, TITLES.values())) <= 30  # not cut off; the id beside it tells pairs apart


# --- the server -------------------------------------------------------------------------

def test_it_listens_on_this_computer_only(web):
    assert web.address[0] == "127.0.0.1"


@pytest.mark.parametrize("path", list(FILES))
def test_page_files(web, path):
    reply, text = web("GET", path)
    assert reply.status == 200 and "default-src 'none'" in reply.headers["Content-Security-Policy"]
    assert "http://" not in text and "https://" not in text  # nothing comes from elsewhere


def test_the_page_never_builds_html_from_text():
    script = (STATIC / "app.js").read_text()
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert risky not in script


def test_foreign_requests_are_refused(web, recorded):
    before = list(recorded.live.iterdir())
    body = {"case_id": "case-dmfo", "mode": "playbook"}
    for headers in ({"Origin": "http://evil.example"}, {"Origin": None}, {"Origin": "null"},
                    {"Host": "evil.example", "Origin": "http://evil.example"}):
        for path in ("/api/start", "/api/approve", "/api/stop"):
            assert web("POST", path, body, **headers)[0].status == 403
    assert web("POST", "/api/start", body, Content_Type="text/plain")[0].status == 415
    assert web("GET", "/api/overview", Host="evil.example")[0].status == 403
    assert web("GET", "/", Host="evil.example")[0].status == 403
    assert list(recorded.live.iterdir()) == before


def test_bad_requests(web):
    assert web("POST", "/api/start", "{")[0].status == 400
    assert web("POST", "/api/start", "[]")[0].status == 400
    assert web("POST", "/api/start", "x" * 20_000)[0].status == 413
    assert web("POST", "/api/start", {"case_id": "../x", "mode": "full"})[0].status == 400
    assert web("POST", "/api/start", {"case_id": "case-dmfo", "mode": "k2"})[0].status == 400
    assert web("GET", "/api/run?id=../../.env")[0].status == 404
    assert web("GET", "/../../.env")[0].status == 404


def test_approval_is_recorded_and_bound_to_the_shown_reply(web, recorded):
    name = named(recorded, "k4_case-wmgo_r1")
    sha = json.loads(web("GET", f"/api/run?id={name}")[1])["outcome"]["reply_sha256"]
    good = {"run": name, "approved_by": " Ada  Lee ", "reply_sha256": sha}
    assert web("POST", "/api/approve", {**good, "approved_by": " "})[0].status == 400
    assert web("POST", "/api/approve", {**good, "reply_sha256": "0" * 64})[0].status == 409
    assert web("POST", "/api/approve", {**good, "run": "nothing"})[0].status == 404
    file = recorded.home / "approvals.jsonl"
    assert not file.exists()
    assert web("POST", "/api/approve", good)[0].status == 200
    entry = json.loads(file.read_text())
    assert entry["approved_by"] == "Ada Lee" and entry["sent"] is False and entry["source"] == "recording"
    file.unlink()


@pytest.mark.parametrize("start", ["k1_case-qvte_r1", "k4_case-dmfo_r1"])
def test_a_conflicting_end_cannot_be_shown_or_approved(tmp_path, recorded, start):
    found = recorded.recordings[named(recorded, start)]
    batch = tmp_path / "trial" / "main"
    for source in filter(None, [found["playbook"], found["agent"]]):
        shutil.copytree(source, batch / source.name)
        shutil.copy(source.parent / "frozen.json", batch)  # says whether the playbook ran first
    local = App(tmp_path / "home", {"trial": batch}, tmp_path / "ledger")
    name = named(local, start)
    outcome = local.run(name)["outcome"]
    assert outcome["verdict"] == "SOFTWARE_BUG"
    path = (local.recordings[name]["agent"] or local.recordings[name]["playbook"]) / "events.jsonl"
    events = [json.loads(line) for line in path.read_text().splitlines()]
    events[-1]["data"]["verdict"] = "MISCONFIGURATION"
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    shown = local.run(name)
    assert shown["outcome"]["kind"] == "no_result" and shown["issue_draft"] is None
    with pytest.raises(Problem, match="no reply"):
        local.approve(name, "Reviewer", outcome["reply_sha256"])
    reopened = App(local.home, {"trial": batch}, tmp_path / "ledger")
    assert [(r["id"], r["verdict"]) for r in reopened.overview()["recordings"]] == [(name, DAMAGED)]


def _spoil(folder, file, how):
    path = folder / file
    if how == "gone":
        path.unlink()
    elif isinstance(how, str):
        path.write_text(how)
    else:
        events = [json.loads(line) for line in path.read_text().splitlines()]
        how(events)
        path.write_text("".join(json.dumps(e) + "\n" for e in events))


@pytest.mark.parametrize("arm, file, how", [
    *[(arm, file, how) for arm in ("agent", "playbook") for file in ("events.jsonl", "result.json", "replay.json", "gate.jsonl")
      for how in ("gone", "{", "[]\n")],
    ("agent", "events.jsonl", lambda e: e[0]["data"].update(arm="k3b")),
    ("agent", "events.jsonl", lambda e: e[0]["data"].update(case_id="case-qvte")),
    ("agent", "events.jsonl", lambda e: e[0]["data"].pop("route")),
    ("agent", "events.jsonl", lambda e: e[0]["data"]["route"].update(playbook_run="k1_other")),
    ("agent", "events.jsonl", lambda e: e[-1]["data"].update(status="crashed")),
    ("agent", "events.jsonl", lambda e: e[0].pop("ts")),
    ("playbook", "events.jsonl", lambda e: e[0].pop("ts")),
    ("playbook", "events.jsonl", lambda e: e[-1]["data"].update(verdict="SOFTWARE_BUG")),
])
def test_a_damaged_recording_stays_listed_without_a_verdict(tmp_path, recorded, arm, file, how):
    batch, found = tmp_path / "trial" / "main", recorded.recordings[named(recorded, "k4_case-wmgo_r2")]
    sound = recorded.recordings[named(recorded, "k4_case-wmgo_r1")]
    for run in (found, sound):
        for source in (run["playbook"], run["agent"]):
            shutil.copytree(source, batch / source.name)
    shutil.copy(found["agent"].parent / "frozen.json", batch)
    _spoil(batch / found[arm].name, file, how)
    app = App(tmp_path / "home", {"trial": batch}, tmp_path / "ledger")
    name = f"trial.{found['agent'].name}"
    listed = {r["id"]: r for r in app.overview()["recordings"]}
    assert {k: r["verdict"] for k, r in listed.items()} == {f"trial.{sound['agent'].name}": "Misconfiguration", name: DAMAGED}
    assert (listed[name]["case_id"], listed[name]["repeat"], listed[name]["started"][:10]) == ("case-wmgo", 2, "2026-12-26")
    assert name not in app.recordings  # so neither the opening page nor the export can use it
    shown = app.run(name)
    assert shown["outcome"]["name"] == DAMAGED and shown["state"] == "failed"
    assert (shown["items"], shown["issue_draft"], shown["approval"]) == ([], None, None)
    assert "reply" not in shown["outcome"] and "verdict" not in shown["outcome"]
    with pytest.raises(Problem, match="no reply"):
        app.approve(name, "Reviewer", "")


def _half_a_last_line(folder):
    path = folder / "events.jsonl"
    path.write_text(path.read_text()[:-40])


LATER = {"no end": lambda run: _spoil(run, "events.jsonl", lambda e: e.pop()), "half a line": _half_a_last_line,
         "no events": lambda run: _spoil(run, "events.jsonl", "gone"), "result": lambda run: _spoil(run, "result.json", "{"),
         "no result": lambda run: _spoil(run, "result.json", "gone"), "no folder": shutil.rmtree}


@pytest.mark.parametrize("how", LATER)
@pytest.mark.parametrize("start, part", [("k1_case-qvte_r1", "playbook"), ("k4_case-wmgo_r2", "agent"), ("k4_case-wmgo_r2", "playbook")])
def test_a_recording_damaged_later_is_not_shown_approved_or_exported(recorded, tmp_path, start, part, how):
    found, batch = recorded.recordings[named(recorded, start)], tmp_path / "trial" / "main"
    for source in filter(None, [found["playbook"], found["agent"]]):
        shutil.copytree(source, batch / source.name)
    shutil.copy(found["playbook"].parent / "frozen.json", batch)
    local = App(tmp_path / "home", {"trial": batch}, tmp_path / "ledger")
    name = named(local, start)
    sound = local.run(name)["outcome"]
    assert sound["kind"] == "verdict"
    LATER[how](batch / found[part].name)
    shown = local.run(name)
    assert shown["outcome"]["name"] == DAMAGED and shown["state"] == "failed"
    assert (shown["items"], shown["issue_draft"], shown["approval"]) == ([], None, None)
    with pytest.raises(Problem, match="no reply"):
        local.approve(name, "Reviewer", sound.get("reply_sha256"))
    with pytest.raises(Refused, match=re.escape(name)):
        export(local, tmp_path / "site", tmp_path / "no.env", names=set())
    assert not (tmp_path / "site").exists()


@pytest.mark.parametrize("how", LATER)
def test_a_live_run_with_a_damaged_playbook_part_has_no_verdict(app, recorded, how):
    found = recorded.recordings[named(recorded, "k4_case-wmgo_r2")]
    name = "ui-20260101T000000Z-case-wmgo"
    for source in (found["playbook"], found["agent"]):
        shutil.copytree(source, app.live / name / source.name)
    (app.live / name / "request.json").write_text(json.dumps(
        {"case_id": "case-wmgo", "mode": "full", "started": "2026-01-01T00:00:00+00:00"}))
    (app.live / name / "worker.json").write_text('{"state": "done", "model_available": true}')
    sound = app.run(name)["outcome"]
    assert sound["kind"] == "verdict"
    LATER[how](app.live / name / found["playbook"].name)
    shown = app.run(name)
    assert shown["outcome"]["name"] == DAMAGED and shown["issue_draft"] is None
    assert [r["verdict"] for r in app.overview()["recordings"]] == [DAMAGED]
    with pytest.raises(Problem, match="no reply"):
        app.approve(name, "Reviewer", sound["reply_sha256"])


@pytest.mark.parametrize("start", ["k1_case-qvte_r1", "k4_case-wmgo_r2"])
def test_a_going_run_without_an_end_is_no_damage(app, recorded, monkeypatch, start):
    found = recorded.recordings[named(recorded, start)]
    going = f"ui-20260101T000000Z-{found['case_id']}"
    for source in filter(None, [found["playbook"], found["agent"]]):
        shutil.copytree(source, app.live / going / source.name)
    _spoil(app.live / going / source.name, "events.jsonl", lambda e: e.pop())
    (app.live / going / "request.json").write_text(json.dumps(
        {"case_id": found["case_id"], "mode": "full" if found["agent"] else "playbook", "started": "2026-01-01T00:00:00+00:00"}))
    monkeypatch.setattr(app, "busy", lambda: going)
    shown = app.run(going)
    assert shown["outcome"] is None and shown["state"] == "running" and shown["items"]


@pytest.mark.parametrize("file, how", [
    ("request.json", ""), ("request.json", "{}"), ("worker.json", "{"), ("run/events.jsonl", "[]\n"),
    ("run/events.jsonl", lambda e: e[-1]["data"].pop("seconds")), ("run/result.json", "{")])
def test_one_damaged_live_run_does_not_close_the_page(app, recorded, file, how):
    source = recorded.recordings[named(recorded, "k1_case-qvte_r1")]["playbook"]
    good, bad = "ui-20260101T000000Z-case-qvte", "ui-20260102T000000Z-case-qvte"
    for name in (good, bad):
        shutil.copytree(source, app.live / name / source.name)
        (app.live / name / "request.json").write_text(json.dumps(
            {"case_id": "case-qvte", "mode": "playbook", "started": "2026-01-01T00:00:00+00:00"}))
        (app.live / name / "worker.json").write_text('{"state": "done", "model_available": true}')
    _spoil(app.live / bad, file.replace("run/", f"{source.name}/"), how)
    listed = app.overview()["recordings"]
    assert [(r["id"], r["verdict"], r["case_id"], r.get("damaged", False)) for r in listed] == [
        (good, "Software bug", "case-qvte", False), (bad, DAMAGED, "case-qvte", True)]
    shown = app.run(bad)
    assert shown["outcome"]["name"] == DAMAGED and shown["issue_draft"] is None and shown["approval"] is None
    with pytest.raises(Problem, match="no reply"):
        app.approve(bad, "Reviewer", "")


def test_a_damaged_trap_run_is_listed_with_the_traps(app):
    folder = app.live / "ui-20260101T000000Z-case-trap"
    folder.mkdir()
    (folder / "request.json").write_text("")
    overview = app.overview()
    assert [(r["result"], r["outcome"]) for r in overview["trap"]["runs"]] == [(DAMAGED, None)]
    assert overview["recordings"] == []


def test_a_half_written_file_of_a_going_run_is_no_damage(app, monkeypatch):
    name = "ui-20260101T000000Z-case-qvte"
    (app.live / name).mkdir()
    (app.live / name / "request.json").write_text("{")
    monkeypatch.setattr(app, "busy", lambda: name)
    with pytest.raises(ValueError):
        app.run(name)


def test_a_live_run_waits_for_the_result_file(app, recorded, monkeypatch):
    name = "ui-20260101T000000Z-case-qvte"
    folder = app.live / name
    source = recorded.recordings[named(recorded, "k1_case-qvte_r1")]["playbook"]
    target = folder / source.name
    shutil.copytree(source, target)
    (folder / "request.json").write_text(json.dumps(
        {"case_id": "case-qvte", "mode": "playbook", "started": "2026-01-01T00:00:00+00:00"}))
    monkeypatch.setattr(app, "busy", lambda: name)
    result = target / "result.json"
    result.write_text("{")
    shown = app.run(name)
    assert shown["state"] == "running" and shown["outcome"] is None and shown["issue_draft"] is None
    with pytest.raises(Problem, match="no reply"):
        app.approve(name, "Reviewer", "")
    shutil.copyfile(source / "result.json", result)
    assert app.run(name)["outcome"]["verdict"] == "SOFTWARE_BUG"


# --- live runs -----------------------------------------------------------------------------

def test_without_enough_quota_the_agent_is_not_started(app):
    QuotaLedger(app.ledger.path).set_console_count(DAILY_STOP - 30, "test")
    with pytest.raises(Problem, match="Not enough free model requests"):
        app.start("case-wmgo", "full")
    assert not list(app.live.iterdir())


def test_a_handover_that_the_quota_refused_is_told(app, recorded):
    name = "ui-20260101T000000Z-case-abzg"
    folder = app.live / name
    folder.mkdir()
    (folder / "request.json").write_text(json.dumps(
        {"case_id": "case-abzg", "mode": "full", "started": "2026-01-01T00:00:00+00:00"}))
    source = recorded.recordings[named(recorded, "k4_case-abzg_r1")]["playbook"]
    shutil.copytree(source, folder / source.name)
    (folder / "worker.json").write_text('{"state": "done", "model_available": false}')
    shown = app.run(name)
    assert shown["state"] == "finished" and "The agent was not started" in shown["note"]
    assert shown["outcome"]["by"] == "playbook" and shown["outcome"]["verdict"] == "NOT_PROVEN"


def test_a_crashed_worker_is_no_verdict(app):
    folder = app.live / "ui-20260101T000000Z-case-abzg"
    folder.mkdir()
    (folder / "request.json").write_text(json.dumps(
        {"case_id": "case-abzg", "mode": "full", "started": "2026-01-01T00:00:00+00:00"}))
    shown = app.run(folder.name)
    assert shown["state"] == "failed" and shown["outcome"]["kind"] == "no_result" and shown["outcome"]["detail"]


def test_live_run_without_a_model(app):
    name = app.start("case-dmfo", "playbook")
    with pytest.raises(Problem, match="still going"):
        app.start("case-dmfo", "playbook")
    seen, limit = [], time.monotonic() + 90
    while (shown := app.run(name))["state"] == "running" and time.monotonic() < limit:
        seen.append(len(shown["items"]))
        assert shown["outcome"] is None
        time.sleep(0.2)
    assert seen == sorted(seen) and len(set(seen)) > 2  # it really could be watched
    assert shown["state"] == "finished" and shown["outcome"]["verdict"] == "SOFTWARE_BUG"
    assert shown["usage"]["model_calls"] == 0
    app._worker.wait(30)
    assert app.busy() is None
    entry = app.approve(name, "Ada", shown["outcome"]["reply_sha256"])
    assert entry["source"] == "live" and app.run(name)["approval"] == entry
    with pytest.raises(Problem, match="already approved"):
        app.approve(name, "Ada", shown["outcome"]["reply_sha256"])


# --- the trap that a person sets ---------------------------------------------------------------

CHOICE = {"cause": "setting", "limit": 1, "tasks": ["Zebra crossing", "Order lunch", "Print badges"]}


def test_a_trap_is_revealed_only_after_the_verdict(app, temp):
    name = app.start_trap(CHOICE)
    group, folder = group_of(app), app.live / name
    commands = subprocess.run(["/bin/ps", "-axwwo", "pgid=,ppid=,command="], capture_output=True, text=True).stdout
    mine = [c for c in commands.splitlines() if c.split()[0] == str(group) or name in c]
    assert len(mine) >= 2 and not [c for c in mine if "Zebra" in c or "setting" in c or "cause" in c]
    seen, limit = 0, time.monotonic() + 90
    while (shown := app.run(name))["state"] == "running" and time.monotonic() < limit:
        seen += 1
        assert shown["reveal"] is None and shown["outcome"] is None
        assert "wrong setting" not in json.dumps(shown) and shown["case_id"] == "case-trap"
        for file in ("request.json", "worker.log"):
            text = (folder / file).read_text()
            assert "Zebra" not in text and "setting" not in text.lower() and "limit" not in text
        time.sleep(0.1)
    assert seen > 5 and shown["state"] == "finished"
    app._worker.wait(30)
    shown = app.run(name)
    assert shown["reveal"] | {"note": ""} == {
        "outcome": "right", "hidden": "a wrong setting", "expected": "Misconfiguration", "limit": 1,
        "tasks": CHOICE["tasks"], "note": ""}
    assert shown["outcome"]["verdict"] == "MISCONFIGURATION" and shown["usage"]["model_calls"] == 0
    assert not left_of(group) and not list(temp.iterdir())
    assert shown["outcome"]["evidence"]["changes"] == []  # the page then says that no setting is changed
    trap = app.overview()["trap"]
    assert "hint at the cause" in trap["address"]  # said openly; only the explanation is folded
    note = trap["address_more"]
    assert "address" in note and "4 of 4" in note and "blind" not in note
    overview = app.overview()  # kept apart from the runs of the prepared cases
    assert overview["recordings"] == [] and [r["outcome"] for r in overview["trap"]["runs"]] == ["right"]


@pytest.mark.parametrize("change, said", [
    ({"tasks": ["A", "B"]}, "needs at least 3 tasks"), ({"cause": "x"}, "cause must be"),
    ({"limit": 9}, "from 1 to 5"), ({"tasks": ["A", "a", "<b>"]}, "same name"), ({"more": 1}, "exactly three")])
def test_a_trap_that_cannot_be_built_is_not_started(web, recorded, change, said):
    before = list(recorded.live.iterdir())
    reply, text = web("POST", "/api/trap", CHOICE | change)
    assert reply.status == 400 and said in json.loads(text)["error"]
    assert list(recorded.live.iterdir()) == before
    assert web("POST", "/api/trap", "[" * 9_000)[0].status == 400  # nested too deeply
    assert web("POST", "/api/trap", CHOICE, Origin="http://example.org")[0].status == 403


@pytest.mark.parametrize("outcome", ["not_proven", "wrong"])
def test_a_trap_that_was_not_solved_is_shown_as_plainly(app, outcome):
    source = ROOT / "runs" / "trap" / "set1" / "run1" / "11"  # really ended without proof
    folder = app.live / "ui-20260101T000000Z-case-trap"
    shutil.copytree(source, folder / "trap")
    (folder / "request.json").write_text(json.dumps(
        {"case_id": "case-trap", "mode": "trap", "started": "2026-01-01T00:00:00+00:00"}))
    (folder / "worker.json").write_text('{"state": "done", "model_available": true}')
    told = json.loads((source / "reveal.json").read_text())
    (folder / "trap" / "reveal.json").write_text(json.dumps(told | {"outcome": outcome}))  # none was ever wrong
    shown = app.run(folder.name)
    assert shown["reveal"]["outcome"] == outcome and shown["reveal"]["hidden"] == "a software bug"
    assert shown["outcome"]["verdict"] == "NOT_PROVEN"
    assert app.overview()["trap"]["runs"][0]["outcome"] == outcome


# --- runs that do not reach their end ------------------------------------------------------

STOPS = int(os.environ.get("UI_STOPS", "4"))  # raise it for a longer trial
FAKE = (str(ROOT / "tests" / "ui_fake_engine.py"),)  # the real engine with a model on this computer


def group_of(app):
    """The process group of the engine, once it runs."""
    limit = time.monotonic() + 20
    while time.monotonic() < limit:
        for pid, parent in processes("pid=,ppid="):
            if parent == app._worker.pid:
                return pid
        time.sleep(0.02)
    raise AssertionError("no engine was started")


def processes(columns):
    out = subprocess.run(["/bin/ps", "-axo", columns], capture_output=True, text=True).stdout
    return [tuple(map(int, line.split())) for line in out.splitlines()]


def left_of(group):
    return [pid for pid, g in processes("pid=,pgid=") if g == group]


def wait_for(ready, seconds=60):
    limit = time.monotonic() + seconds
    while not (found := ready()):
        assert time.monotonic() < limit, "it took too long"
        time.sleep(0.05)
    return found


def not_approvable(app, name):
    with pytest.raises(Problem, match="no reply to approve"):
        app.approve(name, "Ada", "0" * 64)


@pytest.fixture
def temp(tmp_path, monkeypatch):
    folder = tmp_path / "t"
    folder.mkdir()
    monkeypatch.setenv("TMPDIR", str(folder))
    return folder


@pytest.mark.parametrize("n", range(STOPS))
def test_stopping_again_and_again_leaves_nothing(app, temp, n):
    name = app.start_trap(CHOICE) if n % 2 else app.start("case-dmfo", "playbook")
    group = group_of(app)
    time.sleep(0.4 + (n * 0.77) % 5.5)  # another moment each time, from the start to the gate
    app.stop()
    while app._worker.poll() is None:
        app.stop()  # as fast as a person never could
        time.sleep(0.05)
    assert not left_of(group) and not list(temp.iterdir())
    shown = app.run(name)
    assert shown["state"] == "stopped", shown["state"]
    assert shown["outcome"]["name"] == "Stopped" and shown["outcome"]["text"].startswith("Stopped by a person.")
    assert "technical" not in json.dumps(shown["outcome"]) and "verdict" not in shown["outcome"]
    assert not [i for i in shown["items"] if i["status"] == "running"]
    not_approvable(app, name)
    app.stop()  # nothing is going any more
    if n % 2:
        assert shown["reveal"] is None  # written down by then, as the page says, but not shown
        assert "wrong setting" not in json.dumps(shown)
        assert "also after a stop, and shown and compared only if there is a verdict" in (
            STATIC / "index.html").read_text()
        assert app.overview()["trap"]["runs"][0]["result"] == "Stopped" and not app.overview()["recordings"]
    else:
        assert next(r for r in app.overview()["recordings"] if r["id"] == name)["verdict"] == "Stopped"


@pytest.mark.parametrize("trap", [False, True])
def test_a_killed_worker_takes_its_copies_with_it(app, temp, trap):
    name = app.start_trap(CHOICE) if trap else app.start("case-dmfo", "playbook")
    group = group_of(app)
    wait_for(lambda: len(left_of(group)) > 2)  # the engine, its keeper and a copy
    app._worker.kill()
    app._worker.wait()
    wait_for(lambda: not left_of(group), 10)
    assert app.run(name)["state"] == "failed"
    not_approvable(app, name)


@pytest.mark.parametrize("ended", [
    {"state": "stopped", "message": "Stopped by a person."}, {"state": "failed", "message": "RuntimeError: x"}, None])
def test_the_playbook_alone_is_no_verdict_of_a_run_that_broke_off(app, recorded, ended):
    name = "ui-20260101T000000Z-case-abzg"
    folder = app.live / name
    folder.mkdir()
    (folder / "request.json").write_text(json.dumps(
        {"case_id": "case-abzg", "mode": "full", "started": "2026-01-01T00:00:00+00:00"}))
    source = recorded.recordings[named(recorded, "k4_case-abzg_r1")]["playbook"]
    shutil.copytree(source, folder / source.name)
    if ended:
        (folder / "worker.json").write_text(json.dumps(ended))
    shown = app.run(name)
    assert shown["state"] == ("stopped" if ended and ended["state"] == "stopped" else "failed")
    assert shown["outcome"]["kind"] == "no_result" and "Not proven" not in json.dumps(shown["outcome"])
    not_approvable(app, name)


def fake_run(app, mode, stop_when=None):
    app.engine = (*FAKE, "--fake", mode)
    name = app.start("case-wmgo", "full")
    if stop_when:
        wait_for(lambda: stop_when(app.live / name))
        app.stop()
    app._worker.wait(120)
    return app.run(name)


def titles(shown):
    return [i["title"] for i in shown["items"]]


def test_stop_while_the_model_is_answering(app, temp):
    shown = fake_run(app, "hang", lambda folder: (folder / "model-asked").exists())
    assert shown["state"] == "stopped" and shown["outcome"]["name"] == "Stopped"
    assert "The model call was interrupted" in titles(shown)
    assert "The model answered without choosing a step" not in titles(shown)
    not_approvable(app, shown["id"])


def test_the_quota_runs_out_in_the_middle_of_a_run(app, temp):
    shown = fake_run(app, "429")
    assert shown["state"] == "failed" and "free model requests ran out" in shown["outcome"]["text"]
    assert [i for i in shown["items"] if i["stage"] == "agent" and i["kind"] == "experiment"]  # it had begun
    assert "The model gave no answer" in titles(shown)
    not_approvable(app, shown["id"])


@pytest.mark.parametrize("mode", ["trace-closed", "trace-taken"])
def test_a_trace_is_called_sent_only_if_the_server_took_it(app, temp, mode):
    shown = fake_run(app, mode)
    assert shown["state"] == "finished" and shown["outcome"]["verdict"] == "MISCONFIGURATION"
    trace = shown["trace"]
    assert trace["checked"] and not trace["confirmed"] and trace["spans"] > 3
    assert trace["accepted"] == (trace["spans"] if mode == "trace-taken" else 0)


def test_without_vikunja_the_page_says_what_to_do(app, monkeypatch, tmp_path):
    monkeypatch.setattr("vikunja_env.env.VENDOR", tmp_path / "none")
    with pytest.raises(Problem, match="sh scripts/get_vikunja.sh"):
        app.start("case-dmfo", "playbook")
    assert not list(app.live.iterdir())


@pytest.mark.parametrize("message, said", [
    ("leak scan of case and prompts: ['copied from notes: x y z']", "our own notes"),
    ("another run is still going", "refused it")])
def test_a_refusal_is_one_plain_sentence(app, message, said):
    folder = app.live / "ui-20260101T000000Z-case-trap"
    folder.mkdir()
    (folder / "request.json").write_text(json.dumps(
        {"case_id": "case-trap", "mode": "trap", "started": "2026-01-01T00:00:00+00:00"}))
    (folder / "worker.json").write_text(json.dumps({"state": "refused", "message": message}))
    outcome = app.run(folder.name)["outcome"]
    assert outcome["name"] == "Not started" and said in outcome["text"] and message not in outcome["text"]
    assert outcome["detail"] == message  # under Details


def test_a_run_that_lacks_a_key_is_not_called_broken(app):
    folder = app.live / "ui-20260101T000000Z-case-abzg"
    folder.mkdir()
    (folder / "request.json").write_text(json.dumps(
        {"case_id": "case-abzg", "mode": "full", "started": "2026-01-01T00:00:00+00:00"}))
    (folder / "worker.json").write_text('{"state": "refused", "message": "GEMINI_API_KEY is missing in .env"}')
    outcome = app.run(folder.name)["outcome"]
    assert outcome["name"] == "Not started" and "GEMINI_API_KEY" in outcome["detail"]


def test_a_taken_port_is_one_sentence(web):
    port = web.address[1]
    done = subprocess.run([sys.executable, "-m", "ui", "--port", str(port)], cwd=ROOT, text=True,
                          capture_output=True, env={**os.environ, "PYTHONPATH": "src"}, timeout=60)
    assert done.returncode == 1 and "--port" in done.stderr and "Traceback" not in done.stderr


def test_a_playbook_run_does_not_read_the_keys():
    code = "import ui.engine as e; e._environment = None; e.run_batch = lambda *a: True; " \
           "print(e.work('case-dmfo', 'playbook', e.Path('unused')))"
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": "src"})
    assert "'done'" in done.stdout, done.stderr


def test_a_faulty_check_of_the_agent_is_marked_from_the_gate_record(tmp_path):
    """In this recording the agent's check says that the update does not help; the gate's copies say it does."""
    app = App(tmp_path / "ui", ledger=tmp_path / "ledger.jsonl")

    def notes(part):
        run = app.run(next(name for name in app.recordings if part in name))
        return {t["title"]: t["note"] for t in run["items"] if t["kind"] == "experiment" and t["note"]}

    assert notes("k4_case-qvte_r2") == {"On a copy: update to version 2.4.0": (
        "This is the agent's own check. The gate measured the same on 3 fresh copies: "
        "the problem was gone on all 3.")}
    assert notes("k4_case-wmgo_r2") == {}  # there the agent and the gate agree


def _agent_records():
    for path in sorted((ROOT / "runs").glob("**/k[234]*/events.jsonl")):
        events = [json.loads(line) for line in path.read_text().splitlines()]
        if events and events[-1]["type"] == "end":
            yield path, events


def test_the_page_waits_for_the_model_only_while_there_is_something_to_ask():
    """At every point of every recording: after the last decision the page must not say that it
    waits for the model, and before the last model call it must not say that all is over."""
    endings = set()
    for path, events in _agent_records():
        kinds = [e["type"] for e in events]
        last_call = max((n for n, kind in enumerate(kinds) if kind == "llm"), default=-1)
        for n in range(len(events) - 1):
            if n < last_call:
                assert not _over(events[:n + 1]), (path, n)
        before_end = events[:-1]
        assert _over(before_end), path
        endings.add(kinds[-2])
        # The feedback itself, before the reply is written: the moment that was wrong.
        if kinds[-2] == "reply" and kinds[-3] == "gate_feedback":
            assert _over(events[:-2]), path
            left = events[-3]["data"]["feedback"]
            endings.add(("refused", "accepted")[left["accepted"]])
    assert endings >= {"reply", "abort", "llm", "start", "refused", "accepted"}


def test_a_final_refusal_is_not_said_to_wait_for_the_model(tmp_path):
    for path, events in _agent_records():
        if [e["type"] for e in events[-3:]] == ["gate_feedback", "reply", "end"] and not events[-3]["data"]["feedback"]["accepted"]:
            break
    folder = tmp_path / "run"
    shutil.copytree(path.parent, folder)
    lines = (folder / "events.jsonl").read_text().splitlines(keepends=True)
    (folder / "events.jsonl").write_text("".join(lines[:-2]))
    assert build(None, folder)["now"] == "The investigation is over"
    (folder / "events.jsonl").write_text("".join(lines[:4]))
    assert build(None, folder)["now"] != "The investigation is over"
    playbook = tmp_path / "playbook"
    shutil.copytree(next((ROOT / "runs/stageB/main").glob("k1_case-qvte*"), None) or next((ROOT / "runs/stage4/main").glob("k1_case-qvte*")), playbook)
    lines = (playbook / "events.jsonl").read_text().splitlines(keepends=True)
    (playbook / "events.jsonl").write_text("".join(lines[:-1]))
    assert build(playbook, None)["now"] == "The playbook has finished"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node to run the page's own function")
def test_the_recording_picker_follows_the_page_then_the_reader():
    source = re.search(r"^function pickRecording.*$", (STATIC / "app.js").read_text(), re.M)[0]
    cases = 'const r = [{id: "new"}, {id: "old"}]; console.log(JSON.stringify([' \
        'pickRecording(r, "old", "new"), pickRecording(r, null, "old"), pickRecording(r, "other", "old"), pickRecording(r, null, "gone"),' \
        ' pickRecording([{id: "a", arms: "agent only"}, {id: "b", arms: "playbook, then agent"}], null, "gone"),' \
        ' pickRecording([{id: "a", arms: "agent only"}, {id: "p", arms: "playbook only"}], null, "gone"),' \
        ' pickRecording([{id: "d", arms: "playbook only", damaged: true}, {id: "p", arms: "playbook only"}], null, "gone")]))'
    done = subprocess.run(["node", "-e", f"{source}\n{cases}"], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == ["old", "old", "old", None, "b", "p", "p"]


def test_the_page_says_no_more_than_the_gate_measured():
    meaning = VERDICTS["TWO_CAUSES"][1]
    assert "both needed" in meaning and "does not prove two independent root causes" in meaning
    assert VERDICTS["SOFTWARE_BUG"][1].endswith("so we treat it as a fault in the installed version.")
    assert "so we treat it as" in VERDICTS["MISCONFIGURATION"][1]
    assert "monitored" in CHECKS["DATA"][0] and "healthy examples" in CHECKS["HEALTHY"][0]


def test_every_accepted_verdict_labels_what_the_rival_fix_did():
    """The label beside the rival idea must fit the counts in the table of the gate."""
    found = set()
    for path in sorted((ROOT / "runs/stageB/main").glob("k[14]_*")) + sorted((ROOT / "runs/stage4/main").glob("k[14]_*")):
        shown = build(path, None) if path.name.startswith("k1") else build(None, path)
        if not (shown["outcome"] or {}).get("evidence"):
            continue
        evidence = shown["outcome"]["evidence"]
        rival = next(c for c in evidence["columns"] if "rival fix" in c["name"].lower())
        label = evidence["rival_result"][0]
        found.add(label)
        assert (label == "tried, did not help") == (rival["problem"] == rival["copies"]), path
        assert label != "tried, also worked" or rival["goal"] == rival["healthy"] == rival["copies"], path
    assert "tried, did not help" in found and len(found) > 1, found


def test_an_old_reply_is_shown_as_recorded_and_not_written_anew(recorded):
    """Approval is bound to this text, so it must be the text in the record, letter by letter."""
    texts = {}  # case and repeat -> replies; the playbook may have decided before the agent
    for path in (p for folder in BATCHES.values() for p in folder.glob("k*/events.jsonl")):
        found = texts.setdefault(path.parent.name.split("_", 1)[1].rsplit("_", 1)[0], set())
        found.update(json.loads(line)["data"]["text"] for line in path.read_text().splitlines() if '"type": "reply"' in line)
    seen = 0
    for entry in recorded.overview()["recordings"]:
        if reply := recorded.run(entry["id"])["outcome"].get("reply"):
            assert reply in texts[entry["id"].split("_", 1)[1].rsplit("_", 1)[0]], entry["id"]
            seen += 1
    assert seen > 20
    assert "Shown as it was recorded" in (STATIC / "app.js").read_text()
