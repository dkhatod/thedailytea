"""One home for the string that says how much of a population an instrument measured.

`denominator(measured, eligible)` is the only place that formats a rate in this tree (ADR 0195).
Four answers, and the two cheap-looking ones are the ones that lie:

- **above the floor** — ``12/15 (80.0 %)``: the fraction and the rate on one line, so a reader never
  sees a rate whose population was left off.
- **below the floor** — ``12/15 — UNKNOWN (below 0.80)``: a rate over a population this instrument
  mostly did not measure is not a measurement, and printing it as one is how ``2/7`` was read as
  speaking for 273 files.
- **nothing eligible** — ``0/0 — UNKNOWN (nothing eligible)``: never ``0 %`` and never ``100 %``.
  An empty store means *nothing was tried*, and a zero means *zero was observed*.
- **measured > eligible** — ``16/15 — CONTRADICTION``: an instrument that counts more items than
  the population holds must not look fine, because the only remaining explanation is a broken count.

What it cannot see, said plainly: whether ``eligible`` is the *whole* population. A caller that
knows its eligible set is a lower bound passes ``reason=`` and gets ``UNKNOWN`` above the floor too,
because an incomplete population is a stronger defect than a low one. Two callers also cannot count
their population at all; they pass ``None, None`` and get ``? / ?`` with the reason, which is the
honest shape the ADR names instead of a round denominator chosen for how it reads.
"""

from __future__ import annotations

#: The share of its population an instrument must have measured before its rate is printed as a rate.
#: 0.80 because below it the rate moves more than the floor it is compared against: at 4/5 one more
#: item changes the answer by 20 points, and no lane's claim survives that.
FLOOR = 0.80


def denominator(
    measured: int | None,
    eligible: int | None,
    floor: float = FLOOR,
    reason: str | None = None,
) -> str:
    """``measured/eligible`` with a verdict that never overstates what was measured."""
    if (measured is None) != (eligible is None):
        raise ValueError(
            "denominator: measured and eligible are both unknown or both known, never one of each"
        )
    if measured is None or eligible is None:
        return f"? / ? — UNKNOWN ({reason or 'the eligible set is unknown'})"
    if reason:
        return f"{measured}/{eligible} — UNKNOWN ({reason})"
    if measured > eligible:
        return f"{measured}/{eligible} — CONTRADICTION"
    if eligible == 0:
        return "0/0 — UNKNOWN (nothing eligible)"
    rate = measured / eligible
    if rate < floor:
        return f"{measured}/{eligible} — UNKNOWN (below {floor:.2f})"
    return f"{measured}/{eligible} ({rate * 100:.1f} %)"
