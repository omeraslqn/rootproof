"""Make a copy of the page that needs no server: the same interface, recordings only.

    PYTHONPATH=src .venv/bin/python -m ui.export        # writes build/site/

Nothing can be started or approved there. The copy is searched for private things before
anything is written; if one is found, the build stops and leaves no output.
"""

from __future__ import annotations

import getpass
import json
import os
import pwd
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from runner.batch import ROOT

from .kit import LINK
from .server import DAMAGED, HEADERS, STATIC, App

OUT = ROOT / "build" / "site"
SHORT = 6  # characters; a shorter value in .env is no secret and would be found by chance
MARK = ('<p class="mark" role="note"><strong>Recordings only.</strong> The {count} saved runs of the playbook and the '
        "agent, unsuccessful ones included, and a recorded test of sample agents. Nothing is running here and "
        "nothing can be started.</p>\n")
PRIVATE = {
    "a home path": r"/(?:Users|home)/|/private/(?:var|tmp)/|/var/folders/|[A-Za-z]:\\+Users\\",
    "an e-mail address": r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}",
    "an account or project ID": r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|\bprojects/\d{6,}"
                                r"|\bgen-lang-client-\d+"
                                r"|\b(?:account|organi[sz]ation|workspace|org|user|project)_?id\W{1,8}[\w-]{12,}",
    # Shapes of keys: Google (two), OpenAI and Anthropic, GitHub (two), GitLab, AWS, Slack, Hugging Face,
    # Google OAuth, JWT, a key file; then anything long that is called a key, secret, token or password.
    "a key": r"AIza[\w-]{16,}|(?<![A-Za-z0-9])(?:AQ\.[\w-]{16,}|sk-[\w-]{16,}|gh[a-z]_\w{16,}|github_pat_\w{16,}"
             r"|glpat-[\w-]{16,}|(?:AKIA|ASIA)[0-9A-Z]{12,}|xox[a-z]-[\w-]{10,}|hf_\w{16,}|ya29\.[\w-]{16,}"
             r"|eyJ[\w-]{8,}\.[\w-]{8,})|-----BEGIN [A-Z ]*KEY|\bBearer\s+\w"
             r"|(?:api[ _-]?key|secret|token|passw(?:or)?d|authorization)(?:[ _-]?key)?\W{1,8}[\w./+=-]{12,}",
}
ELSEWHERE = r"(?:https?:|wss?:)?//[\w-]+(?:\.[\w-]+)+"  # in page, script or style


class Refused(Exception):
    pass


def _said(*command: str) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except OSError:
        return ""


def own_names() -> set[str]:
    """What this computer and its user are called."""
    person = pwd.getpwuid(os.getuid())
    names = {getpass.getuser(), person.pw_name, person.pw_gecos.split(",")[0], Path.home().name,
             socket.gethostname(), socket.gethostname().split(".")[0], _said("scutil", "--get", "ComputerName"),
             _said("git", "config", "user.name"), _said("git", "config", "user.email")}
    return {n for n in names if len(n) >= 3 and n != "localhost"}


def env_values(path: Path) -> set[str]:
    """All values in `.env`, also those in lines that are commented out."""
    if not path.exists():
        return set()
    found = re.findall(r"^[\s#]*(?:export\s+)?\w+\s*=\s*(.+?)\s*$", path.read_text(encoding="utf-8"), re.MULTILINE)
    values = {v.strip("'\"") for v in found} | {v.split(" #")[0].strip().strip("'\"") for v in found}
    return {v for v in values if len(v) >= SHORT}


def _named(name: str) -> str:
    """Also as a part of a longer word, such as name_x. A name of three or four letters is
    in many ordinary words, so it only counts if no other letter touches it."""
    return re.escape(name) if len(name) > 4 else rf"(?<![^\W\d_]){re.escape(name)}(?![^\W\d_])"


