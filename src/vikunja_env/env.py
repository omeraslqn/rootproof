"""Run throwaway local Vikunja instances (single binary + SQLite) on macOS.

Every instance lives in its own randomly named temp folder and listens on a
free port of 127.0.0.1. Nothing in the paths or ports describes a scenario.
Stdlib only.
"""

import atexit
import hashlib
import json
import os
import platform
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

VENDOR = Path(__file__).resolve().parents[2] / "vendor"
VERSIONS = ("2.3.0", "2.4.0")
DEAD_PROXY = "http://127.0.0.1:9"  # nothing listens here; blocks HTTP egress

BASE_CONFIG = {
    "service.timezone": "GMT",
    "service.jwtttlshort": "86400",
    "ratelimit.noauthlimit": "100000",
    "log.http": "off",
    # No outbound network features.
    "mailer.enabled": "false",
    "service.enableemailreminders": "false",
    "webhooks.enabled": "false",
    "outgoingrequests.proxyurl": DEAD_PROXY,
    "sentry.enabled": "false",
    "sentry.frontendenabled": "false",
    "backgrounds.providers.unsplash.enabled": "false",
    "migration.todoist.enable": "false",
    "migration.trello.enable": "false",
    "migration.microsofttodo.enable": "false",
    "auth.openid.enabled": "false",
    "auth.ldap.enabled": "false",
    "autotls.enabled": "false",
    "metrics.enabled": "false",
    "plugins.enabled": "false",
}
# Managed by this module; callers may not override them.
RESERVED = {
    "service.interface", "service.publicurl", "service.rootpath",
    "service.secret", "service.unixsocket", "database.type", "database.path",
    "files.basepath", "files.type",
}
REDACTED_KEYS = {"password", "token", "old_password", "new_password"}


class VikunjaError(RuntimeError):
    pass


@dataclass
class Response:
    status: int
    body: Any  # parsed JSON, or text when the body is not JSON
    headers: Dict[str, str]


@dataclass
class Snapshot:
    """Immutable copy of a stopped instance: data, config and signing secret."""

    path: Path
    version: str
    config: Dict[str, str]
    secret: str = field(repr=False)
    fingerprint: str = ""
    clock_start: Optional[int] = None

    def delete(self) -> None:
        shutil.rmtree(self.path.parent, ignore_errors=True)


def binary(version: str) -> Path:
    if version not in VERSIONS:
        raise VikunjaError("unknown version %r" % version)
    return VENDOR / ("vikunja-" + version) / ("vikunja-v%s-darwin-10.15-arm64" % version)


def missing() -> Optional[str]:
    """Why no copy can run on this computer, in one sentence for a person, or None."""
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        return "Live runs need an Apple silicon Mac; the recorded runs can be viewed without one."
    absent = [v for v in VERSIONS if not binary(v).exists()]
    if absent:
        return ("Vikunja %s was not found: run `sh scripts/get_vikunja.sh` in the repository folder, "
                "then try again." % " and ".join(absent))
    return None


def tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(str(path.relative_to(root)).encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def start(
    version: str,
    config: Optional[Dict[str, str]] = None,
    snapshot: Optional[Snapshot] = None,
    clock_start: Optional[int] = None,
) -> "Instance":
    """Start an instance: empty, or a fresh copy of `snapshot`.

    A copy keeps the snapshot's config; `config` entries override it. Starting
    a 2.3.0 snapshot with 2.4.0 migrates the copy, never the snapshot.
    `clock_start` (unix seconds) shifts the wall clock of this process only; the
    clock begins there on every start and restart, and copies inherit it. So
    `created` order is unreliable across a restart, and tokens issued before a
    large forward jump expire (401): log in again. See testclock.c for limits.
    """
    config = dict(config or {})
    bad = RESERVED & set(config)
    if bad:
        raise VikunjaError("reserved config keys: %s" % sorted(bad))
    merged = {**(snapshot.config if snapshot else BASE_CONFIG), **config}
    if snapshot and tree_hash(snapshot.path) != snapshot.fingerprint:
        raise VikunjaError("snapshot was modified")
    root = Path(tempfile.mkdtemp(prefix="app-"))
    if snapshot:
        shutil.copytree(snapshot.path, root / "data")
    else:
        (root / "data" / "files").mkdir(parents=True)
    secret = snapshot.secret if snapshot else secrets.token_hex(32)
    if snapshot and clock_start is None:
        clock_start = snapshot.clock_start
    instance = Instance(version, root, merged, secret, clock_start)
    try:
        instance.start()
    except BaseException:
        instance.destroy()
        raise
    return instance


class Instance:
    def __init__(self, version: str, root: Path, config: Dict[str, str],
                 secret: str, clock_start: Optional[int] = None):
        self.version = version
        self.root = root
        self.config = config
        self.clock_start = clock_start
        self.token: Optional[str] = None
        self.records: List[Dict[str, Any]] = []
        self.port: Optional[int] = None
        self.last_exit_code: Optional[int] = None
        self._secret = secret
        self._process: Optional[subprocess.Popen] = None
        atexit.register(self.stop)

    def __enter__(self) -> "Instance":
        return self

    def __exit__(self, *_: Any) -> None:
        self.destroy()

    # --- lifecycle -------------------------------------------------------

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def log_path(self) -> Path:
        return self.root / "server.log"

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self, timeout: float = 60) -> None:
        if self.running:
            raise VikunjaError("already running")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        with self.log_path.open("ab") as log:
            self._process = subprocess.Popen(
                [str(binary(self.version)), "web"], cwd=str(self.root),
                env=self._environment(), stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                raise VikunjaError("server exited with %s:\n%s" % (
                    self._process.returncode, self.log_tail()))
            try:
                info = self._send("GET", "/info", None, None, timeout=2)
            except OSError:
                time.sleep(0.05)
                continue
            if info.status == 200 and info.body.get("version") == "v" + self.version:
                return
            raise VikunjaError("unexpected server on port %s: %s" % (self.port, info))
        self.stop()
        raise VikunjaError("not ready after %ss:\n%s" % (timeout, self.log_tail()))

    def stop(self, timeout: float = 20) -> None:
        """Stop only the process this object started."""
        process, self._process = self._process, None
        if process is None:
            return
        if process.poll() is None:
            process.send_signal(signal.SIGINT)  # graceful shutdown; SIGTERM is not handled
            try:
                process.wait(timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.last_exit_code = process.returncode

    def restart(self) -> None:
        """Restart with the same version, data and config (port may change)."""
        self.stop()
        self.start()

    def destroy(self) -> None:
        self.stop()
        atexit.unregister(self.stop)
        shutil.rmtree(self.root, ignore_errors=True)

    def snapshot(self) -> Snapshot:
        if self.running:
            raise VikunjaError("stop the instance before taking a snapshot")
        path = Path(tempfile.mkdtemp(prefix="app-")) / "data"
        shutil.copytree(self.data, path)
        return Snapshot(path, self.version, dict(self.config), self._secret,
                        tree_hash(path), self.clock_start)

    def log_tail(self, lines: int = 30) -> str:
        return "\n".join(self.log_path.read_text(errors="replace").splitlines()[-lines:])

    def _environment(self) -> Dict[str, str]:
        config = {
            **self.config,
            "service.interface": "127.0.0.1:%d" % self.port,
            "service.publicurl": "http://127.0.0.1:%d/" % self.port,
            "service.rootpath": str(self.root),
            "service.secret": self._secret,
            "database.type": "sqlite",
            "database.path": str(self.data / "app.db"),
            "files.basepath": str(self.data / "files"),
        }
        # Deliberately not inheriting the caller's environment (keys, HOME...).
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.root), "TZ": "UTC",
               "HTTP_PROXY": DEAD_PROXY, "HTTPS_PROXY": DEAD_PROXY}
        for key, value in config.items():
            env["VIKUNJA_" + key.upper().replace(".", "_")] = str(value)
        if self.clock_start is not None:
            env["DYLD_INSERT_LIBRARIES"] = str(clock_library())
            env["TEST_CLOCK_START"] = str(int(self.clock_start))
        return env

    # --- API -------------------------------------------------------------

    def request(self, method: str, path: str, body: Any = None,
                auth: bool = True) -> Response:
        """Call /api/v1<path>. HTTP errors are returned, not raised; every call
        is appended to `records` with credentials redacted."""
        response = self._send(method, path, body, self.token if auth else None)
        self.records.append({
            "version": self.version, "method": method, "path": path,
            "request": _redact(body), "status": response.status,
            "response": _redact(response.body),
        })
        return response

    def register(self, username: str, password: str) -> Dict[str, Any]:
        """Create a synthetic user and log in as it."""
        response = self.request("POST", "/register", {
            "username": username, "password": password,
            "email": username + "@example.invalid"}, auth=False)
        if response.status != 200:
            raise VikunjaError("register failed: %s" % response)
        self.login(username, password)
        return response.body

    def login(self, username: str, password: str) -> None:
        response = self.request("POST", "/login", {
            "username": username, "password": password}, auth=False)
        if response.status != 200:
            raise VikunjaError("login failed: %s" % response)
        self.token = response.body["token"]

    def _send(self, method: str, path: str, body: Any, token: Optional[str],
              timeout: float = 30) -> Response:
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(
            "http://127.0.0.1:%d/api/v1%s" % (self.port, path),
            data=data, headers=headers, method=method)
        # Ignore any proxy configured on the host.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=timeout) as reply:
                return _response(reply.status, reply)
        except urllib.error.HTTPError as error:
            with error:
                return _response(error.code, error)


def _response(status: int, reply: Any) -> Response:
    raw = reply.read().decode("utf-8", "replace")
    try:
        body = json.loads(raw)
    except ValueError:
        body = raw
    return Response(status, body, dict(reply.headers))


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: "<redacted>" if k in REDACTED_KEYS else _redact(v)
                for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


def clock_library() -> Path:
    """Build the test clock library once (needs the Xcode command line tools)."""
    source = Path(__file__).with_name("testclock.c")
    tag = hashlib.sha256(source.read_bytes()).hexdigest()[:12]
    target = VENDOR / "testclock" / (tag + ".dylib")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".%d.tmp" % os.getpid())
        subprocess.run(["/usr/bin/clang", "-arch", "arm64", "-dynamiclib", "-O2",
                        "-o", str(partial), str(source)], check=True)
        partial.replace(target)
    return target
