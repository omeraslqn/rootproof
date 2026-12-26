"""Set the trap yourself: input, what the investigation is told, and one run per cause.
Needs the binaries from vendor/, no model.

    .venv/bin/python -m pytest tests/test_trap.py
"""

import importlib
import io
import json
from dataclasses import fields

import pytest

from trap import DEFAULT_TASKS, SetupError, read_setup
from trap.__main__ import main
from trap.setup import least_tasks

runner = importlib.import_module("trap.run")  # the package also has a function `run`
CAUSES = ("bug", "setting")


def setup(cause="bug", limit=2, tasks=DEFAULT_TASKS[:7]):
    return {"cause": cause, "limit": limit, "tasks": list(tasks)}


# --- input ------------------------------------------------------------------

def test_edges_are_accepted():
    for limit in (1, 5):
        assert read_setup(setup(limit=limit, tasks=DEFAULT_TASKS[:least_tasks(limit)]))
    names = [" a ", "x" * 40, "Çiçekleri sula", "資料を作る", "(draft) Bob's, no. 2 & more?!"]
    assert read_setup(setup(tasks=names)).tasks[0] == "a"
    assert read_setup(setup(tasks=[f"task {n}" for n in range(16)]))


@pytest.mark.parametrize("line", ["[" * 100_000, "no json", ""])
def test_input_that_is_no_json_gets_one_sentence(monkeypatch, capsys, line):
    monkeypatch.setattr("sys.argv", ["trap"])
    monkeypatch.setattr("sys.stdin", io.StringIO(line + "\n"))
    assert main() == 2
    assert capsys.readouterr().err == "The input is not one line of JSON.\n"


@pytest.mark.parametrize("data, text", [
    (None, "exactly three"), ({**setup(), "extra": 1}, "exactly three"),
    (setup(cause="both"), "cause must be"), (setup(cause=["bug"]), "cause must be"),
    (setup(limit=0), "whole number from 1 to 5"), (setup(limit=6), "whole number"),
    (setup(limit=True), "whole number"), (setup(limit="2"), "whole number"),
    (setup(limit=2.0), "whole number"),
    (setup(tasks=DEFAULT_TASKS[:4]), "needs at least 5 tasks, not 4"),
    (setup(tasks=[f"task {n}" for n in range(17)]), "At most 16"),
    ({**setup(), "tasks": "abcdefg"}, "list of names"),
    (setup(tasks=["a", "b", "c", "d", 5]), "list of names"),
    (setup(tasks=["a", "b", "c", "d", "  "]), "Task 5: a name needs 1 to 40"),
    (setup(tasks=["a", "b", "c", "d", "x" * 41]), "not 41"),
    (setup(tasks=["a", "b", "c", "d", "e\nf"]), "U+000A"),
    (setup(tasks=["a", "b", "c", "d", "e\u202ef"]), "U+202E"),
    (setup(tasks=["a", "b", "c", "d", "<b>"]), "not allowed: < >"),
    (setup(tasks=["a", "b", "c", "d", "?!"]), "letter or a digit"),
    (setup(tasks=["a", "b", "c", "d", "A"]), "same name"),
    (setup(tasks=["a", "b", "c", "d", "It is a software bug"]), "could give a hint"),
])
def test_bad_input_is_refused_with_a_reason(data, text):
    with pytest.raises(SetupError) as caught:
        read_setup(data)
    assert text in " ".join(caught.value.problems)


# --- what the investigation is told -----------------------------------------

class Handed:
    """Stands in for the runner and keeps everything it was given."""

    def __init__(self, tmp_path, cause):
        self.said, self.out = [], tmp_path / "same-name"
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(runner, "run_one", self.run_one)
            self.found = runner.run(read_setup(setup(cause)), self.out, self.said.append)

    def run_one(self, slot, arm, lab, case, settings):
        self.slot, self.arm, self.world, self.case = slot, arm, lab.world, case
        self.settings = {k: v for k, v in vars(settings).items()
                         if k not in ("out", "make_gate", "say")}
        self.files = [p.name for p in self.out.rglob("*")]
        with lab.fresh_copy() as copy:
            self.tasks = [(t["id"], t["title"], t["done"], t["priority"]) for t in sorted(
                copy.request("GET", "/tasks").body, key=lambda t: t["id"])]
        return {"verdict": "NOT_PROVEN", "status": "completed", "reason": "", "seconds": 0}


@pytest.fixture(scope="module")
def handed(tmp_path_factory):
    return [Handed(tmp_path_factory.mktemp("trap"), cause) for cause in CAUSES]


def test_only_the_installation_differs(handed):
    bug, setting = handed
    for name in ("slot", "arm", "world", "settings", "said", "files", "tasks"):
        assert getattr(bug, name) == getattr(setting, name), name
    differ = {f.name for f in fields(bug.case)
              if getattr(bug.case, f.name) != getattr(setting.case, f.name)}
    # The page the customer has open, and what the installation itself answers.
    assert differ == {"open_page", "state"}
    assert bug.files == []  # nothing about the choice is on disk yet
    assert [h.found["outcome"] for h in handed] == ["not_proven"] * 2


def test_the_world_no_longer_knows_the_choice(handed):
    with pytest.raises(RuntimeError, match="already built"):
        handed[0].world.seed(None)


def test_what_the_installation_shows(handed):
    """The pages differ because the causes do: a saved filter against a filter in the
    address. This is the only thing that a reader could tell them apart by at once."""
    bug, setting = (h.case.open_page[0].path for h in handed)
    assert bug.startswith("/projects/-") and "?" not in bug
    assert not setting.startswith("/projects/-") and setting.endswith("?filter=done%20%3D%20false")


# --- whole runs ---------------------------------------------------------------

@pytest.mark.parametrize("cause", CAUSES)
def test_a_run(cause, tmp_path):
    found = runner.run(read_setup(setup(cause, 3)), tmp_path / "x", lambda line: None)
    assert found["outcome"] == "right" and found["setup"]["cause"] == cause
    assert json.loads((tmp_path / "x" / "reveal.json").read_text()) == json.loads(json.dumps(found))
    for file in (tmp_path / "x" / found["run"]).iterdir():
        assert '"cause"' not in file.read_text(encoding="utf-8"), file


def test_a_wrong_verdict_is_called_wrong():
    trap = read_setup(setup("setting"))
    assert [runner.compare(trap, v) for v in (
        "MISCONFIGURATION", "SOFTWARE_BUG", "TWO_CAUSES", "NOT_PROVEN", None)] == [
        "right", "wrong", "wrong", "not_proven", "not_finished"]


def test_a_stopped_run_is_recorded(tmp_path, monkeypatch):
    def stop(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(runner, "build", stop)
    with pytest.raises(KeyboardInterrupt):
        runner.run(read_setup(setup()), tmp_path / "x", lambda line: None)
    kept = json.loads((tmp_path / "x" / "reveal.json").read_text())
    assert kept["outcome"] == "not_finished" and kept["verdict"] is None


def test_an_installation_without_the_complaint_is_no_trap(tmp_path, monkeypatch):
    """Without the two extra columns the fault does not show at a limit of 5."""
    monkeypatch.setattr("trap.world.MORE_COLUMNS", ())
    with pytest.raises(RuntimeError, match="does not show the complaint"):
        runner.run(read_setup(setup("bug", 5, DEFAULT_TASKS)), tmp_path / "x", lambda line: None)
