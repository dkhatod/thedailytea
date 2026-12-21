"""The scrub's reading floor, apart from the sweep it measures.

`scrub.py` owns what a finding is; this module owns the one claim that is about the *reading* rather
than the tree: how many files the sweep looked at. Two jobs in one file put the sweep at 126 lines
against a budget of 118, so the split is the honest shape rather than a compressed comment.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

import env
import reader_floor

# The scenario corpus plants defects on purpose: a case whose fixture is clean tests nothing, so its
# directory (this gate's sample set), not a pattern, is what stays out of the scan.
PLANTED = ("harness/scenarios/",)


def refused(seen: Mapping[str, int], floors: Mapping[str, int], tree: Path) -> int | None:
    """The floor's answer for one sweep, or `None` when this checkout is not the measured one.

    `seen` is keyed by population (`tracked`, `read`): each is compared on its own, so an index
    read that lists nothing and an `is_file()` that refuses every path are two refusals, not one
    number that averages them.

    The floor belongs to THIS checkout: the rig copies `harness/bin` into a scratch repo, where
    the tree is the same path and the file count is 3. The project marker says which tree the
    constant was measured on (measured 15 Dec: a fixture read 3 files against a floor of 3110).
    """
    if env.ROOT.resolve() != tree or not (tree / "pyproject.toml").is_file():
        return None
    if problem := reader_floor.blind(
        "scrub sweep",
        seen,
        floors,
        "a tracked path spelled so `is_file()` refuses it, or an empty index read",
    ):
        print(problem, file=sys.stderr)
        return reader_floor.NOT_MEASURED
    return None
