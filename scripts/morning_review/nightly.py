"""What the 05:30 job did, in one sentence the morning page prints.

The nightly composes twice when it can: once so a plan exists, then it measures the pictures
that plan prints, then composes again so the judge can see pixels. When any step declines, the
paper still arrives — the page must say which pass it is and why, in the reader's words, rather
than showing a clean-looking paper with no word about what did not run.

This module decides nothing: it reads the status the job wrote and states it. A run that states
nothing prints nothing, so an older page keeps its own silence rather than inventing a success.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

#: What the sentence calls the paper when the measuring pass did not run.
PASSAGE_WORDS = "first pass"


def _field(status: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    """One part of the status, or an empty part when the job did not state it."""
    part = status.get(name)
    return part if isinstance(part, Mapping) else {}


def line(status: Mapping[str, Any] | None) -> str:
    """The nightly's own sentence for this page: what ran, what it spent, what it could not do."""
    if not status:
        return ""
    parts: list[str] = []
    database = _field(status, "database")
    if database.get("attempts", 0) > 1 and database.get("answered"):
        parts.append(
            f"The database answered after {database['attempts']} attempts "
            f"({_seconds(database.get('waited_seconds'))})."
        )
    elif database and not database.get("answered", True):
        parts.append(
            "The database did not answer, so this paper is composed from the days already exported."
        )
    measure = _field(status, "measure")
    if measure.get("ok"):
        parts.append(
            f"The nightly measured {measure.get('pictures', 0)} printed picture(s) in "
            f"{measure.get('requests', 0)} request(s) ({_seconds(measure.get('seconds'))}), then "
            "composed the paper again, so the judge speaks about pixels."
        )
    elif measure:
        parts.append(
            "The nightly could not measure the printed pictures "
            f"({_why(measure)}), so this page is the {PASSAGE_WORDS}: the judge says "
            "`unmeasured` where it cannot see."
        )
    composed = _field(status, "compose").get("passes")
    if composed:
        parts.append(f"{composed} compose(s).")
    stale = measure.get("stale")
    if isinstance(stale, Mapping):
        parts.append(_stale_line(stale))
    return " ".join(parts)


def _stale_line(reason: Mapping[str, Any]) -> str:
    """The drift this build hid: a day measured under an earlier shape, in the reader's words."""
    params = reason.get("params")
    stated = params if isinstance(params, Mapping) else {}
    day = str(stated.get("day") or "a day")
    found = str(stated.get("overlay_digest") or "an earlier shape")
    wanted = str(stated.get("code_digest") or "this shape")
    return (
        f"The measured corpus is stale: {day} was measured under {found}, this build measures "
        f"under {wanted}, so its pictures print `unmeasured`."
    )


def _seconds(value: object) -> str:
    """A duration as a reader reads it: one decimal place, seconds."""
    number = float(value) if isinstance(value, (int, float)) else 0.0
    return f"{number:.1f} s"


def _why(measure: Mapping[str, Any]) -> str:
    """Why the measure declined, in one clause; an unstated reason is stated as unstated."""
    error = str(measure.get("error") or "").strip()
    return error or "no reason stated"


__all__ = ["line"]
