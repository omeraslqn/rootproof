"""The masked copy of the history, built from a small repository. No server, no model."""

import getpass
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import make_public as mp  # noqa: E402

PROJECT = "11112222-3333-4444-8555-666677778888"
TRACE = "99990000-3333-4444-8555-666677778888"
KEY = "Zx9" * 12


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "original"
    path.mkdir()
    mp.git(path, "init", "--quiet", "--initial-branch=main")
    mp.git(path, "config", "user.name", "Somebody Realname")
    mp.git(path, "config", "user.email", "someone@their-computer.local")
    commit(path, "first", {"log.txt": f"{Path.home()}/x and {getpass.getuser()}_y\nnameserver[0] : <masked-ip>\n",
                           "a.json": f'{{"project": "{PROJECT}", "trace_id": "{TRACE}"}}'})
    mp.git(path, "tag", "frozen")
    commit(path, "second", {"b.txt": PROJECT.replace("-", ""), "a.json": "{}", "pic.png": b"\x89PNG\0\1"})
    return path


def commit(path, message, files):
    for name, content in files.items():
        (path / name).write_bytes(content if isinstance(content, bytes) else content.encode())
    mp.git(path, "add", ".")
    mp.git(path, "commit", "--quiet", "-m", message)


def show(path, what):
    return mp.git(path, "show", what).decode()


def test_the_copy_is_masked_and_otherwise_the_same(repo, tmp_path):
    before = mp.git(repo, "rev-parse", "HEAD"), mp.git(repo, "status", "--porcelain")
    out = tmp_path / "public"
    assert mp.build(repo, out, tmp_path / "no.env")["commits"] == 2
    assert (mp.git(repo, "rev-parse", "HEAD"), mp.git(repo, "status", "--porcelain")) == before
    assert show(out, "frozen:log.txt") == "/Users/user/x and user_y\nnameserver[0] : <masked-ip>\n"
    assert show(out, "frozen:a.json") == f'{{"project": "<masked-project-id>", "trace_id": "{TRACE}"}}'
    assert show(out, "HEAD:b.txt") == "<masked-project-id>"
    form = "--format=%aI %cI %s"
    assert mp.git(out, "log", form, "HEAD~1") == mp.git(repo, "log", form)
    assert set(mp.git(out, "log", "--all", "--format=%an <%ae>%cn <%ce>").splitlines()) == {mp.AUTHOR * 2}
    assert mp.git(out, "remote") == b""
    table = show(out, "HEAD:docs/COMMITS.md")
    for at in ("frozen", "HEAD"):
        old = mp.git(repo, "rev-parse", at).decode().strip()
        new = mp.git(out, "rev-parse", at if at == "frozen" else "HEAD~1").decode().strip()
        assert f"| `{old}` | `{new}` |" in table


def test_a_quoted_checksum_that_no_longer_fits_is_named(repo, tmp_path):
    import hashlib
    commit(repo, "third", {"own.txt": getpass.getuser(),
                           "sums.txt": hashlib.sha256(getpass.getuser().encode()).hexdigest()})
    mp.build(repo, tmp_path / "public", tmp_path / "no.env")
    assert "- `sums.txt`: `own.txt`" in show(tmp_path / "public", "HEAD:docs/COMMITS.md")


def test_a_key_in_the_history_stops_the_build(repo, tmp_path):
    (tmp_path / ".env").write_text(f"#OLD_KEY='{KEY}'\n")
    commit(repo, "third", {"c.txt": f"key {KEY}"})
    commit(repo, "fourth", {"c.txt": "gone"})
    with pytest.raises(mp.Refused, match="revoke") as error:
        mp.build(repo, tmp_path / "public", tmp_path / ".env")
    assert KEY not in str(error.value) and not (tmp_path / "public").exists()


@pytest.mark.parametrize("files, why", [
    ({f"{getpass.getuser()}.txt": "x"}, "file name"),
    ({"pic.png": b"\0" + getpass.getuser().encode()}, "binary"),
])
def test_what_a_replacement_would_spoil_stops_the_build(repo, tmp_path, files, why):
    commit(repo, "third", files)
    with pytest.raises((mp.Refused, subprocess.CalledProcessError), match=why):
        mp.build(repo, tmp_path / "public", tmp_path / "no.env")


def test_an_existing_folder_is_not_overwritten(repo, tmp_path):
    with pytest.raises(mp.Refused, match="exists"):
        mp.build(repo, tmp_path, tmp_path / "no.env")
