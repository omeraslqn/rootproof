"""What a person may choose, and the strict check of it. Task names are data only."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from core.types import Verdict
from toolbox.leakscan import notes, scan

CAUSES = {"bug": Verdict.SOFTWARE_BUG, "setting": Verdict.MISCONFIGURATION}
LIMITS = range(1, 6)
MAX_TASKS, MAX_NAME = 16, 40  # one page of every list, and names that fit on the page
PUNCTUATION = " -.,'()&?!:"
DEFAULT_TASKS = (
    "Draft landing page", "Update price list", "Check contact form", "Write team page",
    "Collect photos", "Renew domain", "Print badges", "Reserve venue", "Confirm catering",
    "Tidy footer links", "Order lunch")


class SetupError(ValueError):
    """The input cannot be used. `problems` has one plain sentence for each reason."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__(" ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Setup:
    """The first `limit` tasks are finished ones, the others are still open."""

    cause: str
    limit: int
    tasks: tuple[str, ...]


def least_tasks(limit: int) -> int:
    """`limit` finished tasks, and one more open task than the column may hold."""
    return 2 * limit + 1


def read_setup(data: Any) -> Setup:
    """`{"cause": "bug" | "setting", "limit": 2, "tasks": ["...", ...]}`, nothing else."""
    if not isinstance(data, Mapping) or set(data) != {"cause", "limit", "tasks"}:
        raise SetupError(["Give exactly three things: cause, limit and tasks."])
    cause, limit, tasks = data["cause"], data["limit"], data["tasks"]
    problems = []
    if not isinstance(cause, str) or cause not in CAUSES:
        problems.append(f"The cause must be one of: {', '.join(CAUSES)}.")
    limit_ok = type(limit) is int and limit in LIMITS
    if not limit_ok:
        problems.append(f"The limit must be a whole number from {LIMITS[0]} to {LIMITS[-1]}.")
    if not isinstance(tasks, (list, tuple)) or not all(isinstance(t, str) for t in tasks):
        raise SetupError([*problems, "The tasks must be a list of names."])
    if len(tasks) > MAX_TASKS:
        raise SetupError([*problems, f"At most {MAX_TASKS} tasks are allowed, not {len(tasks)}."])
    if limit_ok and len(tasks) < least_tasks(limit):
        problems.append(f"A limit of {limit} needs at least {least_tasks(limit)} tasks, "
                        f"not {len(tasks)}.")
    names = [unicodedata.normalize("NFC", t).strip(" ") for t in tasks]
    docs = notes()
    for number, name in enumerate(names, 1):
        if problem := _name_problem(name, docs):
            problems.append(f"Task {number}: {problem}")
    folded = [n.casefold() for n in names]
    if len(set(folded)) != len(folded):
        problems.append("Two tasks have the same name.")
    if problems:
        raise SetupError(problems)
    return Setup(cause, limit, tuple(names))


def _name_problem(name: str, docs: list[str]) -> str:
    if not 1 <= len(name) <= MAX_NAME:
        return f"a name needs 1 to {MAX_NAME} characters, not {len(name)}."
    odd = sorted({c for c in name if not c.isalnum() and c not in PUNCTUATION})
    if odd:
        shown = " ".join(c if c.isprintable() else f"U+{ord(c):04X}" for c in odd)
        return f"not allowed: {shown} (use letters, digits, spaces and {PUNCTUATION.strip()})."
    if not any(c.isalnum() for c in name):
        return "a name needs a letter or a digit."
    if found := scan(name, docs=docs):  # the runner refuses such text in any case
        return f"please choose other words; this could give a hint ({found[0]})."
    return ""
