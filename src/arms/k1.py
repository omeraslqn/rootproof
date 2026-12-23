"""Arm K1: a fixed troubleshooting playbook. No language model, no randomness.

The complaint's wording picks a category. The category reads the state (free),
turns the complaint into a check and derives candidate remedies from what it
read. One engine, the same for all categories, then runs the experiments:

1. check the untouched copy; no symptom means no verdict
2. newer version alone, then a restart alone. If only the version cures: test
   one configuration rival, propose SOFTWARE_BUG
3. otherwise each configuration/usage fix alone. The first clean cure: propose
   MISCONFIGURATION with the version as rival
4. otherwise fix + version, then fix + fix: propose TWO_CAUSES
5. nothing cures, or a restart cures: NOT_PROVEN

"Cure" means that the check is negative *and* the whole reply looks right
(every row, the limit still enforced, no foreign task in the list). A remedy
with a side effect in `data_changes` is repaired once by naming the old value.
A failed measurement is no evidence and is repeated once,
at most twice in a run.
A rejected proposal is repaired (DATA), loses a field the
gate calls unneeded or an action it turns out not to need, gets another rival (RIVAL) or makes the
search go on after the rejected remedy.

Categories: column limit, task identifiers, "due today/tomorrow" filters.
Anything else ends as NOT_PROVEN.

Assumptions
- The web page sends the time zone of the user's settings as `filter_timezone`.
  After a change of that setting the page is therefore asked with the new zone
  (check "B"); all other remedies use the page exactly as the customer has it.
- "Today" is the calendar day at `case.now` where the customer says they live.
- A done task that a page filter hides may be moved to the done column, and a
  task the view no longer lists may be moved to the default column. Unfinished
  work that is merely filtered out is legitimate; moving it is not a remedy.
- The API does not say which column of a saved filter holds a task. If nobody
  is found in the column, the tasks outside the filter are the suspects.
- Raising a limit or writing fixed dates into a filter hides a symptom. Such
  workarounds serve as a rival only and are never proposed.
- An identifier prefix is taken from an example such as "ABC-1" in the
  customer's words. Without an example no prefix is invented.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo, available_timezones

from core import (
    Action,
    ApiCall,
    BudgetExceeded,
    Case,
    CheckCode,
    Condition,
    ExperimentResult,
    Hypothesis,
    Op,
    Prediction,
    Proposal,
    Remedy,
    SymptomCheck,
    Tag,
    Verdict,
)

PROMPTS: dict[str, str] = {}

MAX_EXPERIMENTS = 10
MAX_TASK_READS = 200
MAX_GUESSED_MOVES = 25
MAX_REPEATS = 1  # of one failed experiment; each costs budget
MAX_REPEATS_PER_RUN = 2
DERIVED = ("shown", "cards")  # display values in data_changes, not stored data
BUG, CONFIG, TWO = Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES
VERSION_KEY = "version"


# --- reading state ----------------------------------------------------------


def unwrap(body: Any) -> Any:
    """Remove the summary and paging envelopes the tools may add."""
    for _ in range(3):
        if isinstance(body, dict) and "summary" in body and "omitted_fields" in body:
            body = body["summary"]
        elif isinstance(body, dict) and "items" in body and "note" in body:
            body = body["items"]
        elif isinstance(body, dict) and "body" in body and body.keys() & {"note", "omitted_fields"}:
            body = body["body"]
    return body


def dicts(value: Any) -> list[dict]:
    value = unwrap(value)
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def rows(body: Any) -> list[dict]:
    """Tasks of a list reply, or of all columns of a board reply."""
    found: list[dict] = []
    for item in dicts(body):
        found += dicts(item.get("tasks")) if is_bucket(item) else [item]
    return found


def is_bucket(item: dict) -> bool:
    return "project_view_id" in item or "tasks" in item or "limit" in item


class Reader:
    def __init__(self, case: Case, tools: Any) -> None:
        self.case, self.tools = case, tools
        self._cache: dict[str, Any] = {}

    def get(self, path: str) -> Any:
        """The body of a successful GET without envelopes, else None."""
        if path not in self._cache:
            reply = self.tools.read_state(path)
            body = unwrap(reply.body) if 200 <= reply.status < 300 else None
            if isinstance(body, dict) and body.get("truncated"):
                body = None
            if body is None:
                body = unwrap(self.case.state.get(path))
            self._cache[path] = body
        return self._cache[path]

    def pages(self, path: str) -> list[dict]:
        found: list[dict] = []
        seen: set[Any] = set()
        for number in range(1, 21):
            joiner = "&" if "?" in path else "?"
            batch = dicts(self.get(f"{path}{joiner}per_page=20&page={number}"))
            fresh = [item for item in batch if item.get("id") not in seen]
            if not fresh:
                break
            found += fresh
            seen.update(item.get("id") for item in fresh)
        return found

    def tasks(self) -> dict[int, dict]:
        """Every task that any listing mentions, by id."""
        found: dict[int, dict] = {}
        for path, body in self.case.state.items():
            if path.split("?")[0].endswith("/tasks"):
                for task in rows(body):
                    if isinstance(task.get("id"), int):
                        found.setdefault(task["id"], task)
        for task in self.pages("/tasks"):
            if isinstance(task.get("id"), int):
                found[task["id"]] = {**found.get(task["id"], {}), **task}
        return dict(sorted(found.items()))


# --- what a category hands to the engine ------------------------------------


@dataclass(frozen=True)
class Candidate:
    key: str
    statement: str
    actions: tuple[Action, ...]
    check: str = "A"  # which check describes the customer's page afterwards
    workaround: bool = False


@dataclass
class Plan:
    checks: dict[str, SymptomCheck]
    candidates: list[Candidate]
    healthy: Callable[[str, ExperimentResult], bool]
    fallback_checks: list[SymptomCheck] = field(default_factory=list)
    refine: Callable[[ExperimentResult], SymptomCheck | None] = lambda result: None
    reads: tuple[str, ...] = ()


def page_target(path: str) -> tuple[int, int] | None:
    found = re.match(r"/projects/(-?\d+)/views/(\d+)/tasks(?:\?|$)", path)
    return (int(found[1]), int(found[2])) if found else None


def ok(status: int) -> bool:
    return 200 <= status < 300


# --- category: column limit -------------------------------------------------


def plan_limit(case: Case, reader: Reader) -> Plan | None:
    words = case.complaint.lower()
    open_paths = [c.path for c in case.open_page if c.method == "GET" and page_target(c.path)]
    open_projects = {page_target(c.path)[0] for c in case.open_page if page_target(c.path)}
    # The customer's page first; other boards only if it shows no such column.
    boards = [p for p in case.state if page_target(p) and p not in open_paths]
    best = None
    for path in [*open_paths, *boards]:
        columns = [b for b in dicts(reader.get(path)) if is_bucket(b)]
        for index, bucket in enumerate(columns):
            title = str(bucket.get("title", "")).lower()
            named = bool(title) and re.search(rf"(?<!\w){re.escape(title)}(?!\w)", words)
            visible = len(dicts(bucket.get("tasks")))
            if (bucket.get("limit") or 0) <= visible:
                continue  # no limit, or the refusal is plain to see
            near = page_target(path)[0] in open_projects
            score = (bool(named), path in open_paths, near, not visible, len(title))
            if best is None or score > best[0]:
                best = (score, path, index, columns)
    if best is None or not (best[0][0] or best[0][1]):
        return None
    _, path, index, columns = best
    project, view = page_target(path)
    column = columns[index]
    limit, target = column["limit"], column["id"]
    shown = {t["id"] for t in dicts(column.get("tasks"))}
    movable = [
        t["id"]
        for b in columns
        if b is not column
        for t in dicts(b.get("tasks"))
        if not t.get("done")
    ]
    if not movable:
        return None
    base = f"/projects/{project}/views/{view}"

    # One more task than fits shows whether the limit is still enforced.
    room = limit - len(shown) + 1
    can_overfill = 0 < room <= min(len(movable), 8)
    moves = movable[: room if can_overfill else 1]
    steps = [ApiCall("GET", path)]
    steps += [ApiCall("POST", f"{base}/buckets/{target}/tasks", {"task_id": t}) for t in moves]
    # The API leaves out "tasks" for an empty column, so a condition on it could
    # not be evaluated. That the page shows room was read above.
    check = SymptomCheck(
        "The column shows fewer tasks than its limit, yet refuses another one.",
        tuple(steps),
        (Condition(1, "status", Op.EQ, 412),),
    )
    counted = SymptomCheck(
        "The column shows fewer tasks than its limit, yet its counter is at the limit.",
        (ApiCall("GET", path),),
        (Condition(0, f"body.{index}.count", Op.GT, limit - 1),),
    )

    def healthy(label: str, result: ExperimentResult) -> bool:
        replies = result.check_responses
        if len(replies) == 1:
            return True
        after = [b for b in dicts(read_body(result, f"{base}/buckets"))]
        same_limit = all(b.get("limit") == limit for b in after if b.get("id") == target)
        enforced = not can_overfill or replies[-1].status == 412
        return ok(replies[1].status) and same_limit and enforced

    # Who occupies the column without being visible on the page?
    tasks = reader.tasks()
    listed: set[int] = set()
    for bucket in dicts(reader.get(f"{base}/tasks")):
        if bucket.get("id") == target:
            for task in dicts(bucket.get("tasks")):
                listed.add(task["id"])
                tasks[task["id"]] = {**tasks.get(task["id"], {}), **task}
    hidden = set(listed)
    if len(hidden) < limit:
        for task_id in list(tasks)[:MAX_TASK_READS]:
            detail = reader.get(f"/tasks/{task_id}?expand=buckets")
            if isinstance(detail, dict):
                if any(b.get("id") == target for b in dicts(detail.get("buckets"))):
                    hidden.add(task_id)
    hidden -= shown

    info = reader.get(base)
    info = info if isinstance(info, dict) else {}
    others = [b for b in columns if b is not column]
    done_id = info.get("done_bucket_id") or 0
    done_like = next(
        (b["id"] for b in others if b["id"] == done_id),
        next(
            (
                b["id"]
                for b in others
                if re.search(r"\b(done|completed?|finished|closed)\b", str(b.get("title")), re.I)
            ),
            None,
        ),
    )
    free = [b["id"] for b in others if not b.get("limit") and b["id"] not in (done_id, done_like)]
    default_id = info.get("default_bucket_id")
    default = default_id if default_id in free else (free[0] if free else None)

    def move(ids: list[int]) -> tuple[Action, ...]:
        found = []
        for task_id in ids:
            goal = done_like if tasks.get(task_id, {}).get("done") else default
            goal = goal or default
            if goal:
                found.append(
                    Action.api("POST", f"{base}/buckets/{goal}/tasks", {"task_id": task_id})
                )
        return tuple(found)

    finished = [t for t in sorted(hidden) if tasks.get(t, {}).get("done")]
    stale = [t for t in sorted(hidden) if t not in listed]
    leftovers = sorted({*finished, *stale})
    candidates = []
    if not hidden and project < 0:
        # The API does not tell which column of a saved filter a task is in. A
        # task the filter no longer matches is the only kind that can hide there.
        on_page = {t["id"] for t in [*rows(columns), *rows(reader.get(f"{base}/tasks"))]}
        leftovers = [t for t in tasks if t not in on_page][:MAX_GUESSED_MOVES]
    if actions := move(leftovers):
        candidates.append(
            Candidate(
                "clear-column",
                "Finished or no longer listed tasks still occupy the column unseen; "
                "they belong in another column.",
                actions,
            )
        )
    if finished and done_like and done_id != done_like and info.get("id") == view:
        candidates.append(
            Candidate(
                "done-column",
                "The board has no done column set, so finished tasks stay in the column.",
                (Action.api("POST", base, {**info, "done_bucket_id": done_like}),),
            )
        )
    active = [t for t in sorted(hidden) if t not in leftovers]
    if actions := move(active):
        candidates.append(
            Candidate(
                "move-active",
                "Unfinished tasks hidden by the page occupy the column.",
                actions,
                workaround=True,
            )
        )
    raised = {
        "id": target,
        "title": column.get("title"),
        "limit": limit + max(len(hidden), limit) + 1,
        "position": column.get("position", 0),
        "project_view_id": view,
    }
    candidates.append(
        Candidate(
            "raise-limit",
            "The limit of the column is set too low.",
            (Action.api("POST", f"{base}/buckets/{target}", raised),),
            workaround=True,
        )
    )
    return Plan({"A": check}, candidates, healthy, [counted], reads=(f"{base}/buckets",))


# --- category: task identifiers ---------------------------------------------


def wanted_prefix(case: Case) -> str | None:
    text = " ".join((*case.customer_facts, case.complaint))
    found = re.findall(r"(?<![\w-])([A-Z][A-Z0-9]{0,9})-\d+\b", text)
    return max(found, key=found.count) if found else None


def plan_identifier(case: Case, reader: Reader) -> Plan | None:
    path = next((c.path for c in case.open_page if page_target(c.path)), None)
    if path is None:
        return None
    project, view = page_target(path)
    body = reader.get(path)
    board = any(is_bucket(item) for item in dicts(body))

    def slots_of(reply: Any) -> list[tuple[str, dict]]:
        """Where each task stands in the reply, as a condition path."""
        listing = dicts(reply)
        if not board:
            return [(f"body.{i}.identifier", task) for i, task in enumerate(listing)]
        return [
            (f"body.{i}.tasks.{j}.identifier", task)
            for i, bucket in enumerate(listing)
            for j, task in enumerate(dicts(bucket.get("tasks")))
        ]

    slots = slots_of(body)
    if not slots:
        return None
    owners = [t.get("project_id") for _, t in slots]
    owner = project if project > 0 else max(set(owners), key=owners.count)
    details = reader.get(f"/projects/{owner}")
    details = details if isinstance(details, dict) else {}
    present = str(details.get("identifier") or "")
    prefix = wanted_prefix(case) or present
    if not prefix:
        return None

    def expected(task: dict) -> str:
        return f"{prefix}-{task.get('index')}"

    def is_wrong(task: dict) -> bool:
        return task.get("project_id", owner) == owner and task.get("identifier") != expected(task)

    named = {int(n) for n in re.findall(r"#(\d+)", case.complaint)}

    def rank(slot: tuple[str, dict]) -> tuple:
        # An empty identifier is odder than a plain "#n": it can survive a fix
        # of the project setting. Then the number the customer mentions.
        return (not slot[1].get("identifier"), slot[1].get("index") in named)

    def choose(found: list[tuple[str, dict]]) -> SymptomCheck | None:
        wrong = [s for s in found if is_wrong(s[1])]
        if not wrong:
            return None
        slot = max(wrong, key=rank)  # the first of equals
        condition = Condition(0, slot[0], Op.NE, expected(slot[1]))
        ids = [t.get("id") for _, t in found]
        if not board and ids[: found.index(slot)].count(slot[1].get("id")):
            # A second row of the same task. Its place goes to another task once
            # the double is gone, so compare with the list as it should be.
            unique = {t.get("id"): t for _, t in reversed(found)}
            ideal = [expected(unique[i]) for i in dict.fromkeys(ids)]
            condition = Condition(0, "body.*.identifier", Op.NE, ideal)
        return SymptomCheck(
            "A task on the customer's page lacks the identifier it should have.",
            (ApiCall("GET", path),),
            (condition,),
        )

    first = choose(slots)
    if first is None:
        return None

    def refine(result: ExperimentResult) -> SymptomCheck | None:
        """The copy of the check may list rows differently from the read copy."""
        now = slots_of(result.check_responses[0].body) if result.check_responses else []
        better = choose(now)
        return better if better and better != first else None

    def healthy(label: str, result: ExperimentResult) -> bool:
        found = rows(result.check_responses[0].body)
        return bool(found) and not any(is_wrong(t) for t in found)

    candidates = []
    if prefix != present and details:
        candidates.append(
            Candidate(
                "project-identifier",
                "The project has no identifier (or another one), so tasks only get a number.",
                (Action.api("POST", f"/projects/{owner}", {**details, "identifier": prefix}),),
            )
        )
    blank = sorted({t["id"] for _, t in slots if not t.get("identifier")})
    if blank:
        known = [t.get("position") or 0 for _, t in slots]
        top = max(known, default=0) or 65536
        candidates.append(
            Candidate(
                "task-position",
                "The stored position of a task in this view is damaged.",
                tuple(
                    Action.api(
                        "POST",
                        f"/tasks/{task_id}/position",
                        {"project_view_id": view, "position": top + 65536 * (n + 1)},
                    )
                    for n, task_id in enumerate(blank)
                ),
            )
        )
    if not candidates and details:
        candidates.append(
            Candidate(
                "other-identifier",
                "The identifier of the project is unsuitable.",
                (Action.api("POST", f"/projects/{owner}", {**details, "identifier": "TASK"}),),
                workaround=True,
            )
        )
    return Plan({"A": first}, candidates, healthy, refine=refine)


# --- category: tasks due today or tomorrow ----------------------------------

# Places people name that are not the last part of an IANA zone name.
PLACES = {
    "san francisco": "America/Los_Angeles", "seattle": "America/Los_Angeles",
    "san diego": "America/Los_Angeles", "las vegas": "America/Los_Angeles",
    "california": "America/Los_Angeles", "boston": "America/New_York",
    "washington": "America/New_York", "miami": "America/New_York",
    "atlanta": "America/New_York", "philadelphia": "America/New_York",
    "houston": "America/Chicago", "dallas": "America/Chicago", "austin": "America/Chicago",
    "montreal": "America/Toronto", "ottawa": "America/Toronto",
    "calgary": "America/Edmonton", "rio de janeiro": "America/Sao_Paulo",
    "munich": "Europe/Berlin", "hamburg": "Europe/Berlin", "cologne": "Europe/Berlin",
    "frankfurt": "Europe/Berlin", "germany": "Europe/Berlin", "france": "Europe/Paris",
    "italy": "Europe/Rome", "milan": "Europe/Rome", "spain": "Europe/Madrid",
    "barcelona": "Europe/Madrid", "netherlands": "Europe/Amsterdam",
    "geneva": "Europe/Zurich", "switzerland": "Europe/Zurich", "austria": "Europe/Vienna",
    "poland": "Europe/Warsaw", "sweden": "Europe/Stockholm", "norway": "Europe/Oslo",
    "england": "Europe/London", "manchester": "Europe/London", "scotland": "Europe/London",
    "ankara": "Europe/Istanbul", "izmir": "Europe/Istanbul", "turkey": "Europe/Istanbul",
    "greece": "Europe/Athens", "india": "Asia/Kolkata", "mumbai": "Asia/Kolkata",
    "delhi": "Asia/Kolkata", "bangalore": "Asia/Kolkata", "japan": "Asia/Tokyo",
    "osaka": "Asia/Tokyo", "korea": "Asia/Seoul", "beijing": "Asia/Shanghai",
    "china": "Asia/Shanghai", "israel": "Asia/Jerusalem", "tel aviv": "Asia/Jerusalem",
    "abu dhabi": "Asia/Dubai", "new zealand": "Pacific/Auckland",
    "wellington": "Pacific/Auckland", "hawaii": "Pacific/Honolulu",
}  # fmt: skip


def zone(name: Any) -> ZoneInfo | None:
    try:
        return ZoneInfo(str(name)) if name else None
    except (ValueError, OSError, KeyError):
        return None


def stated_zone(case: Case) -> str | None:
    """The zone of the place the customer names, else None."""
    text = " ".join((*case.customer_facts, case.complaint))
    for word in re.findall(r"\b[A-Z][A-Za-z]+(?:/[A-Z][A-Za-z_-]+)+", text):
        if zone(word):
            return word
    places = dict(PLACES)
    areas = r"(Africa|America|Asia|Atlantic|Australia|Europe|Indian|Pacific)/"
    for name in sorted(available_timezones()):
        if re.match(areas, name):
            places.setdefault(name.rsplit("/", 1)[1].replace("_", " ").lower(), name)
    lowered = text.lower()
    hits = [p for p in places if re.search(rf"(?<!\w){re.escape(p)}(?!\w)", lowered)]
    return places[max(hits, key=lambda p: (len(p), p))] if hits else None


def instant(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        found = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if found.tzinfo is None or found.year < 1900:
        return None  # the API writes year 1 for "no date"
    return found.astimezone(timezone.utc)


def same_zone(a: Any, b: Any, now: datetime) -> bool:
    first, second = zone(a), zone(b)
    return bool(first and second) and now.astimezone(first).utcoffset() == now.astimezone(
        second
    ).utcoffset()


def plan_due(case: Case, reader: Reader) -> Plan | None:
    path = next((c.path for c in case.open_page if page_target(c.path)), None)
    now = instant(case.now)
    if path is None or now is None:
        return None
    project, view = page_target(path)
    user = reader.get("/user")
    settings = (user.get("settings") if isinstance(user, dict) else None) or {}
    server_zone = case.server_settings.get("service.timezone")
    in_page = re.search(r"([?&]filter_timezone=)([^&]*)", path)
    page_zone = unquote(in_page[2]) if in_page else None
    home = stated_zone(case)
    if home is None:
        guesses = (settings.get("timezone"), page_zone, server_zone)
        home = next((z for z in guesses if zone(z)), None)
    if home is None:
        return None

    offset = 1 if re.search(r"\btomorrow\b", case.complaint, re.I) else 0
    local = now.astimezone(ZoneInfo(home))
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=offset)
    start = midnight.astimezone(timezone.utc)
    end = (midnight + timedelta(days=1)).astimezone(timezone.utc)

    def in_day(task: dict) -> bool:
        due = instant(task.get("due_date"))
        return due is not None and start <= due < end

    listing = dicts(reader.get(path))
    visible = {t["id"] for t in rows(listing)}
    tasks = reader.tasks()
    missing = [t for t in tasks.values() if in_day(t) and t["id"] not in visible]
    missing = [t for t in missing if not t.get("done")]
    if not missing:
        return None
    missing.sort(key=lambda t: (abs(instant(t["due_date"]) - now), t["id"]))
    wanted = {t["id"] for t in missing}
    keep = {i for i in visible if i in tasks and in_day(tasks[i])}
    board = any(is_bucket(item) for item in listing)

    def check_for(page: str) -> SymptomCheck:
        target = missing[0]["id"]
        conditions = [Condition(0, "body.*.id", Op.NOT_CONTAINS, target)]
        if board:  # an empty column has no "tasks", only a count
            conditions = [
                Condition(0, f"body.{i}.tasks.*.id", Op.NOT_CONTAINS, target)
                if dicts(bucket.get("tasks"))
                else Condition(0, f"body.{i}.count", Op.EQ, 0)
                for i, bucket in enumerate(listing)
            ]
        return SymptomCheck(
            "A task due on the customer's day is missing from the list.",
            (ApiCall("GET", page),),
            tuple(conditions),
        )

    def healthy(label: str, result: ExperimentResult) -> bool:
        found = {t.get("id") for t in rows(result.check_responses[0].body)}
        foreign = {i for i in found if i in tasks and not in_day(tasks[i])}
        return wanted <= found and keep <= found and not foreign - visible

    checks = {"A": check_for(path)}
    candidates = []
    if settings and not same_zone(settings.get("timezone"), home, now):
        label = "A"
        if in_page:
            label = "B"
            corrected = path[: in_page.start(2)] + quote(home, safe="") + path[in_page.end(2) :]
            checks["B"] = check_for(corrected)
        candidates.append(
            Candidate(
                "user-timezone",
                "The time zone in the user's settings is not where the customer lives.",
                (
                    Action.api(
                        "POST", "/user/settings/general", {**settings, "timezone": home}
                    ),
                ),
                check=label,
            )
        )
    if server_zone is not None and not same_zone(server_zone, home, now):
        candidates.append(
            Candidate(
                "server-timezone",
                "The server runs in another time zone than the customer.",
                (Action.server_setting("service.timezone", home),),
            )
        )

    saved = reader.get(f"/filters/{-project - 1}") if project < -1 else None
    query = (saved.get("filters") or {}) if isinstance(saved, dict) else {}
    text = str(query.get("filter") or "")
    if text and "||" not in text and "(" not in text:
        parts = [p.strip() for p in text.split("&&")]
        rest = [p for p in parts if not re.match(r"due_?date\b", p, re.I)]

        def with_dates(low: str, high: str) -> tuple[Action, ...]:
            clauses = [*rest, f"due_date >= {low}", f"due_date < {high}"]
            changed = {**query, "filter": " && ".join(clauses)}
            return (Action.api("POST", f"/filters/{saved['id']}", {**saved, "filters": changed}),)

        def compact(clauses: list[str]) -> set[str]:
            return {re.sub(r"[\s'\"]", "", c).lower() for c in clauses}

        low, high = ("now/d+1d", "now/d+2d") if offset else ("now/d", "now/d+1d")
        dates = [p for p in parts if p not in rest]
        if dates and compact(dates) != compact([f"due_date >= {low}", f"due_date < {high}"]):
            candidates.append(
                Candidate(
                    "filter-dates",
                    "The saved filter does not describe the whole day.",
                    with_dates(low, high),
                )
            )
        stamp = "%Y-%m-%dT%H:%M:%SZ"
        candidates.append(
            Candidate(
                "fixed-dates",
                "The date expression of the saved filter does not fit the customer's day.",
                with_dates(start.strftime(stamp), end.strftime(stamp)),
                workaround=True,
            )
        )
    return Plan(checks, candidates, healthy)


# --- choosing the category --------------------------------------------------

CATEGORIES: tuple[tuple[str, Callable[[Case, Reader], Plan | None]], ...] = (
    (r"\b(limit|exceed\w*|wip|full)\b", plan_limit),
    (r"#\s?\d+|\bidentifiers?\b|\bprefix(es)?\b|\btask (number|id)s?\b", plan_identifier),
    (r"\b(today|tonight|tomorrow|due|deadline)\b", plan_due),
)


def make_plan(case: Case, reader: Reader) -> Plan | None:
    for pattern, build in CATEGORIES:
        if re.search(pattern, case.complaint, re.I):
            if plan := build(case, reader):
                return plan
    return None


# --- the engine -------------------------------------------------------------


@dataclass
class Outcome:
    result: ExperimentResult
    cured: bool
    side_effects: list[dict]
    effect: bool  # the remedy ran and changed something measurable

    @property
    def measured(self) -> bool:
        return self.result.symptom_present is not None


def read_body(result: ExperimentResult, path: str) -> Any:
    """The leading "/" of a read path is optional."""
    reply = result.reads.get(path) or result.reads.get(path.lstrip("/"))
    return getattr(reply, "body", None)


def field_leaf(name: str) -> str:
    """'project[1].title' -> 'title'; 'task[3].position[7]' -> 'position'."""
    return re.sub(r"\[[^\]]*\]", "", name).split(".")[-1]


def side_effects(changes: Any, actions: tuple[Action, ...]) -> list[dict]:
    """Changed fields that no request of the remedy names."""
    if not isinstance(changes, (list, tuple)):
        return []  # unreadable or summarised: leave the judgement to the gate
    calls = [a.call for a in actions if a.call is not None]
    found = []
    for change in changes:
        if not isinstance(change, dict):
            continue
        name = str(change.get("field", ""))
        before, after = change.get("before"), change.get("after")
        leaf = field_leaf(name)
        if leaf in ("updated", "count", *DERIVED):
            continue
        if instant(before) and instant(before) == instant(after):
            continue  # the same moment written in another zone
        explained = False
        for call in calls:
            body = call.body if isinstance(call.body, dict) else {}
            if re.search(r"/buckets/\d+/tasks$", call.path) and "bucket" in name:
                explained = True
            for key, value in body.items():
                nested = value if isinstance(value, dict) else {}
                # An identifier "ABC" also explains a derived "ABC-7".
                derived = isinstance(value, str) and len(value) > 0 and value in str(after)
                if key == leaf and (after == value or derived):
                    explained = True
                if leaf in nested and nested[leaf] == after:
                    explained = True
        if not explained:
            found.append(change)
    return found


class Engine:
    def __init__(self, case: Case, tools: Any, plan: Plan) -> None:
        self.case, self.tools, self.plan = case, tools, plan
        self.reads = plan.reads
        self.used = 0
        self.repeats = 0
        self.active = ""
        self.baseline: dict[str, bool] = {}
        self.outcomes: dict[tuple[str, ...], Outcome] = {}
        self.hypotheses: dict[tuple[str, ...], Hypothesis] = {}
        self.registered: set[str] = set()
        self.repaired: set[str] = set()
        self.restart_cured: bool | None = None
        self.by_key = {c.key: c for c in plan.candidates}
        self.fixes = [c.key for c in plan.candidates if not c.workaround]
        self.workarounds = [c.key for c in plan.candidates if c.workaround]
        newer = [v for v in case.available_versions if number(v) > number(case.installed_version)]
        self.version = Action.version(max(newer, key=number)) if newer else None

    # hypotheses

    def hypothesis(self, keys: tuple[str, ...]) -> Hypothesis:
        if keys not in self.hypotheses:
            texts = [
                f"Version {self.case.installed_version} has a defect that a newer one fixes."
                if k == VERSION_KEY
                else self.by_key[k].statement
                for k in keys
            ]
            verdict = TWO if len(keys) > 1 else BUG if keys == (VERSION_KEY,) else CONFIG
            self.hypotheses[keys] = Hypothesis(
                f"h{len(self.hypotheses) + 1}", " Also: ".join(texts), verdict,
                Remedy(self.actions(keys)),
            )
        return self.hypotheses[keys]

    def actions(self, keys: tuple[str, ...]) -> tuple[Action, ...]:
        found: list[Action] = []
        for key in keys:
            found += [self.version] if key == VERSION_KEY else self.by_key[key].actions
        return tuple(sorted(found, key=lambda a: a.tag is Tag.VERSION))

    def explanations(self) -> list[tuple[str, ...]]:
        """What is on the table from the start."""
        singles = [(k,) for k in self.fixes or self.workarounds[:1]]
        if self.version:
            return [(VERSION_KEY,), *singles, *((k, VERSION_KEY) for k in self.fixes)]
        return singles

    # experiments

    def room(self) -> int:
        return MAX_EXPERIMENTS - self.used

    def experiment(self, call: Callable[[], ExperimentResult]) -> ExperimentResult:
        """A failed measurement says nothing: ask again, a limited number of
        times. Should the budget be empty after all, the result is "not
        measured", so that what is known can still be proposed."""
        for turn in range(MAX_REPEATS + 1):
            try:
                result = call()
            except BudgetExceeded as problem:
                self.used = MAX_EXPERIMENTS
                return ExperimentResult("", (), None, error=str(problem))
            self.used += bool(getattr(result, "charged", True))
            if not getattr(result, "measurement_failed", False):
                return result
            if turn == MAX_REPEATS or self.room() < 1 or not self.may_repeat():
                break
        return replace(result, symptom_present=None)

    def may_repeat(self) -> bool:
        self.repeats += 1
        return self.repeats <= MAX_REPEATS_PER_RUN

    def known(self, predictions: tuple[Prediction, ...]) -> tuple[Hypothesis, ...]:
        """The hypotheses behind the predictions. Sending one again is harmless,
        and needed if the experiment that introduced it failed."""
        by_id = {h.id: h for h in self.hypotheses.values()}
        return tuple(by_id[p.hypothesis_id] for p in predictions)

    def look(self, label: str) -> ExperimentResult:
        """Run a check on an untouched copy and make it the active one."""
        new = tuple(self.hypothesis(k) for k in self.explanations())
        result = self.experiment(lambda: self.tools.check_symptom(self.plan.checks[label], new))
        self.registered.update(h.id for h in new)
        if result.symptom_present is not None:
            self.active = label
            self.baseline[label] = result.symptom_present
        return result

    def predictions(self, keys: tuple[str, ...]) -> tuple[Prediction, ...]:
        """The tested explanation expects a cure. An explanation that needs
        something else as well, or a setting where only the version changes,
        expects the symptom to stay. A cure by a setting does not speak against
        a defect, because it may be a workaround: no prediction is made."""
        found = {self.hypothesis(keys).signature: Prediction(self.hypothesis(keys).id, False)}
        for other, hypothesis in self.hypotheses.items():
            if hypothesis.id not in self.registered or other == keys:
                continue
            needs_more = set(keys) < set(other)
            version_only = keys == (VERSION_KEY,) and hypothesis.implies is CONFIG
            if needs_more or version_only:
                found.setdefault(hypothesis.signature, Prediction(hypothesis.id, True))
        return tuple(found.values())

    def attempt(self, keys: tuple[str, ...]) -> Outcome | None:
        """Test one remedy, once. None when the budget does not allow it."""
        if keys in self.outcomes:
            return self.outcomes[keys]
        labels = {self.by_key[k].check for k in keys if k != VERSION_KEY}
        label = "B" if "B" in labels else "A"
        if self.room() < 1 + (label != self.active):
            return None
        if label != self.active:
            self.look(label)
            if self.active != label:
                return None
        hypothesis = self.hypothesis(keys)
        predictions = self.predictions(keys)
        actions = self.actions(keys)
        config = tuple(a for a in actions if a.tag is Tag.CONFIG)
        if VERSION_KEY in keys:
            result = self.experiment(
                lambda: self.tools.try_version_or_restart(
                    self.version, config, self.known(predictions), predictions, self.reads
                )
            )
        else:
            result = self.experiment(
                lambda: self.tools.try_actions(
                    config, self.known(predictions), predictions, self.reads
                )
            )
        self.registered.add(hypothesis.id)
        changes = result.reads.get("data_changes", [])
        cured = result.symptom_present is False and self.plan.healthy(label, result)
        effect = result.symptom_present is not None and (
            any(a.call is None for a in actions) or changed_something(changes)
        )
        outcome = Outcome(result, cured, side_effects(changes, config), effect)
        self.outcomes[keys] = outcome
        return outcome

    def restart_cures(self) -> bool | None:
        if self.restart_cured is None and self.room() > 0:
            stays = {
                h.signature: Prediction(h.id, True)
                for h in self.hypotheses.values()
                if h.id in self.registered
            }
            predictions = tuple(stays.values())
            result = self.experiment(
                lambda: self.tools.try_version_or_restart(
                    Action.restart(), (), self.known(predictions), predictions, self.reads
                )
            )
            if result.symptom_present is not None:
                self.restart_cured = not result.symptom_present
        return self.restart_cured

    def repair(self, keys: tuple[str, ...], fields: list[dict]) -> bool:
        """Name the old value of every field a request reset by omission."""
        changed = False
        for key in keys:
            candidate = self.by_key.get(key)
            if candidate is None or key in self.repaired:
                continue
            actions = []
            for action in candidate.actions:
                body = action.call.body if action.call else None
                if isinstance(body, dict) and not action.call.path.endswith("/tasks"):
                    missing = {}
                    for item in fields:
                        leaf = field_leaf(str(item.get("field", "")))
                        old = item.get("before")
                        if leaf in DERIVED:
                            continue
                        if re.fullmatch(r"\w+", leaf) and old != "<absent>" and leaf not in body:
                            missing[leaf] = old
                    if missing:
                        action = Action.api(
                            action.call.method, action.call.path, {**body, **missing}
                        )
                        changed = True
                actions.append(action)
            if changed:
                self.repaired.add(key)
                new_key = f"{key}-repaired"
                self.by_key[new_key] = replace(candidate, key=new_key, actions=tuple(actions))
        return changed

    def repaired_keys(self, keys: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(f"{k}-repaired" if k in self.repaired else k for k in keys)

    # search

    def solutions(self) -> Iterator[tuple[str, ...]]:
        """Remedies that work, best explained first. Lazy: the search goes on
        only when the gate has rejected the previous one."""
        version = (VERSION_KEY,)
        if self.version:
            outcome = self.attempt(version)
            if outcome and outcome.cured:
                if self.restart_cures() is False:
                    yield version
                return  # a cure by the version alone excludes the other verdicts
        if self.restart_cures() is not False:
            return  # without this control no definite verdict is honest
        impure: list[tuple[str, ...]] = []

        def works(keys: tuple[str, ...]) -> tuple[str, ...] | None:
            outcome = self.attempt(keys)
            if outcome is None or not outcome.cured:
                return None
            if outcome.side_effects:
                if self.repair(keys, outcome.side_effects):
                    better = self.repaired_keys(keys)
                    again = self.attempt(better)
                    if again and again.cured and not again.side_effects:
                        return better
                impure.append(keys)
                return None
            return keys

        # Same check together: changing the check costs an experiment.
        labels = list(dict.fromkeys(self.by_key[k].check for k in self.fixes))
        single: set[str] = set()
        for label in labels:
            group = [k for k in self.fixes if self.by_key[k].check == label]
            for key in group:
                if found := works((key,)):
                    single.add(key)
                    yield found
            if self.version and self.usable(VERSION_KEY):
                for key in group:
                    # Two remedies are two causes only if neither is enough.
                    if key not in single and self.usable(key):
                        if found := works((key, VERSION_KEY)):
                            yield found
        for i, first in enumerate(self.fixes):
            for second in self.fixes[i + 1 :]:
                if not {first, second} & single and self.usable(first) and self.usable(second):
                    if found := works((first, second)):
                        yield found
        yield from impure

    def negative(self, keys: tuple[str, ...]) -> bool:
        outcome = self.outcomes.get(keys)
        return bool(outcome and outcome.result.symptom_present is False)

    def usable(self, key: str) -> bool:
        """Measured alone, and alone not a cure."""
        outcome = self.outcomes.get((key,))
        return bool(outcome and outcome.measured and not outcome.cured)

    def rivals(self, keys: tuple[str, ...]) -> Iterator[tuple[str, ...]]:
        """Tested explanations with another verdict and a real effect."""
        verdict = self.hypothesis(keys).implies
        if verdict is CONFIG:
            order = [(VERSION_KEY,)]
        else:
            singles = [(k,) for k in [*self.fixes, *self.workarounds]]
            if verdict is BUG:
                # The strongest rival removes the symptom too; find it first.
                for single in singles:
                    self.attempt(single)
                singles.sort(key=lambda k: not self.negative(k))
            # Already measured ones first: they cost nothing.
            order = [k for k in singles if k in self.outcomes]
            order += [(VERSION_KEY,)] if verdict is TWO else []
            order += [k for k in singles if k not in self.outcomes]
        parts = set(self.hypothesis(keys).remedy.components())
        for rival in order:
            if rival == (VERSION_KEY,) and not self.version:
                continue
            if set(self.hypothesis(rival).remedy.components()) == parts:
                continue
            outcome = self.attempt(rival)
            if outcome and outcome.measured and outcome.effect:
                yield rival

    # talking to the gate

    def supported(self, keys: tuple[str, ...]) -> bool:
        status = {}
        for outcome in self.outcomes.values():
            status.update(outcome.result.hypothesis_status)
        return status.get(self.hypothesis(keys).id) == "SUPPORTED"

    def propose(self, keys: tuple[str, ...], rival: tuple[str, ...]) -> Any:
        chosen, other = self.hypothesis(keys), self.hypothesis(rival)
        # Check B alone may be negative from the start: a wrong setting then
        # shows only in what the page asks today, which is check A.
        label = self.active if self.baseline.get(self.active) else "A"
        reply = (
            f"We reproduced the problem on a copy of your installation. {chosen.statement} "
            "The proposed change removed it there; the alternative we compared was: "
            f"{other.statement}"
        )
        return self.tools.propose_verdict(
            Proposal(
                chosen.implies,
                (chosen, other),
                chosen.id,
                other.id,
                self.plan.checks[label],
                reply,
            )
        )

    def begin(self) -> bool:
        """Reproduce the symptom, with another reading of the complaint if needed."""
        result = self.look("A")
        for check in self.plan.fallback_checks:
            if result.symptom_present or self.room() < 5:
                break
            self.plan.checks["A"] = check
            result = self.look("A")
        if result.symptom_present and (better := self.plan.refine(result)):
            before = self.plan.checks["A"]
            self.plan.checks["A"] = better
            if not self.look("A").symptom_present:
                self.plan.checks["A"] = before
                return bool(self.look("A").symptom_present)
        return bool(result.symptom_present)

    def run(self) -> bool:
        """True when a definite proposal was accepted."""
        if not self.begin():
            return False
        for keys in self.solutions():
            while keys:
                if not self.supported(keys):
                    break
                feedback = None
                for rival in self.rivals(keys):
                    feedback = self.propose(keys, rival)
                    if gate_unmeasured(feedback):  # given back once; a second ends the run
                        feedback = self.propose(keys, rival)
                        if gate_unmeasured(feedback):
                            return False
                    if feedback.accepted or not feedback.proposals_left:
                        return feedback.accepted
                    if CheckCode.RIVAL not in feedback.failed or len(feedback.failed) > 1:
                        break
                keys = self.after_rejection(keys, feedback)
        return False

    def after_rejection(self, keys: tuple[str, ...], feedback: Any) -> tuple[str, ...]:
        """The remedy without what the gate named, tested again, or nothing.
        A field reset by omission is named in the request (DATA); an unneeded
        action or field is dropped. Any other reason, such as a remedy that does
        not hold at another time of day, sends the search on."""
        if feedback is None:
            return ()
        changed = names_in(feedback, "messages") + "\n" + names_in(feedback, "changed_fields")
        listed = self.outcomes[keys].result.reads.get("data_changes", [])
        listed = listed if isinstance(listed, (list, tuple)) else []
        changes = [c for c in listed if isinstance(c, dict)]
        named = [c for c in changes if mentions(changed, field_leaf(str(c.get("field", "?"))))]
        better: tuple[str, ...] = ()
        if CheckCode.DATA in feedback.failed and self.repair(keys, named):
            better = self.repaired_keys(keys)
        else:
            unneeded = names_in(feedback, "unneeded_fields")
            better = self.without_named(keys, unneeded, changes)
            if not better and CheckCode.MINIMAL in feedback.failed:
                return self.without_spare_actions(keys)
        outcome = self.attempt(better) if better else None
        return better if outcome and outcome.cured else ()

    def without_spare_actions(self, keys: tuple[str, ...]) -> tuple[str, ...]:
        """The gate does not say which action is spare: leave out one at a time
        and keep it out if the remedy still works. A part with one action is
        needed or was tested alone already."""
        best = keys
        for position, key in enumerate(keys):
            if key == VERSION_KEY:
                continue
            for index, action in enumerate(self.by_key[key].actions):
                current = self.by_key[best[position]]
                if len(current.actions) < 2 or self.room() < 1:
                    break
                shorter = tuple(a for a in current.actions if a != action)
                new_key = f"{key}-without-{index}"
                self.by_key[new_key] = replace(current, key=new_key, actions=shorter)
                trial = (*best[:position], new_key, *best[position + 1 :])
                outcome = self.attempt(trial)
                if outcome and outcome.cured:
                    best = trial
        return best if best != keys else ()

    def without_named(
        self, keys: tuple[str, ...], text: str, changes: list[dict]
    ) -> tuple[str, ...]:
        """New keys for the remedy without the named fields. Nothing
        if none is named or if a whole part would go: that was tested alone."""
        found = []
        changed = False
        for key in keys:
            if key == VERSION_KEY:
                found.append(key)
                continue
            actions = self.by_key[key].actions
            kept = tuple(
                slim
                for action in actions
                if not moves_named_task(text, action)
                and (slim := without_fields(action, text, changes))
            )
            if not kept:
                return ()
            if kept == actions:
                found.append(key)
                continue
            changed = True
            new_key = f"{key}-reduced"
            if new_key in self.by_key:
                return ()
            self.by_key[new_key] = replace(self.by_key[key], key=new_key, actions=kept)
            found.append(new_key)
        return tuple(found) if changed else ()


def names_in(feedback: Any, name: str) -> str:
    value = getattr(feedback, name, None) or ()
    return value if isinstance(value, str) else "\n".join(str(v) for v in value)


def mentions(text: str, word: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text))


