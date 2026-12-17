"""Price the `make tests` memory cap from the memory lake, or say why it is a guess.

Split from `scripts/tests_cmd.py` so its pinned line budget stays for the one-line summary and the
guarded launch; `scripts/cost.py` owns the recorded peaks.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cost  # pyrefly: ignore[missing-import] - scripts/ is not on pyrefly's path

__all__ = ["cap_line"]


def cap_line(files: Sequence[str], cap_mb: int, memory: Path | None = None) -> str:
    """Price the cap from the memory lake, or say it was guessed -- never silently either.

    `scripts/cost.py` owns what a file costs (`memory_history` is its reader), so this asks it
    rather than keeping a second table. A file with no recorded peak makes the whole cap a guess:
    the sum of the files that *were* measured is then a floor, not a price.
    """
    history = cost.memory_history(memory or cost.MEMORY)
    peaks = {name: history[name].peak_mb for name in files if name in history}
    unknown = [name for name in files if name not in history]
    if unknown:
        return (
            f"   cap {cap_mb} MB guessed: no recorded peak for {len(unknown)} of {len(files)}"
            f" file(s); make cost CMD='pytest {' '.join(files)}' ARGS='--cap {cap_mb}' prices it"
        )
    heaviest = max(peaks.values()) if peaks else 0
    where = f"heaviest recorded {heaviest} MB"
    if heaviest > cap_mb:
        return (
            f"   cap {cap_mb} MB would kill this run: {where}"
            " (raise MEM only once `make cost` says why)"
        )
    return f"   cap {cap_mb} MB holds this selection: {where}"
