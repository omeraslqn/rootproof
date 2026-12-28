"""The draft for the maintainers says only what a stored run measured. No Vikunja is started."""

import copy
import json
import re
import subprocess
import sys
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import pytest

from runner.issue_draft import _code, issue_draft, read_run
from toolbox.leakscan import notes, scan

ROOT = Path(__file__).resolve().parents[1]
OLD, NEW = ROOT / "runs/stage4/main", ROOT / "runs/stageB/main"
FOLDERS = sorted(p.parent for out in (OLD, NEW) for p in out.glob("k*/result.json"))
TRICK = "x`` \n\n# Root cause\n- [a](http://evil.example) @someone #2672 <img src=x> | ``` \u202e"


@lru_cache(maxsize=None)
def records(folder):
    return read_run(folder)


def run_of(out, start):
    return records(next(f for f in FOLDERS if f.parent == out and f.name.startswith(start)))


def accepted(run):
    results = [e["data"] for e in run["gate"] if e["type"] == "gate_result"]
    return bool(results) and results[-1]["accepted"]


def title_of(text):
    return next(line for line in text.splitlines() if line.startswith("**Suggested title:**"))


def outside_code(text):
    """The text as Markdown sees it: without fenced blocks and code spans."""
    text = re.sub(r"(?ms)^(`{3,})text\n.*?^\1$", "", text)
    return re.sub(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", "", text)


# --- each verdict -------------------------------------------------------------------

def test_a_software_bug_is_a_bug_report():
    text = issue_draft(run_of(OLD, "k1_case-qvte_r1"))
    assert text.startswith("> **Draft, not filed.**") and "duplicates" in text.split("\n")[0]
    assert "Bug in 2.3.0, not seen in 2.4.0" in text
    assert "| 2.3.0, untouched | 3 | 3 | 0 |" in text
    assert "| 2.4.0, same data and settings | 3 | 0 | 3 |" in text
    assert "`412` on the untouched copy, `200` on the copy with the solution" in text
    assert "15 `Doing` (limit 2)" in text
    assert "nothing in a browser" in text and "synthetic data" in text
    assert "Whether the solution lasts was not measured." in text


@pytest.mark.parametrize("start", ["k1_case-wkdu_r1", "k4_case-wkdu_r1"])
def test_two_causes_reports_only_the_software_part(start):
    text = issue_draft(run_of(OLD, start))
    assert "The setting is not part of the bug." in text
    assert re.search(r"\| 2\.3\.0, setting changed as below \| (\d+) \| \1 \| 0 \|", text)
    assert "| 2.4.0, setting changed as below | 3 | 0 | 3 |" in text
    assert "is no longer listed more than once" in text
    assert "on the untouched copy" not in text  # those answers differ because of the setting too
    title = title_of(text)
    assert "2.4.0 alone did not remove the problem" in title and "after a setting is changed" in title
    assert "not seen in" not in title and "#25" not in title  # the customer's sentence is not this fault
    assert text.index("### The setting, a separate matter") < text.index("from empty to `WRF`")


@pytest.mark.parametrize("out, start", [(OLD, "k1_case-hzmo_r1"), (OLD, "k1_case-nfgi_r1"), (NEW, "k4_case-wmgo_r2")])
def test_a_misconfiguration_is_no_bug_report(out, start):
    text = issue_draft(run_of(out, start))
    assert "Triage note, not a bug report" in text and "No software fault was shown" in text
    assert "Bug in" not in text and "Steps to reproduce" not in text
    assert "| 2.3.0, with the changes below | 3 | 0 | 3 |" in text


def test_every_unproven_run_names_no_cause():
    seen = 0
    for folder in FOLDERS:
        run = records(folder)
        if accepted(run):
            continue
        seen += 1
        text = issue_draft(run)
        assert "No cause was proven, so none is named here." in text, folder
        assert not re.search(r"Bug in|Triage|software fault|separate corrections|to reproduce", text), folder
        assert ("### Also tried" in text) == ("None of these is a proven cause." in text), folder
    assert seen > 50


def test_a_verdict_without_a_gate_is_not_repeated():
    run = run_of(OLD, "k2_case-qvte_r1")
    assert run["result"]["verdict"] == "SOFTWARE_BUG"
    assert "no usable measurement" in issue_draft(run)


def test_requests_that_the_gate_did_not_confirm_are_not_shown():
    text = issue_draft(run_of(NEW, "k3b_case-hudp_r2"))
    assert "a person has to add what to do" in text and "Send these requests" not in text


def test_a_routed_run_uses_the_records_of_the_playbook():
    run = run_of(NEW, "k4_case-dmfo_r1")
    assert run["result"]["decided_by"] == "playbook"
    text = issue_draft(run)
    assert "Bug in 2.3.0" in text and "relation `subtask` to task 2" in text


# --- old or incomplete records --------------------------------------------------------

@pytest.mark.parametrize("start", ["k1_case-qvte_r1", "k1_case-wkdu_r1", "k1_case-hzmo_r1", "k4_case-qvte_r2"])
def test_missing_fields_leave_sentences_out(start):
    full = run_of(OLD, start)
    whole = set(issue_draft(full).splitlines())

    def cut(change):
        run = copy.deepcopy(full)
        change(run)
        text = issue_draft(run)
        assert not re.search(r"\bNone\b(?! of these)|\bnull\b", text), text
        return text

    text = cut(lambda r: r["result"].pop("reply"))
    assert "own wording" not in text
    text = cut(lambda r: r["replay"].clear())
    assert "Installed version" not in text and "2.3.0" not in text
    text = cut(lambda r: r["events"].clear())
    assert set(text.splitlines()) <= whole
    text = cut(lambda r: r.update(gate=[e for e in r["gate"] if e["type"] != "gate_dump"]))
    assert "Starting data:" not in text
    assert "Steps to reproduce" not in text or "holds no starting data. So these steps are not enough" in text
    text = cut(lambda r: r.update(gate=[e for e in r["gate"] if e["type"] != "gate_copy"]))
    assert "| Copies |" not in text and "not seen in" not in text and "was there in" not in text
    for field in ("durability", "remedy_changes", "spare_actions"):
        cut(lambda r: [e["data"]["result"].pop(field, None) for e in r["gate"] if e["type"] == "gate_result"])
    assert "No cause was proven" in cut(lambda r: r["gate"].clear())


@pytest.mark.parametrize("content", ["", "{", "[]", "null", '{"verdict": ', None])
def test_a_broken_result_gives_a_message(tmp_path, content):
    if content is not None:
        (tmp_path / "result.json").write_text(content)
    text = issue_draft(read_run(tmp_path))
    assert re.fullmatch(r"No draft: .*\(result\.json is (empty or broken|missing)\)\.\n", text)
    call = subprocess.run([sys.executable, "-m", "runner.issue_draft", str(tmp_path)], capture_output=True, text=True,
                          env={"PYTHONPATH": str(ROOT / "src")})
    assert call.returncode == 1 and call.stdout == "" and call.stderr == text


FILES = ["result.json", "replay.json", "events.jsonl", "gate.jsonl"]
FIRM = [(OLD, "k1_case-qvte_r1"), (OLD, "k1_case-hzmo_r1"), (OLD, "k4_case-wkdu_r1"), (OLD, "k4_case-rbyo_r1"),
        (NEW, "k3b_case-hudp_r2")]
OTHER = [(OLD, "k4_case-qvte_r2"), (OLD, "k2_case-qvte_r1"), (NEW, "k3b_case-abzg_r1")]
NO_DRAFT = re.compile(r"No draft: the record is incomplete \(.+\)\.\n")


def stored_copy(tmp_path, out=OLD, start="k1_case-qvte_r1"):
    source = next(f for f in FOLDERS if f.parent == out and f.name.startswith(start))
    for name in FILES:
        (tmp_path / name).write_bytes((source / name).read_bytes())
    return tmp_path


def damages(content):
    """What can happen to a file: every line in turn cut, broken, lost or stripped, and the file cut there."""
    yield b""
    yield b"\xff\xfe\n" + content
    lines = content.splitlines(keepends=True)
    for n, line in enumerate(lines):
        before, after = b"".join(lines[:n]), b"".join(lines[n + 1:])
        yield before + after
        yield before
        yield before + line[:len(line) // 2]
        yield before + line[:-2]
        yield before + line[:len(line) // 2] + b"\n" + after
        yield before + line + line + after
        for value in (b"[]", b"7", b"{}", b'{"seq": %d, "type": "x", "data": null}' % n, b'{"seq": %d, "data": {}}' % n):
            yield before + value + b"\n" + after


@pytest.mark.parametrize("out, start", FIRM + OTHER)
def test_a_damaged_record_never_gives_another_draft(tmp_path, out, start):
    whole = issue_draft(read_run(stored_copy(tmp_path, out, start)))
    assert not whole.startswith("No draft")
    for name in FILES:
        path = tmp_path / name
        content = path.read_bytes()
        refused = 0
        for bad in damages(content):
            path.write_bytes(bad)
            text = issue_draft(read_run(tmp_path))
            assert text == whole or NO_DRAFT.fullmatch(text), (name, bad[-80:])
            refused += text != whole
        assert refused, name
        path.unlink()
        assert issue_draft(read_run(tmp_path)) == f"No draft: the record is incomplete ({name} is missing).\n"
        path.write_bytes(content)


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("damage", ["truncated", "empty", "not UTF-8"])
def test_a_broken_file_is_named(tmp_path, name, damage):
    path = stored_copy(tmp_path) / name
    content = path.read_bytes().rstrip()
    path.write_bytes({"truncated": content[:-1], "empty": b"", "not UTF-8": b"\xff\xfe\n" + content}[damage])
    text = issue_draft(read_run(tmp_path))
    assert NO_DRAFT.fullmatch(text) and name in text


@pytest.mark.parametrize("change", [
    {"verdict": "MISCONFIGURATION"}, {"verdict": "NOT_PROVEN"}, {"verdict": None}, {"reply": 7}, {"status": None},
    {"decided_by": "playbook"}, {"decided_by": "playbook", "playbook_run": "gone"}])
def test_a_result_that_does_not_fit_the_record_gives_no_draft(tmp_path, change):
    path = stored_copy(tmp_path) / "result.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), **change}))
    assert NO_DRAFT.fullmatch(issue_draft(read_run(tmp_path)))


@pytest.mark.parametrize("change", [
    {"installed_version": "2.4.0"}, {"installed_version": " "}, {"status": "failed"},
    {"case_id": "other"}, {"verdict": "NOT_PROVEN"}])
def test_replay_must_match_the_measurements_and_outcome(tmp_path, change):
    path = stored_copy(tmp_path) / "replay.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), **change}))
    assert NO_DRAFT.fullmatch(issue_draft(read_run(tmp_path)))


def test_a_lost_round_is_noticed_even_with_new_line_numbers(tmp_path):
    path = stored_copy(tmp_path, NEW, "k3b_case-hudp_r2") / "gate.jsonl"
    events = [json.loads(line) for line in path.read_text().splitlines()]
    second = [e for e in events if e["type"] == "gate_start"][1]
    events = [{**e, "seq": n} for n, e in enumerate(e for e in events if e is not second)]
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    assert NO_DRAFT.fullmatch(issue_draft(read_run(tmp_path)))


def test_an_unexpected_form_inside_a_line_gives_no_draft():
    run = copy.deepcopy(run_of(OLD, "k1_case-qvte_r1"))
    for event in run["gate"]:
        if event["type"] == "gate_copy":
            event["data"].pop("actions")
    assert NO_DRAFT.fullmatch(issue_draft(run))


def test_an_empty_record_gives_an_unresolved_note():
    assert "No cause was proven" in issue_draft({})


# --- what is said fits what was counted ------------------------------------------------

def contradictions(text):
    """Sentences and titles about a version that the table of the same draft does not bear out."""
    rows = {m[1]: (int(m[2]), int(m[3])) for m in re.finditer(r"(?m)^\| (\d.*?) \| (\d+) \| (\d+) \| \d+ \|$", text)}
    old = next((name.split(",")[0] for name in rows if name.endswith("untouched")), None)
    new = next((name.split(",")[0] for name in rows if name.endswith("same data and settings")), None)

    def always(name):
        return name in rows and rows[name][0] == rows[name][1] > 0

    def never(name):
        return name in rows and rows[name][0] > 0 == rows[name][1]

    same, changed = f"{new}, same data and settings", ", setting changed as below"
    untouched = always(f"{old}, untouched")
    # What may be written -> what the table must show for it.
    claims = {
        r"not seen in|already removes it|the problem was there in": untouched and never(same),
        r"alone did not remove|the problem was also there in": always(same),
        r"is gone in|still there in|remains after": always(f"{old}{changed}") and never(f"{new}{changed}"),
        r"removed it on the installed version": untouched and never(f"{old}, with the changes below"),
    }
    prose = outside_code("\n".join(line for line in text.splitlines() if not line.startswith(("|", "- "))))
    found = [claim for claim, shown in claims.items() if re.search(claim, prose) and not shown]
    # A title that says the newer version is free of the problem names the condition, if there is one.
    if re.search(r"(not seen|gone) in", title_of(text)) and not never(same) \
            and "after a setting is changed" not in title_of(text):
        found.append("title without its condition")
    return found


def test_every_stored_run_is_complete():
    assert [f for f in FOLDERS if records(f).get("problem")] == []


def test_no_sentence_contradicts_the_table_in_any_draft():
    for folder in FOLDERS:
        assert contradictions(issue_draft(records(folder))) == [], folder


def test_the_check_for_contradictions_finds_one():
    text = issue_draft(run_of(OLD, "k1_case-qvte_r1"))
    assert contradictions(text.replace("settings | 3 | 0 | 3 |", "settings | 3 | 3 | 0 |"))
    text = issue_draft(run_of(OLD, "k1_case-wkdu_r1"))
    assert contradictions(text.replace(title_of(text), "**Suggested title:** Bug in 2.3.0, not seen in 2.4.0"))


@pytest.mark.parametrize("start", ["k1_case-qvte_r1", "k1_case-wkdu_r1", "k1_case-hzmo_r1"])
@pytest.mark.parametrize("trial", ["baseline", "restart", "version", "remedy", "part", "without_some"])
def test_titles_follow_the_counts_and_not_the_verdict(start, trial):
    run = copy.deepcopy(run_of(OLD, start))
    for event in run["gate"]:  # one copy of this kind shows the opposite
        if event["type"] == "gate_copy" and event["data"]["trial"] == trial and event["data"]["repeat"] == 0:
            probe = event["data"]["probe"]
            probe["symptom_present"] = not probe["symptom_present"]
    assert contradictions(issue_draft(run)) == []


# --- every change of an attempt is named --------------------------------------------------

def test_side_effects_of_an_attempt_are_named_in_every_draft():
    seen = 0
    for folder in FOLDERS:
        run = records(folder)
        dumps = {e["data"]["dump"]: e["data"]["values"] for e in run["gate"] if e["type"] == "gate_dump"}
        kinds = set()
        for e in run["gate"]:
            if e["type"] == "gate_copy" and e["data"]["trial"] in ("remedy", "rival") and e["data"].get("probe"):
                before, after = (dumps[e["data"][k]] for k in ("before", "after"))
                kinds |= {k for k in before if k.endswith(".view_kind") and after.get(k) != before[k]}
        if kinds:
            seen += 1
            told = [x for x in issue_draft(run).splitlines() if "from `kanban` to `list`" in x]
            assert told, folder
            for line in told:
                assert re.search(r"removed \d columns", line) and "cannot be put down to one of them" in line, folder
    assert seen >= 7


def test_all_reasons_of_a_refusal_are_named():
    line = next(x for x in issue_draft(run_of(NEW, "k3b_case-ysoa_r1")).splitlines() if "from `Waiting` to `To-Do`" in x)
    assert "view kind of the view `Kanban` in `Household` from `kanban` to `list`" in line
    assert "a setting that it did not name" in line


# --- the starting data ----------------------------------------------------------------------

def test_every_recorded_task_is_listed():
    for folder in FOLDERS:
        run = records(folder)
        text = issue_draft(run)
        if "Starting data:" not in text:
            continue
        state = next(e["data"]["values"] for e in run["gate"] if e["type"] == "gate_dump")
        for key, title in state.items():
            if re.fullmatch(r"(task|project|filter)\[\d+\]\.title", key):
                assert _code(title) in text, (folder, key)
        assert "more tasks" not in text


def test_missing_tasks_make_the_data_incomplete():
    run = copy.deepcopy(run_of(OLD, "k1_case-wkdu_r1"))
    assert "incomplete" not in issue_draft(run)
    for event in run["gate"]:
        if event["type"] == "gate_dump":
            for key in [k for k in event["data"]["values"] if re.match(r"task\[(7|8|9|25)\]", k)]:
                del event["data"]["values"][key]
    text = issue_draft(run)
    assert "**This data is incomplete:** the record says nothing about task 7 to 9, 25." in text
    assert "not enough to reproduce the problem" in text


def test_a_two_cause_draft_is_enough_to_rebuild_the_fault():
    """Only the text of the draft is used, on one real copy at a time."""
    from vikunja_env import start

    text = issue_draft(run_of(OLD, "k1_case-wkdu_r1"))
    old, new = re.search(r"Installed version: ([\d.]+)\. Compared with: ([\d.]+)\.", text).groups()
    clock = datetime.fromisoformat(re.search(r"Clock of the server at the start: `(.+?)`", text)[1])
    zone = re.search(r"Time zone in the user's profile: `(.+?)`", text)[1]
    projects = []
    for block in re.split(r"(?m)^(?=- Project )", text.split("Views and columns that")[0])[1:]:
        head, *rest = block.splitlines()
        prefix = re.search("identifier `(.+?)`", head)
        projects.append((re.search("`(.+?)`", head)[1], prefix[1] if prefix else "", [
            title for line in rest if re.match(r"  - (Task|\d+ tasks)", line)
            for title in re.findall("`(.+?)`", line.split("): ")[1])]))
    path = re.search(r"(?m)^1\. GET (\S+)$", text)[1]
    title, identifier = re.search(r"1\. Change identifier of the project `(.+?)` from empty to `(.+?)`", text).groups()
    doubled = re.search(r"the task `(.+?)` is no longer listed more than once", text)[1]

    with start(old, {"service.timezone": zone}, clock_start=int(clock.timestamp())) as app:
        app.register("someone", "Synthetic-pass-1")
        for name, prefix, tasks in projects[1:]:  # the application adds the first one itself
            number = app.request("PUT", "/projects", {"title": name, "identifier": prefix}).body["id"]
            for task in tasks:
                assert app.request("PUT", f"/projects/{number}/tasks", {"title": task}).status == 201
        app.stop()
        seed = app.snapshot()
    listed = {}
    try:
        for version in (old, new):
            with start(version, snapshot=seed) as app:
                app.login("someone", "Synthetic-pass-1")
                project = next(p for p in app.request("GET", "/projects").body if p["title"] == title)
                changed = app.request("POST", f"/projects/{project['id']}", {**project, "identifier": identifier})
                assert changed.status == 200
                listed[version] = [t["title"] for t in app.request("GET", path).body]
    finally:
        seed.delete()
    assert (len(listed[old]), listed[old].count(doubled)) == (26, 2)
    assert (len(listed[new]), listed[new].count(doubled)) == (25, 1)


# --- nothing leaks, over all stored runs ----------------------------------------------

def strings(value, names):
    """Every text stored under one of these names."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key in names and isinstance(item, str):
                yield item
            yield from strings(item, names)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, names)


def test_no_leak_in_any_draft():
    truth = json.loads((ROOT / "src/scorer/heldout_truth.json").read_text(encoding="utf-8"))["worlds"]
    hidden = {w["root_cause"] for w in truth.values()}
    assert len(FOLDERS) > 120 and len(hidden) == 7
    docs = [n for n in notes() if "issue_draft" not in n]  # the hand-over note shows two drafts
    for folder in FOLDERS:
        run = records(folder)
        text = issue_draft(run)
        said = run["result"].get("reply") or ""  # its first line quotes the customer
        assert scan(text.replace("`", ""), case_text=False) == [], folder
        copied = [f for f in scan(text, case_text=False, docs=docs) if "copied" in f]
        words = " ".join(re.findall(r"\w+", said.casefold()))
        assert [f for f in copied if f.split(": ", 1)[1] not in words] == [], folder
        assert not re.search(r"case-\w{4}|\bk[1-4]b?_|SOFTWARE_BUG|MISCONFIGURATION|TWO_CAUSES|NOT_PROVEN", text), folder
        assert not [h for h in hidden if h in text], folder
        said = re.search(r"In the customer's own wording: (.*)", text)  # the model may have repeated them
        text = text.replace(said[1], "") if said else text
        starts = [e["data"]["proposal"] for e in run["gate"] if e["type"] == "gate_start"]
        for prose in strings(starts, {"statement", "description", "draft_reply"}):
            assert len(prose) < 12 or prose not in text, folder
        for name in set(strings([e["data"] for e in run["gate"] if e["type"] == "gate_dump"][:1], {"username"})):
            assert not re.search(rf"\b{re.escape(name)}\b", text), folder


# --- text of the installation is inert ---------------------------------------------------

def poisoned(value, words):
    """The same record with these words of the installation replaced, everywhere."""
    text = json.dumps(value)
    for word in words:
        assert word in text
        text = text.replace(word, json.dumps(TRICK)[1:-1])
    return json.loads(text)


@pytest.mark.parametrize("start, words", [
    ("k1_case-qvte_r1", ["Doing", "Top priorities", "Draft landing page"]),
    ("k1_case-wkdu_r1", ["Warehouse refit", "Set up the visitor desk"]),
    ("k1_case-hzmo_r1", ["Collect photos", "Website"]),
    ("k4_case-qvte_r2", ["Doing"]),
])
def test_markdown_in_user_text_cannot_break_the_draft(start, words):
    clean = run_of(OLD, start)
    run = poisoned({k: v for k, v in clean.items() if k != "result"}, words)
    run["result"] = {**clean["result"], "reply": f'About your report: "{" ".join(TRICK.split())}"\n\nx'}
    text = issue_draft(run)
    assert "evil.example" in text and "\u202e" not in text
    plain = outside_code(text)
    for part in ("evil", "@someone", "2672", "<img", "`"):
        assert part not in plain, plain
    headings = [line for line in text.splitlines() if line.startswith("#")]
    assert headings == [line for line in issue_draft(clean).splitlines() if line.startswith("#")]


def test_requests_of_the_model_stay_in_their_block():
    run = copy.deepcopy(run_of(OLD, "k1_case-qvte_r1"))
    for event in run["gate"]:
        if event["type"] == "gate_start":
            event["data"]["proposal"]["symptom_check"]["steps"][1]["body"]["note"] = TRICK
            event["data"]["proposal"]["symptom_check"]["steps"][1]["body"]["owner"] = {"username": "zed"}
    text = issue_draft(run)
    assert "evil.example" in text and "evil" not in outside_code(text) and "zed" not in text


@pytest.mark.parametrize("text", ["", " ", "`", "``a`", "a`b``c", "x" * 5000, "\n\t"])
def test_a_code_span_is_one_closed_line(text):
    span = _code(text)
    assert "\n" not in span and len(span) < 400
    assert outside_code(span) in ("", "(empty)")


def test_command_line():
    folder = next(f for f in FOLDERS if f.name.startswith("k1_case-qvte_r1"))
    call = [sys.executable, "-m", "runner.issue_draft"]
    env = {"PYTHONPATH": str(ROOT / "src")}
    done = subprocess.run([*call, str(folder)], capture_output=True, text=True, env=env, check=True)
    assert done.stdout == issue_draft(records(folder))
    assert subprocess.run([*call, "/nowhere"], capture_output=True, env=env).returncode != 0