def moves_named_task(text: str, action: Action) -> bool:
    """Is the named field the column of the task that this action moves?"""
    body = action.call.body if action.call else None
    task = body.get("task_id") if isinstance(body, dict) else None
    return task is not None and bool(re.search(rf"\btasks?\[{task}\]", text))


def without_fields(action: Action, text: str, changes: list[dict]) -> Action | None:
    """The action with every named field back at its old value; None if that
    leaves nothing to change. Only fields the remedy really changed count."""
    body = action.call.body if action.call else None
    if not isinstance(body, dict):
        return action
    changed = {field_leaf(str(c.get("field", ""))): c for c in changes}
    changed = {k: c for k, c in changed.items() if k in body and k not in DERIVED}
    named = {k for k in changed if mentions(text, k)}
    if not named:
        return action
    if named == set(changed):
        return None
    slim = {k: changed[k].get("before") if k in named else v for k, v in body.items()}
    slim = {k: v for k, v in slim.items() if v != "<absent>"}
    return Action.api(action.call.method, action.call.path, slim)


def gate_unmeasured(feedback: Any) -> bool:
    return any(getattr(c, "value", c) == "MEASUREMENT" for c in feedback.failed)


def changed_something(changes: Any) -> bool:
    if isinstance(changes, dict):
        return "error" not in changes  # a summary of very many changes
    return bool(changes)


def number(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", version))


def run(case: Case, tools: Any, llm: Any) -> None:
    try:
        state = {"/" + path.lstrip("/"): body for path, body in case.state.items()}
        case = replace(case, state=state)
        plan = make_plan(case, Reader(case, tools))
        if plan and Engine(case, tools, plan).run():
            return
        tools.propose_verdict(Proposal(Verdict.NOT_PROVEN))
    except BudgetExceeded:
        return  # the run is over; without an accepted proposal it is NOT_PROVEN
