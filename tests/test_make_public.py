"""The masked copy of the history, built from a small repository. No server, no model."""

import base64
import getpass
import gzip
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import make_public as mp  # noqa: E402

PROJECT = "11112222-3333-4444-8555-666677778888"
TRACE = "99990000-3333-4444-8555-666677778888"
KEY = "Zx9" * 12
LOGIN, HOME = getpass.getuser(), str(Path.home())
TEMP = mp.said("getconf", "DARWIN_USER_TEMP_DIR").removesuffix("/").removesuffix("/T")
TEMP_ID = TEMP.rpartition("/")[2]
NOTED = "docs/denetim/dondurma2_on_kontrol.md"


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "original"
    path.mkdir()
    mp.git(path, "init", "--quiet", "--initial-branch=main")
    mp.git(path, "config", "user.name", "Somebody Realname")
    mp.git(path, "config", "user.email", "someone@their-computer.local")
    commit(path, "first", {"log.txt": f"{HOME}/x and {LOGIN}_y\nnameserver[{0}] : 10.0.0.1\n",
                           "docs/PLAN.md": "plan one",
                           "a.json": f'{{"project": "{PROJECT}", "trace_id": "{TRACE}"}}'})
    mp.git(path, "tag", "dondurma-2")
    mp.git(path, "tag", "dondurma-1")
    commit(path, "only notes", {"docs/PLAN.md": "plan two", "docs/teslim/x.md": "draft"})
    commit(path, "last", {"b.txt": PROJECT.replace("-", ""), "a.json": "{}", "pic.png": b"\x89PNG\0\1"})
    return path


def commit(path, message, files):
    for name, content in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_bytes(content if isinstance(content, bytes) else content.encode())
    mp.git(path, "add", ".")
    mp.git(path, "commit", "--quiet", "-m", message)


def show(path, what):
    return mp.git(path, "show", what).decode()


def test_the_copy_is_masked_and_otherwise_the_same(repo, tmp_path):
    before = mp.git(repo, "rev-parse", "HEAD"), mp.git(repo, "status", "--porcelain")
    out = tmp_path / "public"
    assert mp.build(repo, out, tmp_path / "no.env")["commits"] == 3
    assert (mp.git(repo, "rev-parse", "HEAD"), mp.git(repo, "status", "--porcelain")) == before
    assert show(out, "dondurma-2:log.txt") == "/Users/user/x and user_y\nnameserver[0] : <masked-ip>\n"
    assert show(out, "dondurma-2:a.json") == f'{{"project": "<masked-project-id>", "trace_id": "{TRACE}"}}'
    assert show(out, "HEAD:b.txt") == "<masked-project-id>"
    form = "--format=%aI %cI %s"
    assert mp.git(out, "log", form, "HEAD~1") == mp.git(repo, "log", form)
    assert set(mp.git(out, "log", "--all", "--format=%an <%ae>%cn <%ce>").splitlines()) == {mp.AUTHOR * 2}
    assert mp.git(out, "remote") == b""
    assert mp.git(out, "for-each-ref", "--format=%(refname)").split() == [b"refs/heads/main", b"refs/tags/dondurma-2"]
    table = show(out, "HEAD:docs/COMMITS.md")
    for at in ("dondurma-2", "HEAD"):
        old = mp.git(repo, "rev-parse", at).decode().strip()
        new = mp.git(out, "rev-parse", at if at != "HEAD" else "HEAD~1").decode().strip()
        assert f"| `{old}` | `{new}` |" in table


def test_left_out_files_are_in_no_commit_and_are_named(repo, tmp_path):
    out = tmp_path / "public"
    mp.build(repo, out, tmp_path / "no.env")
    texts = [data for _, kind, data in mp.objects(out) if kind == "blob"]
    assert not {b"plan one", b"plan two", b"draft"} & set(texts)
    assert mp.git(out, "log", "--all", "--format=", "--name-only", "--", "docs/PLAN.md", "docs/teslim") == b""
    assert mp.git(out, "show", "--format=%s", "--name-only", "HEAD~2").strip() == b"only notes"  # kept, but empty
    page = show(out, "HEAD:docs/COMMITS.md")
    assert all(f"| `{path}` | {why} |" in page for path, why in mp.LEFT_OUT.items())


