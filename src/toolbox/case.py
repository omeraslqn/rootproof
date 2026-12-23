"""What every arm is told, and the only filter between a copy and an arm."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from core.logic import summarise, visible_response
from core.types import ApiResponse, Case
from core.world import World
from llm.secrets import redact

from .lab import LabCopy, SeededLab

SEED_ATTEMPTS = 3
MAX_CHARS = 20_000  # of one body
# The same names for every case, so the list itself is no hint. Values that a
# world does not set are the application's defaults (seen in GET /info).
SERVER_SETTINGS = {
    "service.timezone": "GMT",
    "service.enablecaldav": "true",
    "service.enablelinksharing": "true",
    "service.enabletaskattachments": "true",
    "service.enabletaskcomments": "true",
    "service.enabletotp": "true",
}


def _mask(value: Any, hidden: tuple[str, ...]) -> Any:
    if isinstance(value, str):
        for text in hidden:
            value = value.replace(text, "<folder>")
        return value
    if isinstance(value, dict):
        return {k: _mask(v, hidden) for k, v in value.items()}
    return [_mask(v, hidden) for v in value] if isinstance(value, list) else value


@dataclass(frozen=True)
class ShownResponse(ApiResponse):
    """What an arm sees of an answer. `body` has the shape of the real body, so a
    path that is right here is right in a symptom check. Anything there is to say
    about it stands in `notes`, never around the body."""

    notes: tuple[str, ...] = ()


def visible(copy: LabCopy, reply: Any, always_summarise: bool = False) -> ShownResponse:
    """Status, filtered body and notes. A body that is too long even without its
    bulky fields is cut and marked as "truncated"; it then has no usable paths."""
    body = _mask(reply.body, copy.private_paths)
    headers = {k.lower(): v for k, v in (getattr(reply, "headers", None) or {}).items()}
    pages, notes = int(headers.get("x-pagination-total-pages") or 1), []
    if pages > 1 and isinstance(body, list):  # the arm does not see the paging headers
        notes.append(f"one page of {pages}; add the query parameter page=N")
    shown = visible_response(reply.status, body, max_chars=sys.maxsize).body
    size = _size(shown)
    if always_summarise or size > MAX_CHARS:
        short = summarise(shown)
        shown = short["summary"]
        if short["omitted_fields"]:
            notes.append(f"fields left out: {', '.join(short['omitted_fields'])}")
        if _size(shown) > MAX_CHARS:
            text = json.dumps(shown, ensure_ascii=False)
            shown = {"truncated": True, "total_chars": size, "start": text[:MAX_CHARS]}
    return ShownResponse(reply.status, redact(shown), tuple(notes))


def clean_error(text: str) -> str:
    """Errors pass the same filter as answers."""
    return redact(visible_response(0, text, max_chars=sys.maxsize).body)


def _size(body: Any) -> int:
    return len(json.dumps(body, ensure_ascii=False))


def build_case(lab: SeededLab) -> Case:
    """Collect `Case.state` with one recipe: user, projects, their views, the
    tasks of each view (boards include their columns), and saved filters."""
    world, state = lab.world, {}
    if world.clock_start is None:
        raise ValueError("every world needs a fixed clock")
    with lab.fresh_copy() as copy:

        def read(path: str) -> Any:
            reply = copy.request("GET", path)
            if reply.status != 200:
                raise RuntimeError(f"cannot read {path}: HTTP {reply.status}")
            shown = visible(copy, reply, always_summarise=True)
            if any("page" in note for note in shown.notes):
                raise RuntimeError(f"{path} has more than one page; the case would be incomplete")
            state[path] = shown.body
            return reply.body

        read("/user")
        for project in read("/projects"):
            number = project["id"]
            if number < -1:  # shown by the server for saved filter -(number) - 1
                read(f"/filters/{-number - 1}")
            for view in read(f"/projects/{number}/views"):
                read(f"/projects/{number}/views/{view['id']}/tasks")
    return Case(
        case_id=world.case_id,
        complaint=world.complaint,
        installed_version=world.installed_version,
        available_versions=world.available_versions,
        now=datetime.fromtimestamp(world.clock_start, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        customer_facts=world.customer_facts,
        open_page=world.open_page(lab.refs),
        state=state,
        server_settings={k: world.config.get(k, v) for k, v in SERVER_SETTINGS.items()},
    )


def prepare(world: World, say: Callable[[str], None] = print) -> tuple[SeededLab, Case]:
    """Seed a world and collect its case. The application sometimes answers with
    a server error; then everything is seeded again from the start."""
    for attempt in range(1, SEED_ATTEMPTS + 1):
        lab = None
        try:
            lab = SeededLab(world)
            return lab, build_case(lab)
        except Exception as error:
            if lab:
                lab.close()
            say(f"{world.case_id}: seeding attempt {attempt} failed: "
                f"{type(error).__name__}: {str(error)[:200]}")
            if attempt == SEED_ATTEMPTS:
                raise
    raise AssertionError("unreachable")
