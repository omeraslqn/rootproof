"""Build a copy of this repository, with its history, that can be made public.

    python scripts/make_public.py [--out build/public]

Every commit of `main` is written again. Personal paths, names and account IDs get fixed
replacements, the files in LEFT_OUT are dropped from every commit, and the lines in NOTES are masked.
Dates, order and messages stay, also of commits that become empty. The original is only read,
nothing is sent anywhere, and the copy has no remote. Personal values are read at run time from this
computer, .env and the history; none is printed or written down. The run ends with a check of every
object of the copy. An earlier copy in the same place is replaced; if anything fails, none is left.
"""

import argparse
import base64
import getpass
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote_to_bytes

ROOT = Path(__file__).resolve().parent.parent
AUTHOR = b"RootProof <noreply@rootproof.invalid>"  # .invalid is reserved: nobody can own it
BRANCH, TAGS = "main", ("dondurma-2",)  # nothing else is copied

# Every file that is in the original but not in the copy, and why. A name ending in / is a folder.
LEFT_OUT = {
    "docs/DURUM.md": "status and to-do list between working sessions",
    "docs/PLAN.md": "the instructions the author gave the coding agents",
    "docs/teslim/": "drafts of the submission text and the video script",
    "docs/arastirma/kayit_adimlari.md": "notes on registering for the contest",
    "docs/arastirma/yarisma_kurallari.md": "notes on the contest rules and announcements",
    "docs/denetim/juri_degerlendirmesi.md": "an agent's guess at a jury score; names other teams",
    "docs/denetim/teslim_metni.md": "review of the submission drafts",
    "docs/denetim/video.md": "review of the video drafts",
    "docs/devir/video.md": "working notes on the video",
    "docs/denetim/yayin.md": "review of this copy",
    "docs/devir/yayin.md": "working notes on this copy",
    "runs/audit_stage0/plan_compare.py": "compares docs/PLAN.md with a chat message",
    "runs/audit_stage0/plan_compare.txt": "output of plan_compare.py",
    "scripts/video/": "makes the demo video from a script in docs/teslim/; cannot run without it",
}
# Remarks on the author's computer and working hours inside files that stay: (file, what is masked).
NOTE = "<private note removed>"
NOTES = [(path, re.compile(pattern.encode())) for path, pattern in (
    ("docs/denetim/dondurma2_on_kontrol.md", r"(?<=\*\*Koşudan önce, kullanıcıya:\*\* )[^\n]+"),
    ("docs/denetim/asama1_son.md", r"(?<=23\.12\.2026\. )[^.\n]+ için(?= denetim yarıda durdu)"),
    ("docs/denetim/asama2_kapi.md", r"(?<=karar verilmedi\.\*\* )[^.\n]+ için(?= duruldu)"),
    ("docs/devir/arayuz.md", r"(?<=17\.45; )[^)\n]+ için(?= durduruldu\))"),
    ("docs/yeni_dunyalar/DENETIM.md", r"(?<=tur 2 )[^|\n]+ için(?= 16\.56'da durduruldu)"),
)]

