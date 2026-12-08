"""What a failed job records: one code, and the structured reason when its error has one.

`jobs.last_error` is a code, not a sentence (docs/job-failure-observability-design.md): a
reader of a failed job learns *what class* of failure it was, and a message with content in
it would be a leak waiting for a log line. So a service that knows why it refused states
the code on its error, and `jobs.result` keeps the reason in the shape every reason takes
(`{kind, code, params}`, never prose).

One home for both, because the compose job is no longer the only job whose failures say
what they are: the legacy engine names `edition_page_limit`, and the curated engine names
`curated-failed` with the stage it failed at.
"""

from __future__ import annotations

from collections.abc import Mapping

#: What a job records when its error names nothing more specific.
COMPOSE_FAILED = "compose_failed"


def failure_code(error: Exception) -> str:
    """The code a failed job records: the error's own, or the compose default."""
    code = getattr(error, "code", None)
    return code if isinstance(code, str) and code else COMPOSE_FAILED


def failure_result(error: Exception) -> dict[str, object] | None:
    """The structured reason a failed job keeps, or `None` when the error states none."""
    reason = getattr(error, "reason", None)
    if not isinstance(reason, Mapping):
        return None
    return {"reason": dict(reason)}
