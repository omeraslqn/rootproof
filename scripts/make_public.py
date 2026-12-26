"""Build a copy of this repository, with its history, that can be made public.

    python scripts/make_public.py [--out build/public]

Every commit is written again with fixed replacements for personal paths, names and account IDs.
Dates, order, messages and tags stay. The original is only read, nothing is sent anywhere, and the
copy has no remote. Personal values are read at run time from this computer, .env and the history;
none is printed or written down. The run ends with a check of every object of the copy.
"""

import argparse
import base64
import getpass
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUTHOR = b"RootProof <noreply@rootproof.invalid>"  # .invalid is reserved: nobody can own it
UUID = rb"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
FIELD = rb"[\\\"']+\s*:\s*[\\\"']+(" + UUID + rb")"
# Where Future AGI and the coding tool write an ID of an account or of what belongs to it.
IDS = {
    b"project": re.compile(rb"project(?:_id)?" + FIELD + rb"|/observe/(" + UUID + rb")"),
    b"organization": re.compile(rb"org(?:anization)?(?:_id)?" + FIELD),
    b"workspace": re.compile(rb"workspace(?:_id)?" + FIELD),
    b"user": re.compile(rb"(?:annotator|user_id|org_user_id)" + FIELD),
    b"queue": re.compile(rb"queue_(?:id|item)" + FIELD),
    b"session": re.compile(rb"transcript (" + UUID + rb")\.jsonl"),
}
ROUTER = re.compile(rb"(nameserver\[\d+\] : )(?:\d{1,3}\.){3}\d{1,3}")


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


def objects(repo: Path):
    """Every object that the repository holds, reachable or not: (hash, type, content)."""
    with subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch", "--batch-all-objects", "--unordered"],
                          stdout=subprocess.PIPE) as process:
        while head := process.stdout.readline():
            sha, kind, size = head.split()
            yield sha.decode(), kind.decode(), process.stdout.read(int(size))
            process.stdout.read(1)


# --- what is personal -------------------------------------------------------------

def replacements(repo: Path) -> list[tuple[str, bytes, bytes]]:
    """(kind, personal value, what stands there instead), longer values first."""
    login, home = getpass.getuser(), str(Path.home())
    found = [("home path", home, "/Users/user")]
    # Cut-off output: a shorter start of the home path, but not of another word.
    found += [("home path", home[:n], "/Users/user") for n in range(len(home) - 1, len("/Users/") + 3, -1)]
    found.append(("user name", login, "user"))
    temp = said("getconf", "DARWIN_USER_TEMP_DIR").removesuffix("/T/")
    if temp.startswith("/var/folders/"):
        found += [("temporary folder", temp[:n], "/var/folders/xx/user")
                  for n in range(len(temp), len("/var/folders/") + 10, -1)]
    people = set(git(repo, "log", "--all", "--format=%an%n%cn").decode().splitlines())
    mails = set(git(repo, "log", "--all", "--format=%ae%n%ce").decode().splitlines())
    for person in people | {said("id", "-F")} - {""}:
        found += [("name", part, "<masked-name>") for part in {person, *person.split()} if len(part) > 4]
    found += [("e-mail", mail, "<masked-email>") for mail in mails]
    hosts = {socket.gethostname(), said("scutil", "--get", "ComputerName"), said("scutil", "--get", "LocalHostName")}
    hosts |= {mail.partition("@")[2] for mail in mails if mail.endswith((".local", ".lan", ".home"))}
    found += [("computer name", h, "<masked-host>") for h in hosts | {h.split(".")[0] for h in hosts}
              if len(h) > 4 and h != "localhost"]
    ids = {match.group(match.lastindex): kind for _, type_, data in objects(repo) if type_ == "blob"
           for kind, pattern in IDS.items() for match in pattern.finditer(data)}
    for value, kind in ids.items():
        for form in (value, value.replace(b"-", b"")):
            found.append((f"{kind.decode()} ID", form.decode(), f"<masked-{kind.decode()}-id>"))
    unique = {value.encode(): (kind, value.encode(), new.encode()) for kind, value, new in reversed(found)}
    return sorted(unique.values(), key=lambda r: -len(r[1]))


