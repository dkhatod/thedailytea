"""A file pytest could not even import: the fact, its one-line reason, and the sentence.

A collection error is not a test result and not an empty selection. On 15 Dec the nightly
feed published `not_run: 6569`, `passed: 0` for a run where **18 modules refused to import**
and nothing executed at all: every count was arithmetically right and the page still read
like a selection nobody needed. The lake the feed exists to fill got zero rows, silently.

So the fact travels as data (`collection.error` events from `pytest_plugin`, deduped here),
the summary publishes it as `collection_errors`, and the runner prints
`NOT MEASURED: k collection error(s), first: <file>: <reason>` with exit 2.

Why a module: `summary.py` and `run_core.py` both need this, and neither may grow past its
recorded size budget — the same reason `registry.py` left `selftest.py`.
"""

from __future__ import annotations

import re
from typing import Any

from .evidence_scrub import _redact_secrets, _scrub_paths

#: A collection reason is one line: a traceback here would be 40 lines of noise in a summary.
_MESSAGE_MAX = 200


def _message(report: Any) -> str:
    """Why this file could not be collected, in one scrubbed line (never a traceback).

    The last non-empty line of the longrepr is the exception itself (`ModuleNotFoundError:
    No module named 'x'`, `ValidationError: ...`); pytest indents it with `E ` and the deepest
    line is the informative one, so no exception-name pattern is needed to find it.
    """
    text = getattr(report, "longreprtext", None)
    lines = [
        line.strip()[2:].strip() if line.strip().startswith("E ") else line.strip()
        for line in (text.splitlines() if isinstance(text, str) else [])
        if line.strip()
    ]
    message = lines[-1] if lines else "no reason given"
    return re.sub(r"\s+", " ", _redact_secrets(_scrub_paths(message)))[:_MESSAGE_MAX]


def payload(report: Any) -> dict[str, str]:
    """The event payload for one failed collect report (test-support: the plugin's hook)."""
    return {"nodeid": str(getattr(report, "nodeid", "")), "message": _message(report)}


def errors(events: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Every file that could not be imported, deduped, in first-seen order.

    Deduped by (nodeid, message): an xdist run loads the plugin in each worker **and** in the
    controller, and more than one process can report the same failed collect.
    """
    found: dict[tuple[str, str], dict[str, str]] = {}
    for event in events:
        if event.get("kind") != "collection.error":
            continue
        body = event.get("payload", {})
        nodeid, message = str(body.get("nodeid", "")), str(body.get("message", ""))
        found.setdefault((nodeid, message), {"file": nodeid, "message": message})
    return list(found.values())


def facts(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The published fact: how many, and the first one with its reason. `None` when clean."""
    failures = errors(events)
    if not failures:
        return None
    return {"count": len(failures), "first": failures[0]}


def not_measured_line(fact: dict[str, Any]) -> str:
    """The sentence a lane greps, and the reason the exit code is 2 rather than red or zero."""
    first = fact.get("first") or {}
    return (
        f"NOT MEASURED: {fact.get('count', 0)} collection error(s), first: "
        f"{first.get('file', '?')}: {first.get('message', 'no reason given')}"
    )
