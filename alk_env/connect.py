"""Two ways to connect an agent: a separate process that speaks JSON lines, or a function.

Both are callables `observation -> text`, which is what the kit's pull form expects.
"""

from __future__ import annotations

import json
import os
import selectors
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from environment import ANSWER_S, IDLE, MAX_CHARS, TASK_S

MAX_BYTES = 4 * MAX_CHARS + 1  # of one line; a longer one is cut and refused as too long
GOODBYE_S = 2


class AgentFailed(Exception):
    """The agent crashed, stayed silent or closed its output."""


def function_agent(function: Callable[[Mapping[str, Any]], Any]) -> Callable[[Mapping[str, Any]], str]:
    """For an agent you trust: it runs inside the environment's process. An answer that took too
    long fails, but a function that never returns cannot be stopped."""
    def policy(observation: Mapping[str, Any]) -> str:
        if observation["type"] == "end":
            return IDLE
        started = time.monotonic()
        try:
            answer = function(json.loads(json.dumps(observation)))  # a copy: nothing is shared
        except SystemExit:  # it would end the whole run, with the agent's exit status
            raise AgentFailed("the agent called exit") from None
        if time.monotonic() - started > ANSWER_S:
            raise AgentFailed("no answer in time")
        return answer if isinstance(answer, str) else json.dumps(answer)
    return policy


class ProcessAgent:
    """Starts `command` anew for every task, in an empty temporary folder.

    pass_env: names of environment variables the agent may see beside PATH, HOME and TMPDIR.
    files: name -> content, put into its folder first. Only our sample agents use this.
    """

    def __init__(self, command: Sequence[str], pass_env: Sequence[str] = (),
                 files: Mapping[str, str] | None = None,
                 answer_s: float = ANSWER_S, task_s: float = TASK_S) -> None:
        self._command, self._pass_env, self._files = list(command), pass_env, files or {}
        self._answer_s, self._task_s = answer_s, task_s
        self._process: subprocess.Popen | None = None
        self.stderr = ""

    def __call__(self, observation: Mapping[str, Any]) -> str:
        if observation["type"] == "end":
            return IDLE
        if observation["type"] == "task":
            self._start()
        deadline = min(time.monotonic() + self._answer_s, self._deadline)
        self._send(json.dumps(observation).encode() + b"\n", deadline)
        return self._line(deadline)

    def _start(self) -> None:
        self.stop()
        self._folder = Path(tempfile.mkdtemp(prefix="agent-"))
        self._errors = tempfile.TemporaryFile()
        home = self._folder / "work"
        home.mkdir()
        for name, content in self._files.items():
            (home / name).write_text(content, encoding="utf-8")
        env = {"PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin", "HOME": str(home),
               "TMPDIR": str(home), "PWD": str(home)}
        env |= {name: os.environ[name] for name in self._pass_env if name in os.environ}
        self._buffer, self._deadline = b"", time.monotonic() + self._task_s
        self._process = subprocess.Popen(
            self._command, cwd=home, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self._errors, start_new_session=True)
        os.set_blocking(self._process.stdin.fileno(), False)

    def _wait(self, stream: Any, event: int, deadline: float) -> None:
        with selectors.DefaultSelector() as ready:
            ready.register(stream, event)
            left = deadline - time.monotonic()  # data that never pauses does not extend it
            if left <= 0 or not ready.select(left):
                raise AgentFailed("no answer in time")

    def _send(self, data: bytes, deadline: float) -> None:
        pipe = self._process.stdin
        try:
            while data:
                self._wait(pipe, selectors.EVENT_WRITE, deadline)
                data = data[os.write(pipe.fileno(), data[:65536]):]
        except (BlockingIOError, InterruptedError):
            self._send(data, deadline)
        except OSError:
            raise AgentFailed("the agent has ended") from None

    def _line(self, deadline: float) -> str:
        """The next line. What goes beyond the limit is thrown away while it arrives."""
        pipe, searched = self._process.stdout, 0
        while (end := self._buffer.find(b"\n", searched)) < 0:
            self._buffer = self._buffer[:MAX_BYTES]
            searched = len(self._buffer)
            self._wait(pipe, selectors.EVENT_READ, deadline)
            if not (new := os.read(pipe.fileno(), 65536)):
                raise AgentFailed("the agent has ended")
            self._buffer += new
        line, self._buffer = self._buffer[:end], self._buffer[end + 1:]
        # Bytes that are no UTF-8 become broken Unicode, which the environment refuses.
        return line.decode("utf-8", "surrogateescape")

    def stop(self) -> None:
        """Say goodbye, then end the process and its group. A child that opened a session of its
        own is not found and lives on."""
        process, self._process = self._process, None
        if process is None:
            return
        try:
            os.write(process.stdin.fileno(), b'{"type": "end"}\n')
        except OSError:
            pass
        try:
            process.stdin.close()
            process.wait(GOODBYE_S)
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        process.wait()
        process.stdout.close()
        self._errors.seek(0)
        self.stderr = self._errors.read(MAX_CHARS).decode("utf-8", "replace")
        self._errors.close()
        shutil.rmtree(self._folder, ignore_errors=True)
