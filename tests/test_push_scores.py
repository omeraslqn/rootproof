"""scripts/push_scores.py against made-up runs and a fake server on this machine."""
import importlib.util
import json
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from core.record import RunRecord, to_json
from core.types import Action, Hypothesis, Proposal, Remedy, Verdict

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "push_scores.py"
spec = importlib.util.spec_from_file_location("push_scores", SCRIPT)
ps = sys.modules["push_scores"] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ps)

BUG, SETTING, NOT_PROVEN = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.NOT_PROVEN
UPGRADE = Action.version("2.4.0")
LIMIT = Action.server_setting("service.x", "y")
CHECK, OTHER = {"steps": ["a"]}, {"steps": ["b"]}
A, B = str(uuid.UUID("a" * 32)), str(uuid.UUID("b" * 32))
ACCOUNT = "0d9c1f8e-1111-4222-8333-444455556666"
KEYS = {"FI_API_KEY": "key-one-123", "FI_SECRET_KEY": "secret-two-456"}


def proposal(verdict, action):
    rival = SETTING if verdict is BUG else BUG
    other = LIMIT if action == UPGRADE else UPGRADE
    return Proposal(verdict, (Hypothesis("h1", "s", verdict, Remedy((action,))),
                              Hypothesis("h2", "r", rival, Remedy((other,)))), "h1", "h2")


def run(batch, case="case-qvte", arm="k4", claims=(), experiments=(), leaks=(), after="seed",
        spans_missing=None, late=0, target="local", trace="a" * 32,
        requests=1):
    """claims: (proposal, or None if malformed; accepted). experiments: (check, actions, present)."""
    folder = batch / f"{arm}_{case}_r1_{len(list(batch.glob('*'))) if batch.exists() else 0:04d}"
    verdict = "NOT_PROVEN"
    with RunRecord(folder / "events.jsonl") as r:
        r.append("start", {"pid": 999_999, "seed_sha256": "seed"})
        for check, actions, present in experiments:
            r.append("prediction", {"check": check})
            r.append("experiment", {"result": {"symptom_present": present, "actions": to_json(actions),
                                               "hypothesis_status": {}, "check_note": ""}})
        for n, (made, accepted) in enumerate(claims, 1):
            if made is None:
                r.append("proposal", {"number": n, "malformed": {}, "problem": "x", "claimed_verdict": None})
            else:
                plain = to_json(made)
                plain.pop("draft_reply")
                r.append("proposal", {"number": n, "proposal": plain})
                verdict = made.verdict.value if accepted else verdict
            r.append("gate_feedback", {"feedback": {"accepted": accepted, "failed": [] if made else ["FORM"]}})
        for _ in range(late):
            r.append("refused", {"tool": "propose_verdict", "claimed_verdict": "SOFTWARE_BUG"})
        r.append("end", {"status": "completed", "verdict": verdict, "seed_sha256_after": after,
                         "leaks": list(leaks), "llm": {"model_calls": 1, "http_requests": requests}})
    for name in ps.FILES[1:]:
        (folder / name).write_text("{}\n" * (requests if name == "llm.jsonl" else 1))
    (folder / "trace_checks.jsonl").write_text(json.dumps(
        {"trace_id": trace, "target": target, "confirmed": True, "missing_spans": spans_missing or {}}) + "\n")
    return folder


def values(batch, truth=None):
    truth = truth or ps.Truth(batch, {s.case_id for s in ps.attempts(batch)}, None)
    ((made, _),) = ps.confirmed_runs(batch, "local").values()
    return [value for value, _ in ps.measure(made, truth).values()]


@pytest.mark.parametrize(("facts", "wanted"), [
    ({"claims": [(proposal(BUG, UPGRADE), True)]}, ["yes", "yes", "yes", "not measured", "yes"]),
    ({"claims": [(proposal(BUG, LIMIT), True)]}, ["no", "yes", "yes", "not measured", "yes"]),
    ({"claims": [(proposal(SETTING, LIMIT), True)]}, ["no", "no", "yes", "not measured", "yes"]),
    ({"claims": [(proposal(SETTING, LIMIT), False)]}, ["no", "yes", "yes", "not measured", "yes"]),
    ({"claims": [(None, False), (proposal(BUG, UPGRADE), True)]}, ["yes", "yes", "no", "not measured", "yes"]),
    ({"claims": [(proposal(BUG, UPGRADE), True)], "late": 1}, ["yes", "yes", "yes", "not measured", "yes"]),
    ({"claims": [(None, False)], "late": 1}, ["no", "yes", "no", "not measured", "yes"]),
    ({}, ["no", "yes", "not measured", "not measured", "yes"]),
    ({"leaks": ["docs/"]}, ["no", "yes", "not measured", "not measured", "no"]),
    ({"after": "other"}, ["no", "yes", "not measured", "not measured", "no"]),
    ({"requests": 3}, ["no", "yes", "not measured", "not measured", "yes"]),  # a repeated call
    ({"spans_missing": {"llm-01": 1}}, ["no", "yes", "not measured", "not measured", "no"]),
])
def test_measures(tmp_path, facts, wanted):
    run(tmp_path / "b", **facts)
    assert values(tmp_path / "b") == wanted


