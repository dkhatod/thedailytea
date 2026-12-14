"""What one process must hold to run a selection, and whether a cap kills it.

`scripts/cost.py` prices a selection in seconds and, out of the same memory-lake rows, in
megabytes. The seconds are the cheap half of "can I run this?"; the peak is the half that
kills, and it is the half a lane used to have to work out by hand. This module is that
answer, split out so it has one responsibility and one owner:

- **The unit is a process, not a selection.** `scripts/memguard.sh` kills when the largest
  single process of the tree passes the cap, so the number to compare against a cap is what
  *one* process holds -- never the sum of per-file peaks, which no process ever holds.

- **A batch is not a peak.** Files run one after another in one worker keep their
  interpreter, engine and fixtures, so the peaks accumulate: a process holding n files peaks
  between its largest file and `sum - (n-1) x baseline` (`scripts/mem_profile.py --limits`
  calibrates the baseline and states the two runs that measured it). `-n W` divides that
  bound over W worker shares, marked `estimated` because an even split is an assumption.

- **`?` for unknown, never 0.** A file with no memory-lake row is unmeasured, and a row whose
  peak is 0 measured nothing at all (the guard samples RSS every 0.5 s, so a child shorter
  than one sample reads 0). Either way the report says so, and a cap verdict over a set that
  contains one is `unknown`: the unpriced file can be the one that dies.

Four verdicts, because the records do not always settle it: **fits** when the calibrated
bound is under the cap, **would be killed** when a single recorded file alone is over it,
**may be killed** in the band between, and **unknown** while any file has no recorded peak.
Nothing here gates or refuses a run; the measurement still happens.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import mem_profile as mp  # pyrefly: ignore[missing-import] - scripts/ is not on pyrefly's path

# One interpreter plus the app import, owned where it was measured (`mem_profile.LIMITS`).
BASELINE_MB = mp.BASELINE_MB


@dataclass(frozen=True)
class Demand:
    """What the largest single process must hold for this selection, and what is not known."""

    floor_mb: int  # a recorded file's own peak: any process running it reaches at least this
    ceiling_mb: int  # the calibrated composed bound, per worker when xdist asks for several
    sum_mb: int  # the rows added up: the bound when no file shares a process with another
    measured: int  # files with a peak above the guard's sample
    total: int  # files named by the selection, measured or not
    workers: int  # 1 unless the command asks xdist for an explicit N
    when: str  # the stamp(s) the peaks were measured at

    @property
    def unmeasured(self) -> int:
        return self.total - self.measured

    @property
    def per_worker(self) -> str:
        return (
            "" if self.workers == 1 else f" per worker (estimated, -n {self.workers} split evenly)"
        )


def when(stamps: list[str]) -> str:
    """When the peaks were measured: the one stamp, or the oldest..newest, or `?`."""
    known = sorted(stamp for stamp in stamps if stamp)
    if not known:
        return "?"
    return known[0] if known[0] == known[-1] else f"{known[0]}..{known[-1]}"


def workers(extras: list[str]) -> int:
    """The xdist worker count the command asks for, or 1: the number the guard compares against.

    `-n auto` is deliberately 1: the split is then unknown, and dividing by a guess would turn
    "I cannot say" into a number. Not dividing is the conservative direction (the bound stays
    the whole selection's), and the floor is unaffected either way.
    """
    for flag, value in zip(extras[::2], extras[1::2], strict=False):
        if flag in ("-n", "--numprocesses"):
            try:
                return max(1, int(value))
            except ValueError:
                return 1
    return 1


def demand_of(rows: list[tuple[int, str]], extras: list[str], total: int) -> Demand:
    """The demand on one process, from the recorded peaks only.

    `rows` is (peak_mb, measured_at) per file that has a memory-lake row; `total` counts every
    file the selection names, so an unmeasured one cannot vanish from the arithmetic.
    """
    peaks = [peak for peak, _ in rows if peak > 0]
    stamps = [stamp for peak, stamp in rows if peak > 0]
    count = workers(extras)
    if not peaks:
        return Demand(0, 0, 0, 0, total, count, "?")
    largest = max(peaks)
    # Integer division rounds the per-worker share up, the safe direction for a bound.
    if count == 1:
        composed = sum(peaks) - (len(peaks) - 1) * BASELINE_MB
    else:
        composed = -(-(sum(peaks) - len(peaks) * BASELINE_MB) // count) + BASELINE_MB
    return Demand(
        floor_mb=largest,
        ceiling_mb=max(largest, composed),  # a process cannot peak below its largest file
        sum_mb=sum(peaks),
        measured=len(peaks),
        total=total,
        workers=count,
        when=when(stamps),
    )


def peak_lines(demand: Demand, memory: Path) -> list[str]:
    """The peak, where it came from, and -- never silently -- which files have none."""
    if not demand.measured:
        return [
            "peak: ? (unmeasured) -- no memory-lake row with a peak for any file above, so this "
            "is unknown, not cheap; `scripts/mem_profile.py --globs '<globs>'` measures one "
            f"(memory lake {memory})"
        ]
    out = []
    if demand.total == 1:
        out.append(f"peak: {demand.floor_mb} MB (measured {demand.when}) -- one file, one process")
    elif demand.measured == 1:
        # No second row to compose with: the only honest batch statement is this file's own peak.
        out.append(
            f"peak: {demand.floor_mb} MB (measured {demand.when}) -- the only measured file of "
            f"{demand.total}: a process holding it reaches at least this"
        )
    else:
        arrangement = (
            f"a worker runs its share of these {demand.measured} file(s) one after another"
            if demand.workers > 1
            else f"these {demand.measured} file(s) run one after another in one worker"
        )
        out.append(
            f"peak: at least {demand.floor_mb} MB (the largest single file, measured "
            f"{demand.when}), at most {demand.ceiling_mb} MB{demand.per_worker} if {arrangement}: "
            f"the peaks accumulate instead of overlapping -- {_composed(demand)} "
            f"(`scripts/mem_profile.py --limits`)"
        )
    if demand.unmeasured:
        out.append(
            f"peak: ? (unmeasured) for {demand.unmeasured} of {demand.total} file(s) -- no "
            "recorded peak, so the bound above is not a ceiling: an unpriced file can be the one "
            "that kills"
        )
    return out


def _composed(demand: Demand) -> str:
    """The arithmetic behind the ceiling, in the words that match the numbers on the line."""
    if demand.workers == 1:
        return f"sum {demand.sum_mb} MB less {demand.measured - 1} x {BASELINE_MB} MB interpreter"
    return (
        f"sum {demand.sum_mb} MB less {demand.measured} x {BASELINE_MB} MB interpreter, "
        f"divided over {demand.workers} workers, one interpreter each"
    )


def cap_line(demand: Demand, cap: int | None) -> str:
    """The question behind the estimate: does this die under the cap I am about to use?"""
    if cap is None:
        return (
            "cap: not asked -- pass ARGS='--cap <MB>' (the number in `memguard.sh <MB>`) and this "
            "line becomes a verdict for this selection"
        )
    if demand.unmeasured:
        return (
            f"cap: unknown at {cap} MB (no recorded peak for {demand.unmeasured} of "
            f"{demand.total} file(s): an unpriced file can be the one that kills)"
        )
    if demand.ceiling_mb <= cap:
        return f"cap: fits at {cap} MB (the bound is {demand.ceiling_mb} MB{demand.per_worker})"
    if demand.floor_mb > cap:
        return (
            f"cap: would be killed at {cap} MB (a single recorded file alone peaks "
            f"{demand.floor_mb} MB)"
        )
    return (
        f"cap: may be killed at {cap} MB (the largest recorded file alone peaks "
        f"{demand.floor_mb} MB, the bound is {demand.ceiling_mb} MB{demand.per_worker})"
    )
