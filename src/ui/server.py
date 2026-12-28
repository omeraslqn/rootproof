"""The local web server: static page, run records as JSON, start, stop and approve.

It listens on 127.0.0.1 only and never reads `.env`. Reading needs a local Host header
(so a foreign name that points here is refused); starting, stopping and approving also
need this page's own Origin.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import subprocess
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from runner.__main__ import LEDGER, all_worlds, heldout_worlds
from runner.batch import RESERVE_MARGIN, ROOT, attempts, read_events
from runner.issue_draft import issue_draft, read_run
from runner.policy import POLICIES
from runner.quota import DAILY_STOP, QuotaLedger

from trap import DEFAULT_TASKS, LIMITS, MAX_NAME, MAX_TASKS, NOTE, SetupError, read_setup
from trap.world import CASE_ID as TRAP
from vikunja_env.env import missing

from .opening import opening
from .view import BROKE_OFF, build, verdict_name
from .worker import ask_to_stop

STATIC = Path(__file__).with_name("static")
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                               "img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
    "Cross-Origin-Resource-Policy": "same-origin"}
MAX_BODY = 10_000
HELD = POLICIES["k4"].llm_calls + RESERVE_MARGIN  # requests a run with the agent sets aside
MODES = ("playbook", "full")
CAUSE_NAMES = {"bug": "a software bug", "setting": "a wrong setting"}
# What an attentive reader could object to; said on the page, and only here in the code.
# The 4 of 4 are in runs/audit_trap/swap.log.
ADDRESS_NOTE = (
    "The address of the customer's page can hint at the cause. The verdict still comes from the experiments.")
ADDRESS_MORE = (
    "The investigation is not told the cause, but the installation can give it away: this bug only occurs on the "
    "board of a saved filter, so the address of the page that the customer has open differs between the two causes. "
    "Someone who knows this could guess the cause from it. The verdict comes from the experiments on copies: when "
    "an audit showed the playbook the other kind of address, the verdict was still right in 4 of 4 runs. The "
    "address only affects which fix is tried next.")
# What the customer complains about, in a few words. Never a cause.
TITLES = {
    "case-qvte": "Empty column over its limit",
    "case-hzmo": "Empty column over its limit",
    "case-wkdu": "Tasks show as #25",
    "case-rbyo": "Today's task not in filter",
    "case-nfgi": "Today's task not in filter",
    "case-abzg": "Finished task stays in Doing",
    "case-cgia": "Shipped cards count as open",
    "case-dmfo": "Due today but not listed",
    "case-hudp": "Weekly task in wrong column",
    "case-ysoa": "Weekly task in wrong column",
    "case-jfwk": "Monthly task skips February",
    "case-qhtc": "Urgent task not listed",
    "case-wmgo": "Undated tasks are missing",
}


def _why_refused(message: str) -> str:
    """One sentence for a visitor. The message itself is shown under Details."""
    if message.startswith("leak scan"):
        return ("The run did not begin: a check before every run found that the text of this case also stands "
                "in our own notes, which could give the answer away.")
    if "missing in .env" in message:
        return "The run did not begin: a key that it needs is missing on this computer."
    return "The run did not begin: a check before the start refused it."


class Problem(Exception):
    def __init__(self, status: int, text: str) -> None:
        super().__init__(text)
        self.status = status


def _json(path: Path) -> dict[str, Any] | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class App:
    """Finds runs, starts the worker and records approvals. `home` holds everything it
    writes; `recorded` are finished batches that are only read."""

    def __init__(self, home: Path = ROOT / "runs" / "ui", recorded: dict[str, Path] | None = None,
                 ledger: Path = LEDGER, engine: tuple[str, ...] = ("-m", "ui.engine")) -> None:
        self.home, self.ledger = home, QuotaLedger(ledger)
        self.engine = engine
        self.live = home / "live"
        self.live.mkdir(parents=True, exist_ok=True)
        self.sets = {"known": all_worlds(), "heldout": heldout_worlds()}
        self.worlds = {k: w for group in self.sets.values() for k, w in group.items()}
        self._lock = threading.Lock()
        self._worker: subprocess.Popen | None = None
        self._current: str | None = None
        self._opening: dict[str, Any] | None = None
        self.recordings: dict[str, dict[str, Any]] = {}
        for label, folder in (recorded if recorded is not None else {
                "Test of 26 December": ROOT / "runs" / "stageB" / "main",
                "First trial, 23 December": ROOT / "runs" / "stage4" / "main"}).items():
            self._find_recordings(label, folder)

    # --- what exists ----------------------------------------------------------------

    def _find_recordings(self, label: str, batch: Path) -> None:
        """Every completed run of the playbook or the agent, good or bad."""
        if not batch.is_dir():
            return
        runs = [r for slot, found in attempts(batch).items() if slot.arm in ("k1", "k4")
                for r in found if r["status"] == "completed"]
        by_name = {r["folder"].name: r["folder"] for r in runs}
        used = set()
        for run in runs:
            route = run["start"].get("route") or {}
            if run["start"]["arm"] == "k4":
                playbook = by_name.get(route.get("playbook_run"))
                used.add(route.get("playbook_run"))
                self._recording(label, run, playbook, run["folder"])
        for name, run in ((r["folder"].name, r) for r in runs if r["start"]["arm"] == "k1"):
            if name not in used:
                self._recording(label, run, run["folder"], None)

    def opening(self) -> dict[str, Any] | None:
        """The first screen, read once from the recordings."""
        if self._opening is None:
            self._opening = opening(self.recordings, {k: w.complaint for k, w in self.worlds.items()})
        return self._opening

    def _recording(self, label: str, run: dict[str, Any], playbook: Path | None, agent: Path | None) -> None:
        name = f"{run['folder'].parent.parent.name}.{run['folder'].name}"
        self.recordings[name] = {
            "id": name, "case_id": run["start"]["case_id"], "batch": label, "playbook": playbook, "agent": agent,
            "started": read_events((playbook or agent) / "events.jsonl")[0]["ts"],
            "arms": "playbook, then agent" if playbook and agent else "agent only" if agent else "playbook only",
            "verdict": verdict_name(run["end"]["verdict"]), "repeat": run["start"]["repeat"]}

    def _live_run(self, name: str) -> dict[str, Any] | None:
        request = _json(self.live / name / "request.json") if name in self._live_names() else None
        if request is None:
            return None
        folder = self.live / name / "trap" if request["mode"] == "trap" else self.live / name
        found = {slot.arm: runs[-1]["folder"] for slot, runs in attempts(folder).items()}
        return {**request, "id": name, "playbook": found.get("k1"), "agent": found.get("k4")}

    def _live_names(self) -> list[str]:
        return sorted((p.name for p in self.live.iterdir() if (p / "request.json").exists()), reverse=True)

    def busy(self) -> str | None:
        """The run whose worker is still going, also one that an earlier server started."""
        if self._worker and self._worker.poll() is None:
            return self._current
        with open(self.home / "worker.lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
                return None
            except BlockingIOError:
                pass
        return next((n for n in self._live_names() if not (self.live / n / "worker.json").exists()), "unknown")

    def quota(self) -> dict[str, Any]:
        used, held = self.ledger.used_today(), self.ledger.reserved()
        return {"used": used, "held": held, "stop": DAILY_STOP, "needed": HELD,
                "left": max(0, DAILY_STOP - 1 - used - held), "enough": used + held + HELD < DAILY_STOP}

    def overview(self) -> dict[str, Any]:
        cases = [{"id": k, "group": group, "title": self._title(k), "complaint": w.complaint, "facts": list(w.customer_facts),
                  "installed": w.installed_version,
                  "newer": [v for v in w.available_versions if v != w.installed_version]}
                 for group, worlds in self.sets.items() for k, w in worlds.items()]
        shown = [{k: v for k, v in r.items() if k not in ("playbook", "agent")} for r in self.recordings.values()]
        busy, traps = self.busy(), []
        for name in self._live_names():
            if name != busy and name.endswith(TRAP):
                run = self.run(name)
                traps.append({"id": name, "started": run["started"], "result": run["outcome"]["name"],
                              "outcome": (run["reveal"] or {}).get("outcome")})
            elif name != busy:
                run, found = self.run(name), self._live_run(name)
                shown.insert(0, {"id": name, "case_id": run["case_id"], "batch": "Started from this page",
                                 "started": run["started"], "repeat": 1, "verdict": run["outcome"]["name"],
                                 "arms": "playbook, then agent" if found["agent"] else "playbook only"})
        return {"opening": self.opening(), "cases": cases, "recordings": shown, "quota": self.quota(), "busy": busy,
                "trap": {"complaint": self.worlds["case-qvte"].complaint, "note": NOTE, "address": ADDRESS_NOTE,
                         "address_more": ADDRESS_MORE, "limits": list(LIMITS), "tasks": list(DEFAULT_TASKS), "most_tasks": MAX_TASKS,
                         "longest_name": MAX_NAME, "runs": traps}}

    def _title(self, case: str) -> str:
        """The short title; cases that share one are told apart by a letter."""
        title = TITLES.get(case) or self.worlds[case].complaint
        same = [k for k in self.worlds if TITLES.get(k) == title]
        return f"{title} ({'ABCDEFGH'[same.index(case)]})" if len(same) > 1 else title

    # --- one run ------------------------------------------------------------------------

    def run(self, name: str) -> dict[str, Any]:
        if found := self.recordings.get(name):
            shown = self._shown(found, "recording", {"state": "finished", "note": None})
            return shown | {"issue_draft": self._issue_draft(found, shown["outcome"])}
        found = self._live_run(name)
        if found is None:
            raise Problem(404, "There is no such run.")
        busy = self.busy() == name  # before reading, so that a last step is not missed
        found = self._live_run(name)
        shown = self._shown(found, "live", {})
        ended = {} if busy else _json(self.live / name / "worker.json") or {}
        note, agent_missing = None, found["mode"] == "full" and found["agent"] is None
        if agent_missing:  # the playbook alone is not the run that was asked for
            if ended.get("state") == "done" and not ended.get("model_available") and shown["outcome"]:
                # The router was about to start the agent; the ledger refused it.
                note = (f"The agent was not started: it needs {HELD} free model requests set aside, and too few "
                        "were left that day. This is the result of the playbook alone.")
            else:
                shown["outcome"] = None
        decided = (shown["outcome"] or {}).get("kind") == "verdict"
        if busy and not decided:
            shown["outcome"] = None
        elif not busy:
            for item in shown["items"]:
                if item["status"] == "running":  # nobody is working on it any more
                    item["status"] = "cut_off"
            if decided and ended.get("state") == "stopped":
                note = f"{ended['message']} The verdict had been reached before that."
            elif not decided:
                shown["outcome"] = self._no_result(shown["outcome"], ended)
        state = "finished" if decided else "running" if busy else \
            "stopped" if ended.get("state") == "stopped" else "failed"
        shown |= {"reveal": self._reveal(name) if decided and found["mode"] == "trap" else None, "state": state, "busy": busy, "note": note, "quota": self.quota(),
                  "issue_draft": None if busy else self._issue_draft(found, shown["outcome"]),  # result.json comes last
                  "stopping": busy and (self.live / name / "stop.json").exists(),
                  "approval": next((a for a in reversed(self._approvals()) if a["run"] == name), None)}
        return shown

    @staticmethod
    def _issue_draft(found: dict[str, Any], outcome: dict[str, Any] | None) -> str | None:
        """A text for the maintainers, only of a run that is over and has a verdict. It is sent nowhere."""
        folder = found["agent"] or found["playbook"]
        if (outcome or {}).get("kind") != "verdict" or not (folder / "result.json").exists():
            return None
        return issue_draft(read_run(folder))

    def _reveal(self, name: str) -> dict[str, Any] | None:
        """What the person had hidden; it is on disk only once the investigation has ended."""
        told = _json(self.live / name / "trap" / "reveal.json")
        return told and {
            "outcome": told["outcome"], "hidden": CAUSE_NAMES[told["setup"]["cause"]],
            "expected": verdict_name(told["expected"]), "limit": told["setup"]["limit"],
            "tasks": told["setup"]["tasks"], "note": NOTE}

    @staticmethod
    def _no_result(outcome: dict[str, Any] | None, ended: dict[str, Any]) -> dict[str, Any]:
        """Why a run that is over has no verdict. A stop is no technical failure."""
        if ended.get("state") == "stopped":
            return {"kind": "no_result", "name": "Stopped", "detail": None, "text":
                    f"{ended['message']} The run was not finished, so there is no verdict and no reply."}
        if ended.get("state") == "refused":
            return {"kind": "no_result", "name": "Not started", "text": _why_refused(ended["message"]),
                    "detail": ended["message"]}
        return outcome or {"kind": "no_result", "name": "No result", "text": BROKE_OFF,
                           "detail": ended.get("message") or "The run left no outcome. Its log is in its folder."}

    @staticmethod
    def _shown(found: dict[str, Any], kind: str, more: dict[str, Any]) -> dict[str, Any]:
        out = build(found["playbook"], found["agent"])
        if (out["outcome"] or {}).get("reply"):
            out["outcome"]["reply_sha256"] = hashlib.sha256(out["outcome"]["reply"].encode()).hexdigest()
        return {"id": found["id"], "kind": kind, "case_id": found["case_id"], "started": found["started"],
                "batch": found.get("batch"), "mode": found.get("mode"), **out, "approval": None, **more}

    # --- actions ---------------------------------------------------------------------------

    def start(self, case: Any, mode: Any) -> str:
        if not isinstance(case, str) or case not in self.worlds or mode not in MODES:
            raise Problem(400, "Unknown case or mode.")
        return self._launch(case, mode)

    def start_trap(self, data: Any) -> str:
        """Check what the person hides and hand it to the run. It is not kept here."""
        try:
            read_setup(data)
        except SetupError as error:
            raise Problem(400, "\n".join(error.problems)) from None
        return self._launch(TRAP, "trap", json.dumps(data).encode() + b"\n")

    def _launch(self, case: str, mode: str, line: bytes = b"") -> str:
        if why := missing():
            raise Problem(409, why)
        with self._lock:
            if self.busy():
                raise Problem(409, "Another run is still going. Only one runs at a time.")
            if mode == "full" and not (quota := self.quota())["enough"]:
                raise Problem(409, f"Not enough free model requests are left today: {quota['left']} left, "
                                   f"{HELD} are set aside for a run. Run the playbook only, or replay a recording.")
            name = f"ui-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{case}"
            folder = self.live / name
            try:
                folder.mkdir()
            except FileExistsError:
                raise Problem(409, "A run was started a moment ago.") from None
            fresh = folder / "request.new"
            fresh.write_text(json.dumps({"case_id": case, "mode": mode, "started": _now()}) + "\n", encoding="utf-8")
            fresh.replace(folder / "request.json")
            with open(folder / "worker.log", "w") as log:
                self._worker = subprocess.Popen(
                    [sys.executable, "-m", "ui.worker", "--out", str(folder),
                     *(["--pass-line"] if line else []), "--",
                     sys.executable, *self.engine, "--case", case, "--mode", mode, "--out", str(folder)],
                    cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, stdin=subprocess.PIPE,
                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                self._worker.stdin.write(line)
                self._worker.stdin.close()
            except BrokenPipeError:  # it has ended already; the page shows that
                pass
            self._current = name
            return name

    def stop(self, by: str = "page") -> None:
        """Ask the worker to end the run. Asking again, or when nothing is going, does nothing."""
        name = self.busy()
        if name in self._live_names():
            ask_to_stop(self.live / name, by)

    def close(self) -> None:
        """End a run that this server started, and wait until it is gone."""
        if self._worker and self._worker.poll() is None:
            ask_to_stop(self.live / self._current, "server")
            self._worker.wait()

    def _approvals(self) -> list[dict[str, Any]]:
        return read_events(self.home / "approvals.jsonl")

    def approve(self, name: Any, person: Any, sha256: Any) -> dict[str, Any]:
        """Record that a person approved exactly the reply that was shown. Nothing is sent."""
        person = " ".join(person.split()) if isinstance(person, str) else ""
        if not 1 <= len(person) <= 80 or not person.isprintable():
            raise Problem(400, "Enter the name of the person who approves (up to 80 characters).")
        with self._lock:
            run = self.run(name if isinstance(name, str) else "")
            outcome = run["outcome"] or {}
            if run["state"] != "finished" or not outcome.get("reply"):
                raise Problem(409, "This run has no reply to approve.")
            if outcome["reply_sha256"] != sha256:
                raise Problem(409, "The reply on the page is not the recorded one. Reload the page.")
            if run["approval"]:
                raise Problem(409, "This reply was already approved.")
            entry = {"at": _now(), "run": name, "source": run["kind"], "case_id": run["case_id"],
                     "verdict": outcome["verdict"], "approved_by": person, "reply_sha256": sha256,
                     "reply": outcome["reply"], "sent": False}
            with open(self.home / "approvals.jsonl", "a", encoding="utf-8") as file:
                file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry


class Handler(BaseHTTPRequestHandler):
    app: App
    server_version, sys_version = "RootProof", ""
    timeout = 30

    def _hosts(self) -> tuple[str, str]:
        port = self.server.server_address[1]
        return f"127.0.0.1:{port}", f"localhost:{port}"

    def _answer(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        for name, value in {**HEADERS, "Content-Type": f"{kind}; charset=utf-8",
                            "Content-Length": str(len(body))}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _reply(self, make: Any) -> None:
        try:
            if self.headers.get("Host") not in self._hosts():
                raise Problem(403, "Only local requests are answered.")
            status, value = 200, make()
        except Problem as error:
            status, value = error.status, {"error": str(error)}
        except Exception as error:  # the detail stays in the terminal
            print(f"{self.command} failed: {type(error).__name__}: {error}", file=sys.stderr)
            status, value = 500, {"error": "Something went wrong on the server. See its terminal."}
        self._answer(status, json.dumps(value, ensure_ascii=False).encode(), "application/json")

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path in FILES and self.headers.get("Host") in self._hosts():
            name, kind = FILES[url.path]
            self._answer(200, (STATIC / name).read_bytes(), kind)
            return

        def make() -> Any:
            if url.path == "/api/overview":
                return self.app.overview()
            if url.path == "/api/run":
                return self.app.run((parse_qs(url.query).get("id") or [""])[0])
            raise Problem(404, "Not found.")
        self._reply(make)

    def do_POST(self) -> None:
        def make() -> Any:
            # A browser always names the origin here; other sites cannot forge it.
            if self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
                raise Problem(403, "This action is only accepted from the page itself.")
            if self.headers.get_content_type() != "application/json":
                raise Problem(415, "Send JSON.")
            length = self.headers.get("Content-Length", "")
            if not length.isdigit() or int(length) > MAX_BODY:
                raise Problem(413, "The request is too large or has no length.")
            try:
                data = json.loads(self.rfile.read(int(length)))
            except (ValueError, RecursionError):
                raise Problem(400, "Send valid JSON.") from None
            if not isinstance(data, dict):
                raise Problem(400, "Send a JSON object.")
            if self.path == "/api/start":
                return {"id": self.app.start(data.get("case_id"), data.get("mode"))}
            if self.path == "/api/trap":
                return {"id": self.app.start_trap(data)}
            if self.path == "/api/stop":
                self.app.stop()
                return {}
            if self.path == "/api/approve":
                return self.app.approve(data.get("run"), data.get("approved_by"), data.get("reply_sha256"))
            raise Problem(404, "Not found.")
        self._reply(make)

    def log_message(self, *args: Any) -> None:
        """No access log."""


def make_server(app: App, port: int) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server
