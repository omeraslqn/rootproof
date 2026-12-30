"""The two ways for a visitor to try the environment: the setup script and the GitHub workflow.
Read as text, or stopped at the first check: nothing is installed and nothing is sent."""

import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "setup_judge.sh"
WORKFLOW = (ROOT / ".github" / "workflows" / "try-on-mac.yml").read_text(encoding="utf-8")


@pytest.mark.parametrize("tool, body, message", [
    ("uname", '[ "$1" = -s ] && echo Linux || echo x86_64', "needs an Apple silicon Mac"),
    ("xcode-select", "exit 2", "xcode-select --install"),
    ("git", "exit 128", "not a git clone"),
])
def test_setup_says_what_is_missing(tmp_path, tool, body, message):
    for name, text in {"uname": '[ "$1" = -s ] && echo Darwin || echo arm64', "xcode-select": "exit 0",
                       "git": "exit 0", tool: body, "uv": "exit 99"}.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{text}\n")
        (tmp_path / name).chmod(0o755)
    done = subprocess.run(["/bin/sh", str(SCRIPT)], capture_output=True, text=True,
                          env={**os.environ, "PATH": f"{tmp_path}:/usr/bin:/bin"})
    assert done.returncode == 1 and message in done.stderr


def test_workflow_is_free_read_only_and_pinned():
    assert re.findall(r"runs-on: (.*)", WORKFLOW) == ["macos-15"]  # standard, arm64
    assert "permissions:\n  contents: read\n\njobs:" in WORKFLOW and "secrets." not in WORKFLOW
    uses = re.findall(r"uses: (\S+)", WORKFLOW)
    assert uses and all(re.fullmatch(r"actions/[a-z-]+@[0-9a-f]{40}", name) for name in uses)


def test_inputs_reach_the_script_only_as_environment_variables():
    lines = [line.strip() for line in WORKFLOW.splitlines() if "${{" in line and "inputs" in line]
    assert lines == ["AGENT: ${{ inputs.agent }}", "ROUNDS: ${{ inputs.rounds }}"]
