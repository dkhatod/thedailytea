"""Admission before a big decode: does this machine have the headroom the row's `peak_mb` states?

`core/models/tools.json` states what one forward costs resident — `birefnet-portrait`
`peak_mb: 12000` (measured 13.6 GB RSS), `isnet-anime` `peak_mb: 2600`. Until this module that
number was documentation: `choice()` compared it against the ceiling, and the machine found out
by being OOM-killed. PhotoPrism admits every decode inside a decode memory budget and ArchiveBox
stops adding extraction load when memory stalls (instant-assets-scout §1/§2); this is the same
rule for our one large model, enforced against the machine's **available** memory.

A refusal is a deferral, never a fact about the picture: the caller leaves the cut-out owed and
records the reason (`picture_owed_state.record_deferred`), so the next attempt asks again. When
the machine's memory cannot be read at all, the admission admits — refusing every matte on a
platform whose memory probe is missing would trade an OOM risk for a dead feature, and the row's
own count/seconds budgets still bound the run.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Headroom kept above the row's stated peak: allocator overhead and the rest of the worker.
HEADROOM_MARGIN_MB = 1024


@dataclass(frozen=True)
class Admission:
    """One admission question's answer, with the numbers that made it."""

    admitted: bool
    needed_mb: int
    available_mb: float | None
    #: `{kind, code, params}` when refused; `None` when admitted.
    reason: dict[str, object] | None = None


def available_mb() -> float | None:
    """The machine's available memory in MB, or `None` when it cannot be read."""
    try:
        import psutil

        return float(psutil.virtual_memory().available) / (1024 * 1024)
    except Exception:
        return None


def admit_peak(
    peak_mb: int,
    *,
    available: float | None = None,
    margin_mb: int = HEADROOM_MARGIN_MB,
) -> Admission:
    """Whether this machine may spend a row whose `peak_mb` is `peak_mb`.

    The stated budget is enforced, not just echoed: `available + margin >= peak_mb` is the
    admission, where `available` is the machine's free memory (psutil `available`, or the caller's
    deterministic value for a test). `available=None` reads the machine once.
    """
    need = max(0, int(peak_mb))
    free = available_mb() if available is None else float(available)
    if free is None:
        return Admission(admitted=True, needed_mb=need, available_mb=None)
    if free + max(0, int(margin_mb)) >= need:
        return Admission(admitted=True, needed_mb=need, available_mb=round(free, 1))
    reason: dict[str, object] = {
        "kind": "picture",
        "code": "memory_headroom",
        "params": {
            "peak_mb": need,
            "available_mb": round(free, 1),
            "margin_mb": int(margin_mb),
        },
    }
    return Admission(admitted=False, needed_mb=need, available_mb=round(free, 1), reason=reason)


__all__ = ["HEADROOM_MARGIN_MB", "Admission", "admit_peak", "available_mb"]
