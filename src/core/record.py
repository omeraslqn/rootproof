"""JSON conversion and the append-only run record."""

from __future__ import annotations

import json
import os
import types
import typing
from collections.abc import Mapping
from dataclasses import MISSING, fields, is_dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


def to_json(value: Any) -> Any:
    """Turn core objects into plain JSON values."""
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_json(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Mapping):
        return {str(to_json(k)): to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"not recordable: {type(value).__name__}")


def from_json(kind: Any, data: Any) -> Any:
    """Build a core object from JSON, for example a Proposal from a model.

    Strict: unknown or missing fields and wrong types raise ValueError.
    """
    if kind is Any:
        return data
    origin, args = typing.get_origin(kind), typing.get_args(kind)
    if origin in (typing.Union, types.UnionType):  # only "X | None" is used
        inner = next(a for a in args if a is not type(None))
        return None if data is None else from_json(inner, data)
    if origin is tuple:
        if not isinstance(data, (list, tuple)):
            raise ValueError("expected a list")
        return tuple(from_json(args[0], item) for item in data)
    if origin is Mapping:
        if not isinstance(data, Mapping):
            raise ValueError("expected an object")
        return {from_json(args[0], k): from_json(args[1], v) for k, v in data.items()}
    if is_dataclass(kind):
        if not isinstance(data, Mapping):
            raise ValueError(f"expected an object for {kind.__name__}")
        known = {f.name: f for f in fields(kind)}
        if unknown := set(data) - set(known):
            raise ValueError(f"unknown fields for {kind.__name__}: {sorted(unknown)}")
        required = {
            n for n, f in known.items() if f.default is MISSING and f.default_factory is MISSING
        }
        if missing := required - set(data):
            raise ValueError(f"missing fields for {kind.__name__}: {sorted(missing)}")
        hints = typing.get_type_hints(kind)
        return kind(**{k: from_json(hints[k], v) for k, v in data.items()})
    if isinstance(kind, type) and issubclass(kind, Enum):
        return kind(data)
    if type(data) is not kind:
        raise ValueError(f"expected {kind.__name__}, got {type(data).__name__}")
    return data


class RunRecord:
    """One JSONL file per run. Each line has seq, ts (UTC), type and data.

    The file must not exist yet, lines are only appended, and each line is
    flushed to disk before `append` returns, so a crashed run stays readable.
    Never pass secrets to `append`.
    """

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(path, "x", encoding="utf-8")
        self._seq = 0

    def append(self, type: str, data: Any) -> int:
        line = json.dumps(
            {
                "seq": self._seq,
                "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "type": type,
                "data": to_json(data),
            },
            allow_nan=False,
        )
        self._file.write(line + "\n")
        self._file.flush()
        os.fsync(self._file.fileno())
        self._seq += 1
        return self._seq - 1

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> RunRecord:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def read_record(path: Path) -> list[dict[str, Any]]:
    """Read a record; reject missing or reordered lines.

    Lines cut off at the end cannot be noticed here: a finished run must end
    with an "end" event, and readers must check for it.
    """
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if [e["seq"] for e in events] != list(range(len(events))):
        raise ValueError("run record has missing or reordered lines")
    return events