UUID = rb"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
FIELD = rb"[\\\"'`]*\s?[:=/]\s?[\\\"'`]*(" + UUID + rb")"
# Where Future AGI and the coding tool write an ID of an account or of what belongs to it.
IDS = {
    b"project": re.compile(rb"project(?:_?[iI]d)?" + FIELD + rb"|/observe/(" + UUID + rb")"),
    b"organization": re.compile(rb"org(?:ani[sz]ation)?(?:_?[iI]d)?" + FIELD),
    b"workspace": re.compile(rb"workspace(?:_?[iI]d)?" + FIELD),
    b"account": re.compile(rb"account(?:_?[iI]d)?" + FIELD),
    b"user": re.compile(rb"(?:annotator|user)(?:_?[iI]d)?" + FIELD),
    b"queue": re.compile(rb"queue_?(?:[iI]d|[iI]tem)" + FIELD),
    b"session": re.compile(rb"transcript (" + UUID + rb")\.jsonl"),
}
# A new one for every run, so it is masked where it stands and not looked up as a value.
VERSION = re.compile(rb"(project_?[vV]ersion_?[iI]d[\\\"'`]*\s?[:=/]\s?[\\\"'`]*)(" + UUID.replace(b"}-", b"}-?") + rb")")
ANY_ID = re.compile(UUID.replace(b"}-", b"}-?"))
ROUTER = re.compile(rb"(nameserver\[\d+\] : )(?:\d{1,3}\.){3}\d{1,3}")
# An address of a home network or an e-mail address stops the build unless it is made up.
HOME_IP = re.compile(rb"(?<![\d.])(?:10\.\d{1,3}|192\.168|169\.254|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?![\d.])")
MADE_UP_IPS = {b"10.0.0.1", b"192.168.1.5"}  # in tests
AT = re.compile(rb"(?<=[A-Za-z0-9_])@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z][A-Za-z0-9-]+")
AT_IN_BINARY = re.compile(rb"(?<=[A-Za-z0-9_]{3})@[A-Za-z0-9-]{3,}(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,}")  # not by chance
MADE_UP_MAIL = re.compile(rb".*@(?:example\.(?:com|org|invalid).*|evil\.test|their-computer\.local)"
                          rb"|noreply@(?:anthropic\.com|rootproof\.invalid)")


class Refused(Exception):
    pass


def git(repo: Path, *args: str) -> bytes:
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}  # do not even refresh the index of the original
    return subprocess.run(["git", "-C", str(repo), *args], check=True, stdout=subprocess.PIPE, env=env).stdout


def said(*command: str) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def objects(repo: Path, share: tuple[int, int] = (0, 1)):
    """Every object that the repository holds, reachable or not: (hash, type, content).
    `share` (i, n) gives the i-th of n parts."""
    with subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch", "--batch-all-objects", "--unordered"],
                          stdout=subprocess.PIPE) as process:
        while head := process.stdout.readline():
            sha, kind, size = head.split()
            data = process.stdout.read(int(size))
            process.stdout.read(1)
            if int(sha[:4], 16) % share[1] == share[0]:
                yield sha.decode(), kind.decode(), data


def left_out(path: str) -> bool:
    return any(path == name or name.endswith("/") and path.startswith(name) for name in LEFT_OUT)


# --- what is personal -------------------------------------------------------------

class Rule(NamedTuple):
    kind: str
    part: bytes  # stands in every text that the pattern matches; much faster to look for
    pattern: re.Pattern
    new: bytes
    value: bytes  # the whole personal value


def literal(kind: str, value: str, new: str) -> Rule:
    return Rule(kind, value.encode(), re.compile(re.escape(value.encode())), new.encode(), value.encode())


def cut(kind: str, value: str, least: int, new: str, end: str = "", before: str = "") -> list[Rule]:
    """The value, also when output cut it off at the end or at the start, down to `least` characters."""
    tail, head = "", ""
    for char in reversed(value[least:]):
        tail = f"(?:{re.escape(char)}{tail})?"
    for char in value[:-least]:
        head = f"(?:{head}{re.escape(char)})?"
    return [Rule(kind, part.encode(), re.compile(pattern.encode()), new.encode(), value.encode()) for part, pattern in (
        (value[:least], before + re.escape(value[:least]) + tail + end),
        (value[-least:], head + re.escape(value[-least:])))]