def test_a_private_note_is_masked_in_every_version(repo, tmp_path):
    line = "**Koşudan önce, kullanıcıya:** a remark. And more."
    commit(repo, "note", {NOTED: f"one\n{line}\ntwo"})
    commit(repo, "same words elsewhere", {NOTED: f"{line}\nthree", "other.md": line})
    out = tmp_path / "public"
    mp.build(repo, out, tmp_path / "no.env")
    masked = f"**Koşudan önce, kullanıcıya:** {mp.NOTE}"
    assert show(out, f"HEAD~2:{NOTED}") == f"one\n{masked}\ntwo"
    assert show(out, f"HEAD~1:{NOTED}") == f"{masked}\nthree"
    assert show(out, "HEAD~1:other.md") == line


@pytest.mark.skipif(not TEMP.startswith("/var/folders/"), reason="macOS only")
def test_the_temporary_folder_is_masked_when_output_cut_it(repo, tmp_path):
    short = TEMP.split("/")[3]
    commit(repo, "cut", {"cut.txt": f"{TEMP}/T/a\n...ders/{short}/{TEMP_ID}/T/b\n{TEMP[:-9]}\n...{TEMP_ID[-12:]}/T/c\n"})
    out = tmp_path / "public"
    mp.build(repo, out, tmp_path / "no.env")
    assert show(out, "HEAD~1:cut.txt") == "/var/folders/xx/user/T/a\n...ders/xx/user/T/b\n/var/folders/xx/user\n...user/T/c\n"


def test_a_quoted_checksum_that_no_longer_fits_is_named(repo, tmp_path):
    commit(repo, "third", {"own.txt": LOGIN, "sums.txt": hashlib.sha256(LOGIN.encode()).hexdigest()})
    mp.build(repo, tmp_path / "public", tmp_path / "no.env")
    assert "- `sums.txt`: `own.txt`" in show(tmp_path / "public", "HEAD:docs/COMMITS.md")


@pytest.mark.parametrize("text", [
    KEY, KEY[3:16], KEY[:18] + '"\n  "' + KEY[18:], KEY[::-1], KEY.encode().hex(),
    base64.b64encode(b"a" + KEY.encode()).decode(), base64.b64encode(b"ab" + KEY.encode()).decode(),
], ids=["plain", "part", "split", "reversed", "hex", "base64 shifted by 1", "base64 shifted by 2"])
def test_a_key_in_the_history_stops_the_build(repo, tmp_path, text):
    (tmp_path / ".env").write_text(f"#OLD_KEY='{KEY}'\n")
    commit(repo, "third", {"docs/PLAN.md": f"key {text}"})  # in a file that is left out, too
    commit(repo, "fourth", {"docs/PLAN.md": "gone"})
    with pytest.raises(mp.Refused, match="revoke") as error:
        mp.build(repo, tmp_path / "public", tmp_path / ".env")
    assert KEY not in str(error.value) and not (tmp_path / "public").exists()


STOPS = {
    "file name": ({f"{LOGIN}.txt": "x"}, "file name"),
    "binary": ({"pic.png": b"\0" + LOGIN.encode()}, "binary"),
    "base64": ({"c": base64.b64encode(b"a" + HOME.encode() + b"/x")}, "home path"),
    "URL-encoded": ({"c": "".join(f"%{b:02X}" for b in LOGIN.encode())}, "user name"),
    "UTF-16": ({"c": HOME.encode("utf-16")}, "home path"),
    "gzip": ({"c": gzip.compress(HOME.encode())}, "home path"),
    "split": ({"c": f'"{LOGIN[:4]}"\n  + "{LOGIN[4:]}"'}, "user name"),
    "upper case": ({"c": LOGIN.upper()}, "user name"),
    "another e-mail": ({"c": "mail real.person@" + "some-company.net"}, "e-mail"),
    "home network": ({"c": "http://192.168." + "7.20:80"}, "home network"),
}


