"""The web page's server and what it shows. The recordings are the raw records of the
finished test; the one live run uses real Vikunja copies and no model."""

import http.client
import json
import re
import shutil
import threading
import time

import pytest

from runner.batch import ROOT
from runner.quota import DAILY_STOP, QuotaLedger
from runner.reply import Names
from ui.server import FILES, STATIC, TITLES, App, Problem, make_server
from ui.view import CHECKS, VERDICTS, action_text, build, detail_text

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
        text = json.dumps(recorded.run(name), ensure_ascii=False)
        assert "draft" not in text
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
            if item["note"]:
                silent += 1
                assert item["status"] == "refused"
    assert silent == 4  # refusals whose feedback leaves out a failed check, counted in the records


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
    assert shown["state"] == "stopped" and shown["outcome"] is None and shown["note"]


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
