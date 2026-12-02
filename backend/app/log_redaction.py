"""Redaction of credential-shaped content in log messages."""

from __future__ import annotations

import re

REDACTED = "[REDACTED]"

# Bearer tokens and `name=value` / `name: value` credential pairs. Deliberate
# small pattern set: this masks the common accidents, not arbitrary content.
_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._\-]+")
_CRED_RE = re.compile(
    r"(?i)\b(password|passwd|token|secret|authorization|api_key)\b(\s*[:=]\s*)(\S+)"
)


def redact(message: str) -> str:
    """Mask credential-shaped substrings in a log line."""
    message = _URL_RE.sub(REDACTED, message)
    message = _BEARER_RE.sub(f"Bearer {REDACTED}", message)
    message = _CRED_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", message)
    return message