def replacements(repo: Path) -> list[Rule]:
    """In the order in which they are applied."""
    login, home = getpass.getuser(), str(Path.home())
    # Cut-off output: a shorter start of the home path, but not of another word.
    rules = cut("home path", home, len("/Users/") + 4, "/Users/user", end="(?![A-Za-z0-9_])")[:1]
    temp = re.fullmatch(r"/var/folders/(\w+)/(\w{8,})/T/?", said("getconf", "DARWIN_USER_TEMP_DIR"))
    if temp:
        short, long = temp.groups()
        rules += cut("temporary folder", long, 8, "user")
        rules.append(Rule("temporary folder", b"/" + short.encode(), re.compile(
            rf"(?<=folders/){short}(?![A-Za-z0-9_])|(?<=/){short}(?=/user\b)".encode()), b"xx", long.encode()))
    texts = [literal("user name", login, "user")]
    people = set(git(repo, "log", "--all", "--format=%an%n%cn").decode().splitlines())
    mails = set(git(repo, "log", "--all", "--format=%ae%n%ce").decode().splitlines())
    for person in people | {said("id", "-F")} - {""}:
        texts += [literal("name", part, "<masked-name>") for part in {person, *person.split()} if len(part) > 4]
    texts += [literal("e-mail", mail, "<masked-email>") for mail in mails]
    hosts = {socket.gethostname(), said("scutil", "--get", "ComputerName"), said("scutil", "--get", "LocalHostName")}
    hosts |= {mail.partition("@")[2] for mail in mails if mail.endswith((".local", ".lan", ".home"))}
    texts += [literal("computer name", h, "<masked-host>") for h in hosts | {h.split(".")[0] for h in hosts}
              if len(h) > 4 and h != "localhost"]
    ids = {match.group(match.lastindex): kind.decode() for _, type_, data in objects(repo) if type_ == "blob"
           for kind, pattern in IDS.items() for match in pattern.finditer(data)}
    for value, kind in ids.items():
        texts += [literal(f"{kind} ID", form, f"<masked-{kind}-id>")
                  for form in (value.decode(), value.decode().replace("-", ""))]
    return rules + sorted({t.value: t for t in reversed(texts)}.values(), key=lambda t: -len(t.value))


def version_ids(repo: Path) -> set[bytes]:
    return {match.group(2).replace(b"-", b"") for _, _, data in objects(repo) for match in VERSION.finditer(data)}