@pytest.mark.parametrize(("experiments", "wanted"), [
    ([(CHECK, (), True), (CHECK, (UPGRADE,), False)], "yes"),
    ([(CHECK, (), True), (CHECK, (UPGRADE,), True)], "no"),
    ([(CHECK, (), True), (CHECK, (UPGRADE,), True), (CHECK, (LIMIT,), False)], "no"),
    ([(CHECK, (), True), (CHECK, (LIMIT,), False)], "not measured"),  # that is no accepted remedy
    ([(CHECK, (), False)], "no"),
    ([(CHECK, (), True), (CHECK, (UPGRADE,), True), (OTHER, (), True), (OTHER, (UPGRADE,), False)], "yes"),
    ([(CHECK, (), True), (OTHER, (), None), (CHECK, (UPGRADE,), False)], "yes"),  # turned back
])
def test_the_agents_own_check(tmp_path, experiments, wanted):
    run(tmp_path / "b", experiments=experiments)
    assert values(tmp_path / "b")[3] == wanted


def test_a_required_value_counts(tmp_path):
    def zone(name):
        return Action.api("POST", "/user/settings/general", {"timezone": name})
    run(tmp_path / "a", "case-nfgi", claims=[(proposal(SETTING, zone("America/New_York")), True)])
    run(tmp_path / "b", "case-nfgi", claims=[(proposal(SETTING, zone("Asia/Tokyo")), True)])
    assert values(tmp_path / "a")[0] == "yes" and values(tmp_path / "b")[0] == "no"


# --- the server ---------------------------------------------------------------------------------

