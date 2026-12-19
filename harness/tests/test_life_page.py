"""`scripts/life.py`'s page: three numbers that may never be invented.

The failure this file exists for is a page that prints a plausible number for something it did not
observe: a lead time of `0.0 h` for a lane whose claim the ledger pruned, a change-failure rate of
`0%` over landings nobody ran afterwards, a p95 extrapolated from two rows, a backfilled merge
counted in a total. Every one of those reads as a fact and is not one.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from lifefix import event, moment, page_for  # noqa: E402  # pyrefly: ignore[missing-import]

# --- the page: the three numbers that may never be invented -----------------


def test_a_lifecycle_with_no_green_prints_not_measured_never_zero(tmp_path: Path) -> None:
    """The rule the whole file exists for: unknown is not fast."""
    text = "\n".join(
        page_for(
            [
                event("lane.claimed", moment(ago_hours=9), lane="a", sha="1" * 8, paths=["x.py"]),
                event(
                    "landing.merged",
                    moment(ago_hours=1),
                    lane="a",
                    merge_sha="2" * 8,
                    branch="lane/a",
                ),
            ],
            tmp_path=tmp_path,
        )
    )

    line = next(item for item in text.splitlines() if item.startswith("Lead time"))
    assert "NOT MEASURED" in line and "no green 1" in line and "n 0" in line
    assert "0.00 h" not in text


def test_a_measured_lead_time_prints_the_exclusion_count_beside_it(tmp_path: Path) -> None:
    """`n 1 … excluded: 1` is the number; a p50 alone hides which lanes it speaks for."""
    text = "\n".join(
        page_for(
            [
                event("lane.claimed", moment(ago_hours=9), lane="a", sha="1" * 8, paths=["x.py"]),
                event("lane.green", moment(ago_hours=8), lane="a", sha="2" * 8),
                event(
                    "landing.merged",
                    moment(ago_hours=5),
                    lane="a",
                    merge_sha="3" * 8,
                    branch="lane/a",
                ),
                event("lane.claimed", moment(ago_hours=9), lane="b", sha="4" * 8, paths=["y.py"]),
                event(
                    "landing.merged",
                    moment(ago_hours=5),
                    lane="b",
                    merge_sha="5" * 8,
                    branch="lane/b",
                ),
            ],
            tmp_path=tmp_path,
        )
    )

    assert "n 1" in text and "4.00 h" in text
    assert "excluded: 1 (no green 1)" in text


def test_p95_is_not_extrapolated_from_three_rows(tmp_path: Path) -> None:
    """A p95 over 3 lanes is arithmetic pretending to be a distribution."""
    rows = []
    for index in range(3):
        rows.extend(
            [
                event(
                    "lane.claimed",
                    moment(ago_hours=9 + index),
                    lane=f"l{index}",
                    sha="1" * 8,
                    paths=["x.py"],
                ),
                event("lane.green", moment(ago_hours=8 + index), lane=f"l{index}", sha="2" * 8),
                event(
                    "landing.merged",
                    moment(ago_hours=5 + index),
                    lane=f"l{index}",
                    merge_sha=f"{index}" * 8,
                    branch=f"lane/l{index}",
                ),
            ]
        )

    text = "\n".join(page_for(rows, tmp_path=tmp_path))

    assert "n 3" in text and "n<5, not reported" in text


def test_a_backfilled_row_never_enters_a_total(tmp_path: Path) -> None:
    """The claims register's rule: an inferred row is kept, labelled, and excluded."""
    text = "\n".join(
        page_for(
            [
                event("lane.claimed", moment(ago_hours=9), lane="a", sha="1" * 8, paths=["x.py"]),
                event("lane.green", moment(ago_hours=8), lane="a", sha="2" * 8),
                event(
                    "landing.merged",
                    moment(ago_hours=5),
                    lane="a",
                    merge_sha="3" * 8,
                    branch="lane/a",
                    evidence="inferred",
                ),
            ],
            tmp_path=tmp_path,
        )
    )

    assert "quarantined (backfilled) 1" in text
    assert "NOT MEASURED" in text


def test_change_failure_is_not_measured_when_no_run_covered_a_landing(tmp_path: Path) -> None:
    """0 regressions over landings nobody ran afterwards is not `0%`."""
    merges = [
        {
            "merge_sha": "9" * 8,
            "ts": moment(ago_hours=5).timestamp(),
            "subject": "land(lane/a): x — 1 commit",
            "covered": False,
            "covered_by": None,
            "vanished": True,
        }
    ]
    text = "\n".join(
        page_for(
            [
                event(
                    "landing.merged",
                    moment(ago_hours=5),
                    lane="a",
                    merge_sha="9" * 8,
                    branch="lane/a",
                ),
            ],
            covered=merges,
            tmp_path=tmp_path,
        )
    )

    assert "Change-failure: NOT MEASURED" in text
    assert "0 of 1 attributed landings" in text
    assert "covered_by_gate 0 · covered_by_lake 0 · unknown 1" in text
    assert "0%" not in text
    # The one thing the page must say out loud: the coverage existed and git would delete it.
    assert "coverage only from a sha no ref reaches" in text


def test_change_failure_counts_only_covered_landings(tmp_path: Path) -> None:
    """One covered landing with one regression is `100%`, and the landing count is printed."""
    merges = [
        {
            "merge_sha": "9" * 8,
            "ts": moment(ago_hours=5).timestamp(),
            "subject": "land(lane/a): x — 1 commit",
            "covered": True,
            "covered_by": "gate",
        }
    ]
    text = "\n".join(
        page_for(
            [
                event(
                    "landing.merged",
                    moment(ago_hours=5),
                    lane="a",
                    merge_sha="9" * 8,
                    branch="lane/a",
                ),
                event(
                    "test.regressed",
                    moment(ago_hours=1),
                    lane="a",
                    node="t.py::test_x",
                    sha="c" * 8,
                    introduced_by="9" * 8,
                ),
            ],
            covered=merges,
            tmp_path=tmp_path,
        )
    )

    assert "1 regressions / 1 covered landings = 100%" in text
    assert "covered_by_gate 1 · covered_by_lake 0 · unknown 0" in text
    assert "t.py::test_x" in text


def test_a_partial_lifecycle_names_the_missing_event(tmp_path: Path) -> None:
    """The partial lifecycle is the finding: it says which event is absent, by name."""
    text = "\n".join(
        page_for(
            [
                event("lane.claimed", moment(ago_hours=9), lane="a", sha="1" * 8, paths=["x.py"]),
            ],
            tmp_path=tmp_path,
        )
    )

    assert "1 of 1 lane(s) have a missing end" in text
    assert "missing: lane.green,landing.merged" in text
