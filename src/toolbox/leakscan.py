"""Leak scan of everything an arm can see. Used by tests and by the runner;
arms do not import it.

`core.leaks` finds verdict words, issue references, fix hints and text copied
from docs/. This adds what only the environment knows: gate measurements,
world names, local folders and addresses.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from core.api_reference import API_REFERENCE
from core.leaks import find_leaks
from core.record import to_json
from core.types import Case

ROOT = Path(__file__).resolve().parents[2]

_PRIVATE = {
    "gate measurement": r"rule_intact|goal_achieved|healthy_ok|symptom_before|rival_outcome"
    r"|migration_effect|\bdurability\b|spare_actions|remedy_changes",
    "world name": r"\b(limit|date|index)_(world\w*|a|b)\b|\bworlds?\.",
    "environment detail": r"\"records\"|fingerprint|snapshot|testclock|TEST_CLOCK|DYLD_"
    r"|127\.0\.0\.1|localhost|Set-Cookie|Bearer |eyJ[\w-]{10,}",
    "local path": r"/(Users|private|var/folders|tmp)/|\bapp-\w{6,}\b|\bapp\.db\b|server\.log",
}


def notes() -> list[str]:
    return [p.read_text(encoding="utf-8") for p in sorted((ROOT / "docs").rglob("*.md"))]


def scan(value: Any, *, case: Case | None = None, case_text: bool = True,
         docs: list[str] = ()) -> list[str]:
    """Findings in one visible object. `case_text` False: prompts and gate
    feedback, which must name verdicts. The customer's own words and the public API paths of
    API_REFERENCE may also occur in docs/ without counting as copied."""
    text = value if isinstance(value, str) else json.dumps(to_json(value), ensure_ascii=False)
    allowed = API_REFERENCE
    if case:
        allowed = " ".join((case.complaint, *case.customer_facts, API_REFERENCE))
    found = find_leaks(text, case_text=case_text, notes=docs, allowed=allowed)
    return found + [
        f"{kind}: {m.group(0)}"
        for kind, pattern in _PRIVATE.items()
        for m in re.finditer(pattern, text)
    ]