def secrets(path: Path) -> list[bytes]:
    """The keys in .env, commented ones too."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    values = {v.strip("'\"") for v in re.findall(r"^[\s#]*\w+=(\S+)", text, re.MULTILINE)}
    return [v.encode() for v in sorted(values) if len(v) >= 16 and not v.startswith("http")]


class Cleaner:
    def __init__(self, rules: list[Rule]) -> None:
        self.rules, self.counts = rules, Counter()

    def __call__(self, data: bytes, paths: set[str] = frozenset()) -> bytes:
        before = data
        for rule in self.rules:
            if rule.part in data:
                data, n = rule.pattern.subn(lambda _: rule.new, data)
                self.counts[rule.kind] += n
        if b"nameserver[" in data:
            data, n = ROUTER.subn(rb"\1<masked-ip>", data)
            self.counts["address in the home network"] += n
        if b"roject" in data:
            data, n = VERSION.subn(rb"\1<masked-project-version-id>", data)
            self.counts["project version ID"] += n
        for path, pattern in NOTES:
            if path in paths:
                data, n = pattern.subn(NOTE.encode(), data)
                self.counts["private note"] += n
        if data != before and b"\0" in before:
            raise Refused("a binary file holds a personal value; look at it by hand")
        return data


# --- look for personal values in any form -----------------------------------------

def base64_forms(value: bytes) -> list[bytes]:
    """What stays the same of the value in base64, wherever it begins in the encoded text."""
    return [encoded for encode in (base64.b64encode, base64.urlsafe_b64encode) for shift in range(3)
            if len(encoded := encode(b"\0" * shift + value).rstrip(b"=")[4 if shift else 0:-2]) >= 8]


class Search:
    def __init__(self, rules: list[Rule], keys: list[bytes], versions: set[bytes] = frozenset()) -> None:
        words, self.exact, self.versions = set(), set(), versions
        for kind, value in {(r.kind, r.value) for r in rules}:
            words |= {(kind, form.lower()) for form in (
                value, json.dumps(value.decode())[1:-1].encode(), value.decode().encode("utf-16-le"),
                value.decode().encode("utf-16-be"), value.hex().encode())}
            if len(value) >= 8:
                self.exact |= {(kind, form) for form in base64_forms(value)}
            if kind == "temporary folder":  # any 8 characters of it in a row
                words |= {(kind, value[i:i + 8].lower()) for i in range(len(value) - 7)}
        login = getpass.getuser().lower().encode()
        words |= {("home path", b"/users/" + login[:4]), ("user name", b"/" + login[:5])}
        self.words = sorted(words)
        self.keys = []  # (key, pieces of which one stands in any 12 characters in a row)
        for key in keys:
            self.keys.append((key, [key[i:i + 8] for i in range(0, len(key) - 7, 5)] + [key[-8:]]))
            for form in (key[::-1], key.hex().encode(), key.hex().upper().encode(), *base64_forms(key)):
                self.keys.append((form, [form[:16], form[len(form) // 2 - 8:len(form) // 2 + 8], form[-16:]]))

    def __call__(self, data: bytes, only_keys: bool = False) -> set[str]:
        found = set()
        # As it is; URL-encoded; split over lines or by quotes.
        joined = data.replace(b"\\n", b"").translate(None, b" \t\r\n\"'`\\+,|")
        views = [(data, 1), (joined, 8)] + ([(unquote_to_bytes(data), 1)] if b"%" in data else [])
        for view, least in views:
            for key, pieces in self.keys:
                if any(p in view for p in pieces) and any(key[i:i + 12] in view for i in range(len(key) - 11)):
                    found.add("key")
            if only_keys:
                continue
            small = view.lower()
            found |= {kind for kind, word in self.words if len(word) >= least and word in small}
            found |= {kind for kind, form in self.exact if form in view}
            if least == 1:
                found |= {kind.decode() + " ID" for kind, pattern in IDS.items() if pattern.search(view)}
                if VERSION.search(view) or self.versions & {i.replace(b"-", b"") for i in ANY_ID.findall(view)}:
                    found.add("project version ID")
                for at in (AT_IN_BINARY if b"\0" in data else AT).finditer(view):
                    name = re.search(rb"[A-Za-z0-9._%+-]+\Z", view[max(0, at.start() - 64):at.start()]).group()
                    if not MADE_UP_MAIL.fullmatch(name + at.group()):
                        found.add("e-mail")
                if set(HOME_IP.findall(view)) - MADE_UP_IPS:
                    found.add("address in the home network")
        for inside in unpacked(data):
            found |= self(inside, only_keys)
        return found


def unpacked(data: bytes) -> list[bytes]:
    if data.startswith(b"\x1f\x8b"):
        return [gzip.decompress(data)]
    if data.startswith(b"PK\3\4"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return [archive.read(name) for name in archive.namelist()]
    return []


def search_share(repo: Path, search: Search, share: tuple[int, int], only_keys: bool) -> list[tuple[str, str]]:
    return [(kind, sha) for sha, _, data in objects(repo, share) for kind in search(data, only_keys)]


def search_all(repo: Path, search: Search, only_keys: bool = False) -> dict[str, list[str]]:
    """Personal values in any object of the repository: kind -> the files, or hashes of other objects."""
    n = min(6, os.cpu_count() or 1)
    with ProcessPoolExecutor(n) as pool:
        shares = pool.map(search_share, [repo] * n, [search] * n, [(i, n) for i in range(n)], [only_keys] * n)
        found = [hit for share in shares for hit in share]
    names, by_kind = {}, defaultdict(set)
    if found:
        lines = git(repo, "rev-list", "--all", "--objects").decode().splitlines()
        names = {sha: name for sha, _, name in (line.partition(" ") for line in lines) if name}
    for kind, sha in found:
        by_kind[kind].add(names.get(sha, sha))
    return {kind: sorted(where) for kind, where in by_kind.items()}


# --- write the history again ------------------------------------------------------

def rewrite(repo: Path, out: Path, clean: Cleaner, paths: dict[str, set[str]]) -> dict[str, str]:
    """Returns old hash -> new hash of every commit. `paths`: the files to copy, blob -> its names."""
    source = subprocess.Popen(["git", "-C", str(repo), "fast-export", "--show-original-ids", "--signed-tags=abort",
                               "--reencode=no", BRANCH, *(f"refs/tags/{tag}" for tag in TAGS)], stdout=subprocess.PIPE)
    marks = out / ".git" / "marks"
    target = subprocess.Popen(["git", "-C", str(out), "fast-import", "--quiet", f"--export-marks={marks}"],
                              stdin=subprocess.PIPE)
    old, mark, kind, blob = {}, b"", b"", b""
    for line in source.stdout:
        if line.startswith((b"blob", b"commit ", b"tag ", b"reset ")):
            kind, blob = line.split()[0], b""
        if kind == b"blob":  # hold it back until its hash says whether a copied file has it
            if line.startswith(b"data "):
                data = source.stdout.read(int(line[5:]))
                if sha in paths:
                    data = clean(data, paths[sha])
                    target.stdin.write(blob + b"data %d\n" % len(data) + data + b"\n")
            else:
                blob += line if line.startswith((b"blob", b"mark ")) else b""
                sha = line.split()[1].decode() if line.startswith(b"original-oid ") else ""
            continue
        if line.startswith(b"data "):
            data = clean(source.stdout.read(int(line[5:])))
            target.stdin.write(b"data %d\n" % len(data) + data)
            continue
        if line.startswith(b"mark "):
            mark = line[5:].strip()
        elif line.startswith(b"original-oid "):
            if kind == b"commit":
                old[mark] = line.split()[1].decode()
        elif line.startswith((b"author ", b"committer ", b"tagger ")):
            line = line.split(b" ")[0] + b" " + AUTHOR + line[line.rindex(b">") + 1:]
        elif line.startswith((b"M ", b"D ")):
            name = line.split(b" ", 3 if line.startswith(b"M ") else 1)[-1].strip().strip(b'"')
            if left_out(name.decode()):
                continue
            if clean(line) != line:
                raise Refused("a file name holds a personal value")
        target.stdin.write(line)
    target.stdin.close()
    if source.wait() or target.wait():
        raise Refused("git could not write the history again")
    new = dict(line.split() for line in marks.read_bytes().splitlines())
    marks.unlink()
    return {sha: new[mark].decode() for mark, sha in old.items()}


# --- check the copy ---------------------------------------------------------------

def tree(repo: Path, commit: str) -> dict[str, tuple[bytes, str]]:
    rows = (row.split(b"\t", 1) for row in git(repo, "ls-tree", "-r", "-z", commit).split(b"\0") if row)
    return {path.decode(): (head.split()[0], head.split()[2].decode()) for head, path in rows}


def kept(repo: Path, commit: str) -> dict[str, tuple[bytes, str]]:
    return {path: entry for path, entry in tree(repo, commit).items() if not left_out(path)}


def kept_blobs(repo: Path) -> dict[str, set[str]]:
    """Blob -> its names, for every file version that is copied."""
    paths = defaultdict(set)
    for commit in git(repo, "rev-list", BRANCH, *TAGS).decode().split():
        for path, (_, sha) in kept(repo, commit).items():
            paths[sha].add(path)
    return dict(paths)


def blob_hash(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def compare(repo: Path, out: Path, commits: dict[str, str], clean: Cleaner, paths: dict[str, set[str]]) -> dict[str, dict]:
    """Stops at any difference but the replacements and LEFT_OUT. Returns the changed files:
    old blob -> its paths and its old SHA-256."""
    form = "--format=%aI %cI %T%n%B"
    for old, new in commits.items():
        a, b = (git(r, "show", "-s", form, sha).split(b"\n", 1) for r, sha in ((repo, old), (out, new)))
        if a[0].split()[:2] != b[0].split()[:2] or clean(a[1]) != b[1]:
            raise Refused(f"date or message differs in {old}")
        parents = [commits[p] for p in git(repo, "show", "-s", "--format=%P", old).decode().split()]
        if parents != git(out, "show", "-s", "--format=%P", new).decode().split():
            raise Refused(f"order differs at {old}")
    wanted = {f"refs/heads/{BRANCH}": BRANCH, **{f"refs/tags/{tag}": tag for tag in TAGS}}
    wanted = {ref: commits[git(repo, "rev-parse", f"{name}^{{commit}}").decode().strip()] for ref, name in wanted.items()}
    refs = (line.split() for line in git(out, "for-each-ref", "--format=%(refname) %(objectname)").decode().splitlines())
    if dict(refs) != wanted:
        raise Refused("branches or tags differ")
    expected, changed = {}, {}
    for sha, kind, data in objects(repo):
        if kind == "blob" and sha in paths:
            expected[sha] = blob_hash(clean(data, paths[sha]))
            if expected[sha] != sha:
                changed[sha] = {"paths": paths[sha], "sha256": hashlib.sha256(data).hexdigest()}
    for old, new in commits.items():
        if {p: (mode, expected[sha]) for p, (mode, sha) in kept(repo, old).items()} != tree(out, new):
            raise Refused(f"files differ in {old}")
    if extra := {sha for sha, kind, _ in objects(out) if kind == "blob"} - set(expected.values()):
        raise Refused(f"{len(extra)} files in the copy belong to no commit")
    return changed


# --- the page that explains it ----------------------------------------------------

def quoted_checksums(repo: Path, changed: dict[str, dict]) -> dict[str, list[str]]:
    """Files at the last commit that quote the SHA-256 of a file whose bytes changed."""
    wanted, quoted = {c["sha256"]: sorted(c["paths"]) for c in changed.values()}, defaultdict(set)
    texts = {sha: path for path, (_, sha) in kept(repo, BRANCH).items()}
    for sha, _, data in objects(repo):
        if sha in texts:
            for found in set(re.findall(rb"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", data)):
                if found.decode() in wanted:
                    quoted[texts[sha]] |= set(wanted[found.decode()])
    return {path: sorted(of) for path, of in sorted(quoted.items())}


def page(repo: Path, commits: dict[str, str], clean: Cleaner, changed: dict[str, dict]) -> str:
    now = [path for path, (_, sha) in kept(repo, BRANCH).items() if sha in changed]
    main = [p for p in now if p.startswith(("runs/stage4/main/", "runs/stageB/main/"))]
    code = sorted(p for p in {p for c in changed.values() for p in c["paths"]} if p.startswith("src/"))
    noted = sorted({p for c in changed.values() for p in c["paths"]} & {path for path, _ in NOTES})
    quoted = quoted_checksums(repo, changed)
    kinds: dict[str, set[str]] = {"private note": {NOTE}, "address in the home network": {"<masked-ip>"},
                                   "project version ID": {"<masked-project-version-id>"}}
    for rule in clean.rules:
        kinds.setdefault(rule.kind, set()).add(rule.new.decode())
    kinds.pop("temporary folder", None)
    if clean.counts["temporary folder"]:
        kinds["temporary folder of the computer"] = {"/var/folders/xx/user"}
        clean.counts["temporary folder of the computer"] = 1
    tags = {git(repo, "rev-parse", f"{tag}^{{commit}}").decode().strip(): tag for tag in TAGS}
    lines = [
        "# What differs from the original history", "",
        "This history was rewritten to leave out internal working notes and to mask personal paths, names, account IDs "
        "and a few private remarks. Dates, order and messages of all commits are unchanged, and so is every other "
        "file. A commit that touched only files that were left out is still here and is empty.", "",
        "Notes and raw records name commits by their old hash. The table at the end gives the new one. "
        "The author and committer of every commit now read "
        f"`{AUTHOR.decode()}`. This page is the only commit that was added. The copy was made with "
        "`scripts/make_public.py`, which holds the same list of files.", "",
        "## Files left out", "",
        "They are missing from every commit. They are internal working notes, or tools that need them, not raw records of "
        "the experiment. Raw records, failed runs, results, protocols and audits of the experiment stay. Some notes, "
        "older versions of the README and `CLAUDE.md` still name these files.", "",
        "| File | What it is |", "|---|---|", *(f"| `{path}` | {why} |" for path, why in LEFT_OUT.items()), "",
        "Notes that say the history still holds account IDs or local paths describe the original, not this copy.", "",
        "## Replacements in files", "", "| What | Now reads |", "|---|---|",
        *(f"| {kind} | {', '.join(f'`{n}`' for n in sorted(new))} |" for kind, new in sorted(kinds.items())
          if clean.counts[kind]), "",
        *(["Private notes are remarks on the author's computer and working hours. They were masked in: "
           + ", ".join(f"`{p}`" for p in noted) + ".", ""] if noted else []),
        "## Checksums", "",
        f"The replacements changed the bytes of {len(changed)} file versions; {len(now)} files of the last commit are "
        f"affected, {len(main)} of them in the two main runs (`runs/stage4/main`, `runs/stageB/main`)"
        + (f", all named {' or '.join(f'`{n}`' for n in sorted({Path(p).name for p in main}))}" if main else "") + ". "
        + ("No file under `src/` changed in any commit, so the code fingerprints in the run records still match."
           if not code else "Files under `src/` changed too, so code fingerprints in run records may no longer match: "
           + ", ".join(f"`{p}`" for p in code) + "."), "",
        *(["These files quote the SHA-256 of a file whose bytes changed. The quoted value belongs to the unmasked "
           "original and does not match here:", "",
           *(f"- `{path}`: " + ", ".join(f"`{p}`" for p in of) for path, of in quoted.items())] if quoted else
          ["No file quotes the full SHA-256 of a file that changed."]), "",
        "## Commits", "",
        "The earlier freeze, which the notes call `dondurma-1`, is the commit with the old hash `df6657c`.", "",
        "| Old | New | Tag |", "|---|---|---|",
        *(f"| `{old}` | `{new}` | {tags.get(old, '')} |" for old, new in commits.items()), ""]
    return "\n".join(lines)


def remove_earlier(out: Path) -> None:
    """Only a copy that this script made and that was not connected to anything."""
    if not out.exists():
        return
    config = out / ".git" / "config"
    own = config.exists() and AUTHOR.split(b"<")[1][:-1] in config.read_bytes()
    if not own or git(out, "remote"):
        raise Refused(f"{out} exists and is not an unconnected copy made by this script; remove it by hand")
    shutil.rmtree(out)


def build(repo: Path, out: Path, env: Path) -> dict[str, object]:
    remove_earlier(out)
    clean = Cleaner(replacements(repo))
    search = Search(clean.rules, secrets(env), version_ids(repo))
    if search_all(repo, search, only_keys=True):
        raise Refused("a value of .env is in the history; revoke that key before anything else")
    names = git(repo, "for-each-ref", "--format=%(refname)")
    if clean(names) != names or search(names):
        raise Refused("the name of a branch or tag holds a personal value")
    clean.counts.clear()
    try:
        return write(repo, out, clean, search)
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)  # a copy that failed must not lie around
        raise


def write(repo: Path, out: Path, clean: Cleaner, search: Search) -> dict[str, object]:
    out.mkdir(parents=True)
    git(out, "init", "--quiet", "--template=", f"--initial-branch={BRANCH}")
    git(out, "config", "user.name", AUTHOR.decode().split(" <")[0])
    git(out, "config", "user.email", AUTHOR.decode().split("<")[1][:-1])
    paths = kept_blobs(repo)
    commits = rewrite(repo, out, clean, paths)
    counts = Counter(clean.counts)
    changed = compare(repo, out, commits, clean, paths)
    clean.counts = Counter(counts)
    git(out, "checkout", "--quiet", BRANCH)
    text = page(repo, commits, clean, changed)
    (out / "docs").mkdir(exist_ok=True)
    (out / "docs" / "COMMITS.md").write_text(text, encoding="utf-8")
    git(out, "add", "docs/COMMITS.md")
    git(out, "commit", "--quiet", "-m", "Add the table of old and new commit hashes\n\n"
        "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>")
    git(out, "repack", "-a", "-d", "-f", "-q")  # fast-import packs loosely
    if left := search_all(out, search):
        raise Refused("personal values are left in the copy: " + "; ".join(
            f"{kind} in {', '.join(where[:5])}" + (f" and {len(where) - 5} more" if len(where) > 5 else "")
            for kind, where in sorted(left.items())))
    return {"commits": len(commits), "replaced": dict(counts), "changed file versions": len(changed)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "public")
    args = parser.parse_args()
    try:
        print(json.dumps(build(ROOT, args.out.resolve(), ROOT / ".env"), indent=1))
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
