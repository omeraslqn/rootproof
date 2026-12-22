"""One place that knows the secret values and removes them from anything we emit.

Used at three choke points: responses entering the client, spans leaving the
process, and Python log records.
"""

import logging
import re

PLACEHOLDER = "[REDACTED]"

_known = set()
_pattern = None


def add_secrets(*values):
    """Register secret values. Empty values are ignored."""
    global _pattern
    _known.update(value for value in values if value)
    if _known:
        longest_first = sorted(_known, key=len, reverse=True)
        _pattern = re.compile("|".join(map(_any_encoding, longest_first)))
        _redact_logging()


def redact(value):
    """Return value with every known secret replaced, inside containers too."""
    if _pattern is None:
        return value
    if isinstance(value, str):
        return _pattern.sub(PLACEHOLDER, value)
    if isinstance(value, bytes):
        text = value.decode("utf-8", "surrogateescape")
        return redact(text).encode("utf-8", "surrogateescape")
    if isinstance(value, dict):
        return {redact(k): redact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(map(redact, value))
    return value


def _any_encoding(secret):
    """Match the secret with any of its characters URL- or JSON-escaped."""
    parts = []
    for char in secret:
        # %25 repeats when text is URL-encoded more than once.
        url = "".join(f"%(?:25)*(?i:{byte:02x})" for byte in char.encode())
        json_escape = rf"\\+u(?i:{ord(char):04x})"
        plain = re.escape(char) if char.isalnum() else r"\\*" + re.escape(char)
        parts.append(f"(?:{plain}|{url}|{json_escape})")
    return "".join(parts)


def _redact_logging():
    """The span exporter logs server error text, so log records need cleaning too."""
    make_record = logging.getLogRecordFactory()
    if getattr(make_record, "redacts_secrets", False):
        return

    def factory(*args, **kwargs):
        record = make_record(*args, **kwargs)
        record.msg, record.args = redact(record.getMessage()), ()
        if record.exc_info:
            record.exc_text = redact(logging.Formatter().formatException(record.exc_info))
        return record

    factory.redacts_secrets = True
    logging.setLogRecordFactory(factory)