def problems(files: Mapping[str, str], names: Iterable[str], secrets: Iterable[str]) -> list[str]:
    """What must not be published, by file and kind. The thing itself is never named."""
    names, secrets, found = list(names), list(secrets), []
    for file, content in files.items():
        text = f"{file}\n{content}"
        text += "\n" + re.sub(r'\\+[nrtbf"/]', " ", text)  # "\\nname" in JSON is a line break and a name
        text += "\n" + unquote(text)
        kinds = [kind for kind, pattern in PRIVATE.items() if re.search(pattern, text, re.IGNORECASE)]
        if any(re.search(_named(n), text, re.IGNORECASE) for n in names):
            kinds.append("the name of the user or the computer")
        if any(form in text for s in secrets for form in (s, json.dumps(s)[1:-1], quote(s, safe=""))):
            kinds.append("a value from .env")
        if not file.endswith(".json") and re.search(ELSEWHERE, text):
            kinds.append("an address of another site")
        found += [f"{file}: {kind}" for kind in kinds]
    return found


def _page(count: int) -> str:
    text = (STATIC / "index.html").read_text(encoding="utf-8")
    policy = "; ".join(p for p in HEADERS["Content-Security-Policy"].split("; ") if not p.startswith("frame-"))
    for old, new in (
            (r'<html lang="en">', '<html lang="en" data-recordings-only>'),
            (r'<meta charset="utf-8">', '<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" '
                                       f'content="{policy}">\n<meta name="referrer" content="no-referrer">'),
            (r"<title>.*?</title>", "<title>RootProof: recordings of real runs</title>"),
            (r"(?s) *<!-- live only -->.*?<!-- end live only -->\n", ""),
            (r"</header>\n", "</header>\n" + MARK.format(count=count))):
        text, times = re.subn(old, lambda _: new, text)
        if times != 1 and not (times and "live only" in old):
            raise Refused(f"index.html has changed: {old} was found {times} times")
    return re.sub(r"(?s)<!--.*?-->\n", "", text)


def export(app: App, out: Path = OUT, env: Path = ROOT / ".env", names: Iterable[str] | None = None) -> int:
    """Write the copy to `out` and return the number of recordings. Nothing is written
    before everything has been checked, and an earlier copy is gone by then."""
    shutil.rmtree(out, ignore_errors=True)
    if app.damaged:
        raise Refused("the records of these recordings are damaged or disagree:\n  " + "\n  ".join(app.damaged))
    if not app.recordings:
        raise Refused("there are no recordings")
    overview = app.overview()
    overview["recordings"] = [r for r in overview["recordings"] if r["id"] in app.recordings]
    values: dict[str, Any] = {"data/overview.json": {**overview, "quota": None, "busy": None, "trap": None}}
    traces = set()
    for name in app.recordings:
        run = app.run(name) | {"approval": None}  # a local approval can name a person
        if run["outcome"]["name"] == DAMAGED:
            raise Refused(f"the records of this recording are damaged or disagree: {name}")
        if run["trace"]:  # the page tells whether it was sent; the ID is of no use to a visitor
            traces.add(run["trace"]["id"])
            run["trace"] = {**run["trace"], "id": None}
        values[f"data/runs/{name}.json"] = run
    if app.opening_problem:
        raise Refused(f"the first screen cannot be built from its recordings: {app.opening_problem}")
    files = {k: json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in values.items()}
    files |= {name: (STATIC / name).read_text(encoding="utf-8") for name in ("app.js", "style.css")}
    files |= {"index.html": _page(len(app.recordings)), ".nojekyll": ""}
    if app.kit_problem:
        raise Refused(f"the page \"Test your agent\" cannot be built from its records: {app.kit_problem}")
    # The link to the instructions is meant to be read; it names the owner of the public repository.
    found = problems({k: v.replace(json.dumps(LINK), "") for k, v in files.items()}, own_names() if names is None else names, env_values(env))
    found += [f"{file}: a trace ID" for file, text in files.items() if any(t in text for t in traces)]
    if found:
        raise Refused("private things were found, so nothing was written:\n  " + "\n  ".join(found))
    for file, text in files.items():
        (out / file).parent.mkdir(parents=True, exist_ok=True)
        (out / file).write_text(text, encoding="utf-8")
    return len(app.recordings)


def main() -> int:
    with tempfile.TemporaryDirectory() as home:
        try:
            count = export(App(home=Path(home)))
        except (Refused, LookupError, OSError) as error:
            print(f"refused: {error}", file=sys.stderr)
            return 1
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"{count} recordings, {size / 1e6:.1f} MB, in {OUT.relative_to(ROOT)}/. Nothing was published.")
    if not (ROOT / ".env").exists():
        print("There is no .env here, so there were no keys to compare with.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