def secrets(path: Path) -> list[bytes]:
    """The values of .env, commented ones too, as they are and as base64 and hex."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    values = {v.strip("'\"") for v in re.findall(r"^[\s#]*\w+=(\S+)", text, re.MULTILINE)}
    keys = [v.encode() for v in values if len(v.strip("'\"")) >= 16 and not v.startswith("http")]
    return [form for k in keys for form in (k, k[:16], k[-16:], k[::-1], k.hex().encode(), base64.b64encode(k)[:-4])]


class Cleaner:
    def __init__(self, table: list[tuple[str, bytes, bytes]]) -> None:
        self.table, self.counts = table, Counter()

    def __call__(self, data: bytes) -> bytes:
        before = data
        for kind, value, new in self.table:
            if value in data:
                if value.startswith((b"/Users/", b"/var/folders/")):  # only where the word ends
                    data, n = re.subn(re.escape(value) + rb"(?![A-Za-z0-9_])", lambda _: new, data)
                else:
                    n = data.count(value)
                    data = data.replace(value, new)
                self.counts[kind] += n
        if b"nameserver[" in data:
            data, n = ROUTER.subn(rb"\1<masked-ip>", data)
            self.counts["address in the home network"] += n
        if data != before and b"\0" in before:
            raise Refused("a binary file holds a personal value; look at it by hand")
        return data


# --- write the history again ------------------------------------------------------

def rewrite(repo: Path, out: Path, clean: Cleaner) -> dict[str, str]:
    """Returns old hash -> new hash of every commit."""
    source = subprocess.Popen(["git", "-C", str(repo), "fast-export", "--all", "--show-original-ids",
                               "--signed-tags=abort", "--reencode=no"], stdout=subprocess.PIPE)
    marks = out / ".git" / "marks"
    target = subprocess.Popen(["git", "-C", str(out), "fast-import", "--quiet", f"--export-marks={marks}"],
                              stdin=subprocess.PIPE)
    old, mark, in_commit = {}, b"", False
    for line in source.stdout:
        if line.startswith(b"data "):
            data = clean(source.stdout.read(int(line[5:])))
            target.stdin.write(b"data %d\n" % len(data) + data)
            continue
        if line.startswith((b"blob", b"commit ", b"tag ", b"reset ")):
            in_commit = line.startswith(b"commit ")
        elif line.startswith(b"mark "):
            mark = line[5:].strip()
        elif line.startswith(b"original-oid "):
            if in_commit:
                old[mark] = line.split()[1].decode()
        elif line.startswith((b"author ", b"committer ", b"tagger ")):
            line = line.split(b" ")[0] + b" " + AUTHOR + line[line.rindex(b">") + 1:]
        elif line.startswith((b"M ", b"D ")) and clean(line) != line:
            raise Refused("a file name holds a personal value")
        target.stdin.write(line)
    target.stdin.close()
    if source.wait() or target.wait():
        raise Refused("git could not write the history again")
    new = dict(line.split() for line in marks.read_bytes().splitlines())
    marks.unlink()
    return {sha: new[mark].decode() for mark, sha in old.items()}


# --- check the copy ---------------------------------------------------------------

def tree(repo: Path, commit: str) -> dict[bytes, tuple[bytes, str]]:
    rows = (row.split(b"\t", 1) for row in git(repo, "ls-tree", "-r", "-z", commit).split(b"\0") if row)
    return {path: (head.split()[0], head.split()[2].decode()) for head, path in rows}


def blob_hash(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def compare(repo: Path, out: Path, commits: dict[str, str], clean: Cleaner) -> dict[str, dict]:
    """Stops at any difference but the replacements. Returns the changed files:
    old blob -> its paths and its old SHA-256."""
    form = "--format=%aI %cI %T%n%B%x00"
    for old, new in commits.items():
        a, b = (git(r, "show", "-s", form, sha).split(b"\n", 1) for r, sha in ((repo, old), (out, new)))
        if a[0].split()[:2] != b[0].split()[:2] or clean(a[1]) != b[1]:
            raise Refused(f"date or message differs in {old}")
        parents = [commits[p] for p in git(repo, "show", "-s", "--format=%P", old).decode().split()]
        if parents != git(out, "show", "-s", "--format=%P", new).decode().split():
            raise Refused(f"order differs at {old}")
    refs = [{ref: sha for sha, ref in (line.split() for line in git(
        r, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads", "refs/tags").decode().splitlines())}
        for r in (repo, out)]
    if {ref: commits.get(sha) for ref, sha in refs[0].items()} != refs[1]:
        raise Refused("branches or tags differ")
    expected, digest = {}, {}
    for sha, kind, data in objects(repo):
        if kind == "blob":
            expected[sha] = blob_hash(clean(data))
            if expected[sha] != sha:
                digest[sha] = hashlib.sha256(data).hexdigest()
    changed = {sha: {"paths": set(), "sha256": digest[sha]} for sha in digest}
    for old, new in commits.items():
        before = tree(repo, old)
        if {p: (mode, expected[sha]) for p, (mode, sha) in before.items()} != tree(out, new):
            raise Refused(f"files differ in {old}")
        for path, (_, sha) in before.items():
            if sha in changed:
                changed[sha]["paths"].add(path.decode())
    return changed


def leftovers(out: Path, table: list[tuple[str, bytes, bytes]], keys: list[bytes]) -> Counter:
    """Personal values in any object of the copy, by kind."""
    left, words = Counter(), [(k, v.lower()) for k, v, _ in table if not v.startswith((b"/Users/", b"/var/"))]
    words += [("home path", str(Path.home()).lower().encode())]
    for _, _, data in objects(out):
        small = data.lower()
        left.update(kind for kind, value in words if value in small)
        left.update(kind.decode() + " ID" for kind, pattern in IDS.items() if pattern.search(data))
        left.update("key" for key in keys if key in data)
    return left


# --- the page that explains it ----------------------------------------------------

def quoted_checksums(repo: Path, changed: dict[str, dict]) -> dict[str, list[str]]:
    """Files at the last commit that quote the SHA-256 of a file whose bytes changed."""
    wanted, quoted = {c["sha256"]: sorted(c["paths"]) for c in changed.values()}, defaultdict(set)
    texts = {sha: path for path, (_, sha) in tree(repo, "HEAD").items()}
    for sha, _, data in objects(repo):
        if sha in texts:
            for found in set(re.findall(rb"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", data)):
                if found.decode() in wanted:
                    quoted[texts[sha].decode()] |= set(wanted[found.decode()])
    return {path: sorted(of) for path, of in sorted(quoted.items())}


def page(repo: Path, commits: dict[str, str], clean: Cleaner, changed: dict[str, dict]) -> str:
    now = [path.decode() for path, (_, sha) in tree(repo, "HEAD").items() if sha in changed]
    main = [p for p in now if p.startswith(("runs/stage4/main/", "runs/stageB/main/"))]
    code = sorted(p for p in {p for c in changed.values() for p in c["paths"]} if p.startswith("src/"))
    quoted = quoted_checksums(repo, changed)
    kinds: dict[str, set[str]] = defaultdict(set)
    for kind, _, new in clean.table:
        kinds[kind].add(new.decode())
    kinds["address in the home network"].add("<masked-ip>")
    tags = {sha: name for name, sha in (line.split() for line in git(
        repo, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/tags").decode().splitlines())}
    lines = [
        "# Commit hashes before and after masking", "",
        "This history was rewritten only to mask personal paths, names and account IDs; dates, order, messages and "
        "everything else are unchanged.", "",
        "Notes and raw records name commits by their old hash. The table at the end gives the new one. "
        "The author and committer of every commit now read "
        f"`{AUTHOR.decode()}`. This page is the only commit that was added.", "",
        "## Replacements in files", "", "| What | Now reads |", "|---|---|",
        *(f"| {kind} | {', '.join(f'`{n}`' for n in sorted(new))} |" for kind, new in sorted(kinds.items())
          if clean.counts[kind]), "",
        "## Checksums", "",
        f"The replacements changed the bytes of {len(changed)} file versions; {len(now)} files of the last commit are "
        "affected" + (f", {len(main)} of them in the two main runs (`runs/stage4/main`, `runs/stageB/main`). ") + ("No file under `src/` changed in any commit, so the code fingerprints in the run records "
                        "still match." if not code else
                        "Files under `src/` changed too, so code fingerprints in run records may no longer match: "
                        + ", ".join(f"`{p}`" for p in code) + "."), "",
        *(["These files quote the SHA-256 of a file whose bytes changed. The quoted value belongs to the unmasked "
           "original and does not match here:", "",
           *(f"- `{path}`: " + ", ".join(f"`{p}`" for p in of) for path, of in quoted.items())] if quoted else
          ["No file quotes the full SHA-256 of a file that changed."]), "",
        "## Commits", "", "| Old | New | Tag |", "|---|---|---|",
        *(f"| `{old}` | `{new}` | {tags.get(old, '')} |" for old, new in commits.items()), ""]
    return "\n".join(lines)


def build(repo: Path, out: Path, env: Path) -> dict[str, object]:
    if out.exists():
        raise Refused(f"{out} exists; remove it first")
    table, keys = replacements(repo), secrets(env)
    for _, _, data in objects(repo):
        if any(key in data for key in keys):
            raise Refused("a value of .env is in the history; revoke that key before anything else")
    out.mkdir(parents=True)
    git(out, "init", "--quiet", "--template=", "--initial-branch=main")
    git(out, "config", "user.name", AUTHOR.decode().split(" <")[0])
    git(out, "config", "user.email", AUTHOR.decode().split("<")[1][:-1])
    clean = Cleaner(table)
    commits = rewrite(repo, out, clean)
    counts = Counter(clean.counts)
    clean.counts = Counter()
    changed = compare(repo, out, commits, clean)
    clean.counts = counts
    git(out, "checkout", "--quiet", "main")
    text = page(repo, commits, clean, changed)
    (out / "docs").mkdir(exist_ok=True)
    (out / "docs" / "COMMITS.md").write_text(text, encoding="utf-8")
    git(out, "add", "docs/COMMITS.md")
    git(out, "commit", "--quiet", "-m", "Add the table of old and new commit hashes\n\n"
        "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>")
    git(out, "repack", "-a", "-d", "-f", "-q")  # fast-import packs loosely
    if left := leftovers(out, table, keys):
        raise Refused(f"personal values are left in the copy: {dict(left)}")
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
