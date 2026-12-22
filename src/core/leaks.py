"""Automatic leak scan for text an arm can see. Arms do not import this module."""

from __future__ import annotations

import re
from collections.abc import Iterable

_ALWAYS = {
    "issue reference": r"#\d{3,}|\bissues?[ /#]+\d+|github\.com|\bpull request\b",
    "project notes": r"\bdocs/|\.md\b|\bground truth\b|\bexpected verdict\b",
}
_CASE_ONLY = {
    "verdict word": r"software[ _]bug|misconfig\w*|two[ _]causes|not[ _]proven|root cause"
    r"|yaz[ıi]l[ıi]m hatas|yanl[ıi][şs] ayar|[iİ]ki neden|kan[ıi]tlanmad",
    "version-fix hint": r"\b(fixed|solved|resolved|repaired|patched|regression|known bug|changelog"
    r"|release notes?)\b|\b(upgrad|updat)(e|ing)\b[^.]{0,40}\b(fix|solve|help|cure)",
}


def _runs(text: str, size: int) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", text.casefold())
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


def find_leaks(
    text: str, *, case_text: bool, notes: Iterable[str] = (), allowed: str = "", run: int = 8
) -> list[str]:
    """Return findings as "kind: matched text"; empty means nothing was found.

    case_text: True for `Case` content and tool output. False for prompts and
        gate feedback, which must name the possible verdicts.
    notes: contents of docs/ files. `run` consecutive words in common count as
        copied, except inside `allowed` (the complaint, quoted in the notes).

    A clean scan does not prove that nothing hints at the answer; a person still
    reads every `Case`.
    """
    patterns = _ALWAYS | (_CASE_ONLY if case_text else {})
    found = [
        f"{kind}: {m.group(0)}"
        for kind, pattern in patterns.items()
        for m in re.finditer(pattern, text, re.IGNORECASE)
    ]
    own = _runs(text, run) - _runs(allowed, run)
    for note in notes:
        found += [f"copied from notes: {' '.join(words)}" for words in own & _runs(note, run)]
    return found
