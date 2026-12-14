"""The record a friction report becomes: where this clone's inbox is, and what it may say.

Two questions with one owner each. ``inbox_dir`` asks git about ``env.ROOT`` and
never about the caller's checkout, so a report cannot be redirected into another
repository. ``shaped`` and ``redact`` decide what a stored record may contain: a
readable shape, and no credential value or home directory user name. Validation,
redaction and storage are separate modules so each can be proved on its own
before anything lands on disk.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import env

# The shape a readable report has; the one sentence an error may say.
SHAPE = "obstacle → cost → smallest fix"

_REDACTED = "[redacted]"
_REDACTIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"(?i)\b([A-Z0-9_]*(?:SECRET|TOKEN|PASSWORD|CREDENTIAL)[A-Z0-9_]*)\s*=\s*\S+"),
        rf"\1={_REDACTED}",
    ),
    (re.compile(r"(?i)/(?:users|home)/[^/\s]+"), "~"),
)


def _git(*args: str) -> str | None:
    """One line of git's answer about ``env.ROOT``, or None.

    The caller's ``GIT_DIR``, ``GIT_COMMON_DIR`` and ``GIT_WORK_TREE`` are stripped,
    so they cannot point the question at a different repository.
    """
    if not env.ROOT.is_absolute():
        return None
    git_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE"}
    }
    try:
        result = subprocess.run(
            ["git", "-C", str(env.ROOT), *args], capture_output=True, text=True, env=git_env
        )
    except (OSError, ValueError):
        return None
    answer = result.stdout.strip()
    if result.returncode != 0 or not answer or "\n" in answer:
        return None
    return answer


def inbox_dir() -> Path | None:
    """The shared private store for ``env.ROOT``'s clone, or None to fail closed."""
    common = _git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / "tea-friction" if common else None


def branch() -> str:
    """The clone's branch, or the detached commit, so a report says where it was hit."""
    for args in (("symbolic-ref", "--short", "-q", "HEAD"), ("rev-parse", "--short", "HEAD")):
        name = _git(*args)
        if name:
            return name
    return "unknown"


def shaped(summary: str) -> bool:
    """At least one ``→`` with words on both sides; never a bare token or an opaque line."""
    parts = [part.strip() for part in summary.split("→")]
    return len(parts) >= 2 and all(parts) and "\x00" not in summary


def redact(summary: str) -> str:
    """Strip a credential value and a home directory's user name before storage."""
    for pattern, replacement in _REDACTIONS:
        summary = pattern.sub(replacement, summary)
    return summary
