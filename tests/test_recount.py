"""The count of the main test with Python alone."""

import json
import shutil
import subprocess
import sys

import pytest

from runner.batch import ROOT

sys.path.append(str(ROOT / "scripts"))
from recount import PUBLISHED, recount  # noqa: E402


@pytest.fixture
def copy(tmp_path):
    (tmp_path / "src/scorer").mkdir(parents=True)
    shutil.copy(ROOT / "src/scorer/heldout_truth.json", tmp_path / "src/scorer")
    for file in (ROOT / "runs/stageB/main").glob("k*/*"):
        if file.name in ("result.json", "events.jsonl"):
            target = tmp_path / file.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, target)
    return tmp_path


def test_the_published_numbers_are_in_the_archive():
    done = subprocess.run([sys.executable, "-I", "-S", ROOT / "scripts/recount.py"], capture_output=True, text=True)
    assert done.returncode == 0 and "These are the published numbers." in done.stdout
    assert [f"{n} of 18" in line for n, line in zip((" 3", "12", "10"), done.stdout.splitlines())] == [True] * 3


def test_a_changed_verdict_changes_the_count(copy):
    assert recount(copy) == PUBLISHED
    file = next(f for f in sorted(copy.glob("runs/stageB/main/k4_*/result.json"))
                if json.loads(f.read_text())["verdict"] == "MISCONFIGURATION")
    file.write_text(json.dumps(json.loads(file.read_text()) | {"verdict": "SOFTWARE_BUG"}))
    assert recount(copy)["k4"] == (17, 11, *PUBLISHED["k4"][2:])


def test_a_missing_or_repeated_run_is_no_count(copy):
    folder = next(copy.glob("runs/stageB/main/k1_*"))
    shutil.copytree(folder, folder.with_name(folder.name + "again"))
    with pytest.raises(ValueError, match="unexpected run"):
        recount(copy)
    shutil.rmtree(folder.with_name(folder.name + "again"))
    shutil.rmtree(folder)
    with pytest.raises(ValueError, match="k1: 23 of 24"):
        recount(copy)