@pytest.mark.parametrize("files, why", STOPS.values(), ids=STOPS)
def test_what_cannot_be_masked_stops_the_build(repo, tmp_path, files, why):
    commit(repo, "third", files)
    with pytest.raises(mp.Refused, match=why) as error:
        mp.build(repo, tmp_path / "public", tmp_path / "no.env")
    if "left in the copy" in str(error.value):
        assert str(error.value).endswith(" in c")  # the file is named, the value is not
    assert not (tmp_path / "public").exists()


def test_random_bytes_of_a_picture_are_no_e_mail(repo, tmp_path):
    commit(repo, "third", {"pic.png": b"\x89PNG\0\xcc\xfdb@z" + b".U\xa2\0"})
    mp.build(repo, tmp_path / "public", tmp_path / "no.env")


@pytest.mark.parametrize("text", ['{"accountId": "%s"}', "organization=%s", "workspace_id: %s", "userId='%s'"])
def test_other_account_fields_are_masked(repo, tmp_path, text):
    commit(repo, "third", {"c.txt": text % TRACE})
    mp.build(repo, tmp_path / "public", tmp_path / "no.env")
    assert TRACE not in show(tmp_path / "public", "HEAD:c.txt") and "-id>" in show(tmp_path / "public", "HEAD:c.txt")


def test_the_project_version_id_is_masked_and_stops_the_build_elsewhere(repo, tmp_path):
    version = "77770000-3333-4444-8555-666677778888"
    commit(repo, "run", {"spans.jsonl": f'{{"project_version_id": "{version}"}}\n{{"project_version_id": "{version}"}}'})
    mp.build(repo, tmp_path / "public", tmp_path / "no.env")
    assert version not in show(tmp_path / "public", "HEAD~1:spans.jsonl")
    commit(repo, "loose", {"d.txt": version.replace("-", "")})
    with pytest.raises(mp.Refused, match="project version ID"):
        mp.build(repo, tmp_path / "public", tmp_path / "no.env")


@pytest.mark.parametrize("command", ["branch", "tag"])
def test_a_personal_branch_or_tag_name_stops_the_build(repo, tmp_path, command):
    mp.git(repo, command, f"{LOGIN}-work")
    with pytest.raises(mp.Refused, match="branch or tag"):
        mp.build(repo, tmp_path / "public", tmp_path / "no.env")


def test_a_commit_message_is_masked(repo, tmp_path):
    commit(repo, f"by {LOGIN}", {"c": "x"})
    mp.build(repo, tmp_path / "public", tmp_path / "no.env")
    assert mp.git(tmp_path / "public", "log", "-1", "--format=%s", "HEAD~1").strip() == b"by user"


def test_only_an_unconnected_earlier_copy_is_replaced(repo, tmp_path):
    out = tmp_path / "public"
    mp.build(repo, out, tmp_path / "no.env")
    (out / "stray").write_text("x")
    mp.build(repo, out, tmp_path / "no.env")
    assert not (out / "stray").exists()
    mp.git(out, "remote", "add", "origin", "nowhere")
    with pytest.raises(mp.Refused, match="by hand"):
        mp.build(repo, out, tmp_path / "no.env")
    (tmp_path / "mine").mkdir()
    with pytest.raises(mp.Refused, match="by hand"):
        mp.build(repo, tmp_path / "mine", tmp_path / "no.env")
    assert (tmp_path / "mine").exists() and out.exists()


def test_the_lists_name_real_files():
    """A misspelt name would leave nothing out."""
    if mp.git(mp.ROOT, "ls-files", "docs/COMMITS.md"):
        pytest.skip("this is the copy")
    names = mp.git(mp.ROOT, "log", "--all", "--format=", "--name-only").decode().splitlines()
    for path in [*mp.LEFT_OUT, *(path for path, _ in mp.NOTES)]:
        assert any(name == path or path.endswith("/") and name.startswith(path) for name in names), path
