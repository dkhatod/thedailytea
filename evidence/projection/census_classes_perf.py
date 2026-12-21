"""The census's hand adjudication for the perf, probe and lane-tooling rows of the
`different` class.

Split from `census_classes_different.py` when that file (recorded at 88/88) took the
`check-perf` and `probes/` entries; data, not an algorithm. `census_classes.CLASSES` merges
this map with the view, different and one-off rows.
"""

from __future__ import annotations

PERF_CLASSES: dict[str, tuple[str, str]] = {
    "harness/devx/lane_finish.py": (
        "different",
        "gate: lane finish order (worklog blocks, derived pins/map last, scoped checks)",
    ),
    "scripts/check_perf.py": ("different", "gate: perf pin vs snapshot; exit is the verdict"),
    "scripts/probes/compose_bench.py": (
        "different",
        "compose bench: median compose ms over a frozen pool on a throwaway DB",
    ),
    "scripts/probes/eval.py": ("different", "eval loop: scorecard, leaderboard, 10x ladder"),
    "scripts/vulture_ratchet.py": (
        "different",
        "gate: vulture @60 dead-code ratchet vs baseline; exit is the verdict",
    ),
    "scripts/probes/open_edition_probe.py": (
        "different",
        "browser probe: opens an edition in Chromium and writes performance samples",
    ),
}