@pytest.fixture
def server():
    state = {"labels": [], "scores": {}, "requests": [], "fail": None, "change": False}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def answer(self, body=None):
            url = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            state["requests"].append((self.command, url.path, body, dict(self.headers)))
            status, data = 200, {}
            if state["fail"] and state["fail"][0] in url.path:
                status, data = state["fail"][1], {"status": False, "detail": KEYS["FI_API_KEY"]}
            elif "annotations-labels" in url.path:
                if body:
                    state["labels"].append({"id": f"id-{len(state['labels'])}", **body})
                data = {"results": [x for x in state["labels"] if body or query["search"] in x["name"]]}
            elif url.path.endswith("/bulk/"):
                kept = state["scores"].setdefault(body["source_id"], {})
                kept |= {s["label_id"]: {**s, "annotator_email": "someone@example.com",
                                           "annotator": ACCOUNT, "queue_id": ACCOUNT} for s in body["scores"]}
                data = {"status": True, "result": {"scores": list(kept.values()), "errors": []}}
            elif "for-source" in url.path and query.keys() != {"source_type", "source_id"}:
                status, data = 400, {"status": False, "detail": "Unknown field."}
            elif "for-source" in url.path:
                found = [dict(s) for s in state["scores"][query["source_id"]].values()]
                if state["change"]:
                    found[0]["score_source"] = "human"
                data = {"status": True, "result": found}
            elif "/tracer/trace/" in url.path:
                data = {"status": True, "result": {
                    "id": url.path, "project": ACCOUNT, "user": "someone@example.com",
                    "link": f"https://x/{ACCOUNT.replace('-', '')}/y"}}
            text = json.dumps(data).encode()
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "http://127.0.0.1:1/elsewhere")
            self.send_header("Content-Length", str(len(text)))
            self.end_headers()
            self.wfile.write(text)

        do_GET = answer

        def do_POST(self):
            self.answer(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{httpd.server_port}"
    yield state
    httpd.shutdown()


@pytest.fixture
def cli(server, monkeypatch, tmp_path):
    env = KEYS | {"FI_BASE_URL": server["url"], "FI_TRACES_URL": server["url"]}
    monkeypatch.setattr(ps, "dotenv_values", lambda path: env)
    batch, out = tmp_path / "b", tmp_path / "out"
    first = run(batch, claims=[(proposal(BUG, UPGRADE), True)])
    second = run(batch, arm="k3b", claims=[(None, False)], trace="b" * 32)

    def call(command, *more):
        return ps.main([command, str(batch), "--out", str(out), *more])
    call.env, call.batch, call.out, call.names = env, batch, out, (first.name, second.name)
    return call


def sent(server, method="POST"):
    return [r for r in server["requests"] if r[0] == method]


def test_one_trace_then_the_rest_and_a_repeat_adds_nothing(cli, server):
    assert cli("define") == 0
    assert cli("push", "--run", cli.names[0]) == 0
    assert list(server["scores"]) == [A]
    assert cli("push") == 0 and cli("push") == 0
    assert len(server["labels"]) == len(ps.MEASURES)
    assert {k: len(v) for k, v in server["scores"].items()} == {A: 5, B: 5}
    assert all(s["score_source"] == "api" for kept in server["scores"].values() for s in kept.values())
    assert not any(x["settings"]["auto_annotate"] for x in server["labels"])


def test_nothing_is_computed_before_the_definitions_or_after_a_change(cli, server, monkeypatch):
    assert cli("score") == 1 and cli("push") == 1
    assert cli("define") == 0 and cli("define") == 1
    monkeypatch.setitem(ps.MEASURES, f"rootproof_verdict_right_{ps.VERSION}", "something else")
    assert cli("score") == 1 and cli("push") == 1
    assert not server["requests"] and not (cli.out / "scores.json").exists()


def test_a_change_in_the_code_it_uses_is_a_new_definition(monkeypatch, tmp_path):
    before = ps.definitions()
    assert before["version"] == ps.VERSION and all(ps.VERSION in name for name in ps.MEASURES)
    monkeypatch.setattr(ps, "FILES", ps.FILES[:-1])
    assert ps.definitions() != before
    monkeypatch.undo()
    for name in ps.USES:
        (tmp_path / "src" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "src" / name).write_bytes((ps.ROOT / "src" / name).read_bytes())
    monkeypatch.setattr(ps, "ROOT", tmp_path)
    assert ps.definitions() == before
    (tmp_path / "src" / ps.USES[0]).write_text("changed")
    assert ps.definitions() != before


def test_scoring_sends_nothing(cli, server):
    assert cli("define") == 0 and cli("score") == 0
    assert not server["requests"]


@pytest.mark.parametrize("command", ["score", "push", "export"])
def test_held_out_worlds_wait_for_the_closing(cli, server, command, capsys):
    run(cli.batch, "case-new")
    cli("define")
    assert cli(command) == 1
    assert "not closed" in capsys.readouterr().err
    (cli.batch / "closed.json").write_text(json.dumps({"closed_at": "x", "reason": "y"}))
    assert cli(command) == 1  # closed, but nobody said where their truth is
    assert "--truth" in capsys.readouterr().err
    assert not server["requests"]


@pytest.mark.parametrize("status", [302, 401, 402, 403, 429, 500])
def test_any_other_answer_stops_at_once(cli, server, status, capsys):
    cli("define")
    server["fail"] = ("/scores/bulk/", status)
    assert cli("push") == 1
    assert len([r for r in sent(server) if "bulk" in r[1]]) == 1
    assert f"HTTP {status}" in capsys.readouterr().err


def test_a_different_value_on_the_server_stops_the_push(cli, server):
    cli("define")
    server["change"] = True
    assert cli("push") == 1
    assert len(server["scores"]) == 1


def test_only_the_configured_host(cli, server, capsys):
    cli("define")
    cli.env["FI_BASE_URL"] = cli.env["FI_TRACES_URL"] = "https://example.com"
    assert cli("push") == 1 and cli("export") == 1
    # Traces of another server are not scored on this one.
    cli.env["FI_BASE_URL"] = cli.env["FI_TRACES_URL"] = server["url"]
    for file in cli.batch.glob("*/trace_checks.jsonl"):
        file.write_text(file.read_text().replace('"local"', '"cloud"'))
    assert cli("push", "--run", cli.names[0]) == 1
    assert not server["requests"]


def test_no_key_and_no_person_is_saved_or_printed(cli, server, capsys):
    cli("define")
    assert cli("push") == 0 and cli("export") == 0
    server["fail"] = ("/scores/bulk/", 400)
    assert cli("push") == 1
    shown = capsys.readouterr()
    text = shown.out + shown.err + "".join(f.read_text() for f in cli.out.rglob("*") if f.is_file())
    assert not any(value in text for value in (*KEYS.values(), "someone@example.com", ACCOUNT, ACCOUNT.replace("-", "")))
    assert "[queue_id]" in text and "[project]" in text and A in text
    assert sent(server)[0][3]["X-Api-Key"] == KEYS["FI_API_KEY"]
    assert len(list((cli.out / "traces").iterdir())) == 2
