"""`scripts/life.py`: four event types, a printed cut, and no number that was not measured.

Each test names the failure it prevents, because the failures here are all the same failure in
different clothes: a page that prints a plausible number for something it did not observe. A lead
time of `0.0 h` for a lane whose claim the ledger pruned, a change-failure rate of `0%` over
landings nobody ran afterwards, a p95 extrapolated from two rows, a backfilled merge counted in a
total. Every one of those reads as a fact and is not one.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import life  # noqa: E402  # pyrefly: ignore[missing-import]
import life_sources  # noqa: E402  # pyrefly: ignore[missing-import]

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]


def moment(days: float = 0, hours: float = 0, *, ago_hours: float = 0) -> datetime:
    """A UTC moment `ago_hours` before now, with an optional offset on top."""
    return datetime.now(UTC) - timedelta(hours=ago_hours) + timedelta(days=days, hours=hours)


def event(kind: str, ts: datetime, **fields: object) -> dict:
    """A row the way the deriver makes one, so a fixture cannot drift from the real shape."""
    return life.row(kind, ts, **fields)


# --- the shape of a row ------------------------------------------------------


def test_an_absent_field_is_null_and_named_never_invented() -> None:
    """A green with no sha says `null` and names it; it must not carry a plausible sha."""
    row = event("lane.green", moment(), lane="x", sha=None, base=None)

    assert row["sha"] is None
    assert "sha" in row["missing"]
    assert row["lane"] == "x"
    assert row["schema"] == life.SCHEMA


def test_a_row_type_outside_the_four_is_refused() -> None:
    """`run.finished` is FRAMEWORK's log, not this one: a fifth type is a silent fifth metric."""
    with pytest.raises(life.LifeError):
        event("run.finished", moment(), lane="x")


def test_identity_is_the_dedupe_key_for_each_type() -> None:
    """Append-only means two derivations of one event must not write two rows."""
    assert life.identity(event("lane.claimed", moment(), lane="a")) != life.identity(
        event("lane.claimed", moment(), lane="b")
    )
    assert life.identity(
        event("landing.merged", moment(), lane="a", merge_sha="abc", branch="lane/a")
    ) == life.identity(
        event("landing.merged", moment(), lane="a", merge_sha="abc", branch="lane/a")
    )


# --- the four derivations ----------------------------------------------------


def test_the_four_types_come_from_the_four_sources() -> None:
    """One pass over a ledger, a run list, a merge log and a flip yields exactly four types."""
    claims = [
        {
            "lane": "a",
            "started": "2026-12-14T10:00:00",
            "sha": "1" * 8,
            "branch": "lane/a",
            "paths": ["scripts/x.py"],
        }
    ]
    runs = [
        {
            "run_id": "r1",
            "branch": "lane/a",
            "started_at": moment(ago_hours=2),
            "stage": "verify-fast",
            "sha": "2" * 8,
            "green": True,
        }
    ]
    merges = [
        {
            "merge_sha": "3" * 8,
            "ts": (moment(ago_hours=1)).timestamp(),
            "subject": "land(lane/a): the thing — 2 commits, why it matters",
        }
    ]
    flips = [
        {
            "node": "t.py::test_x",
            "run": "r2",
            "ts": moment(ago_hours=0.5),
            "sha": "4" * 8,
            "branch": "lane/a",
            "prev_run": "r1",
            "prev_ts": 0.0,
        }
    ]

    rows = [
        *life.claim_rows(claims),
        *life.green_rows(claims, runs),
        *life.merge_rows(merges),
        *life.regress_rows(flips, merges),
    ]

    assert sorted({row["type"] for row in rows}) == sorted(life.TYPES)
    assert [row["commits"] for row in rows if row["type"] == "landing.merged"] == [2]


def test_a_merge_without_the_land_convention_is_backfilled_and_quarantined() -> None:
    """A lane inferred from a branch name is a guess about which lane that branch was."""
    inferred = life.merge_rows(
        [
            {
                "merge_sha": "5" * 8,
                "ts": moment().timestamp(),
                "subject": "Merge pull request #9 from o/lane/old-thing",
            }
        ]
    )[0]
    primary = life.merge_rows(
        [
            {
                "merge_sha": "6" * 8,
                "ts": moment().timestamp(),
                "subject": "land(lane/new-thing): the thing — 3 commits, why",
            }
        ]
    )[0]

    assert inferred["backfilled"] is True and inferred["evidence"] == "inferred"
    assert primary["backfilled"] is False and primary["evidence"] == "primary"


def test_a_merge_with_no_lane_at_all_is_dropped_not_assigned() -> None:
    """Assigning a merge to a lane by path overlap is how an instrument starts lying."""
    assert (
        life.merge_rows(
            [{"merge_sha": "7" * 8, "ts": moment().timestamp(), "subject": "Merge pull request #1"}]
        )
        == []
    )


def test_a_lane_green_is_the_first_passing_scoped_run_on_its_branch() -> None:
    """The first green is the answer; a later green would shorten lead time retroactively."""
    claims = [{"lane": "a", "started": "2026-12-14T10:00:00", "sha": "1" * 8, "branch": "lane/a"}]
    runs = [
        {
            "run_id": "late",
            "branch": "lane/a",
            "started_at": moment(ago_hours=1),
            "stage": "verify-fast",
            "sha": "3" * 8,
            "green": True,
        },
        {
            "run_id": "early",
            "branch": "lane/a",
            "started_at": moment(ago_hours=3),
            "stage": "verify-fast",
            "sha": "2" * 8,
            "green": True,
        },
    ]

    rows = life.green_rows(claims, runs)

    assert [row["run"] for row in rows] == ["early"]


def test_two_lanes_on_one_branch_do_not_both_own_the_run() -> None:
    """A shared branch means the run held whichever work it held: the green is inferred."""
    claims = [
        {"lane": "a", "started": "2026-12-14T10:00:00", "branch": "feat/shared"},
        {"lane": "b", "started": "2026-12-14T10:05:00", "branch": "feat/shared"},
    ]
    runs = [
        {
            "run_id": "r",
            "branch": "feat/shared",
            "started_at": moment(ago_hours=1),
            "stage": "verify-shard",
            "sha": "2" * 8,
            "green": True,
        }
    ]

    rows = life.green_rows(claims, runs)

    assert [row["evidence"] for row in rows] == ["inferred", "inferred"]
    assert all(row["backfilled"] for row in rows)


def test_a_run_on_another_branch_does_not_mint_a_lane_green() -> None:
    """A worktree's path says nothing, and neither does the lane that happened to be open."""
    claims = [{"lane": "a", "started": "2026-12-14T10:00:00", "branch": "lane/a"}]
    runs = [
        {
            "run_id": "r",
            "branch": "lane/b",
            "started_at": moment(ago_hours=1),
            "stage": "verify-fast",
            "sha": "2" * 8,
            "green": True,
        }
    ]

    assert life.green_rows(claims, runs) == []


def test_a_regression_names_the_one_landing_between_green_and_red() -> None:
    """Two candidate merges are not an attribution: `introduced_by` is null and says so."""
    green_at, one, two, red_at = (moment(ago_hours=h) for h in (10, 8, 6, 4))
    merges = [
        {"merge_sha": "a" * 8, "ts": one.timestamp(), "subject": "land(lane/x): one — 1 commit"},
        {"merge_sha": "b" * 8, "ts": two.timestamp(), "subject": "land(lane/y): two — 1 commit"},
    ]
    alone = life.regress_rows(
        [
            {
                "node": "t::x",
                "ts": red_at,
                "sha": "c" * 8,
                "branch": "lane/x",
                "prev_ts": one.timestamp(),
            }
        ],
        merges,
    )
    ambiguous = life.regress_rows(
        [
            {
                "node": "t::y",
                "ts": red_at,
                "sha": "d" * 8,
                "branch": "lane/x",
                "prev_ts": green_at.timestamp(),
            }
        ],
        merges,
    )

    assert alone[0]["introduced_by"] == "b" * 8 and alone[0]["lane"] == "x"
    assert ambiguous[0]["introduced_by"] is None
    assert "introduced_by" in ambiguous[0]["missing"]


# --- the file ----------------------------------------------------------------


def test_append_is_idempotent_and_never_rewrites(tmp_path: Path) -> None:
    """A second pass over the same sources writes nothing; the cut must not move on a rerun."""
    path = tmp_path / "events.jsonl"
    rows = [event("lane.claimed", moment(), lane="a", sha="1" * 8, paths=[], evidence="primary")]

    first = life.append(path, rows)
    before = life.cut(path)
    second = life.append(path, rows)
    after = life.cut(path)

    assert len(first) == 1 and second == []
    assert before == after and before["bytes"] > 0 and len(before["sha256"]) == 64


def test_the_cut_changes_when_a_new_event_lands(tmp_path: Path) -> None:
    """The printed cut is only a cut if a new row moves it."""
    path = tmp_path / "events.jsonl"
    life.append(path, [event("lane.claimed", moment(ago_hours=9), lane="a", sha="1" * 8)])
    before = life.cut(path)
    life.append(path, [event("lane.claimed", moment(), lane="b", sha="2" * 8)])

    assert life.cut(path)["sha256"] != before["sha256"]


def test_the_cut_of_a_missing_file_is_null_and_names_what_is_missing(tmp_path: Path) -> None:
    """No file is `null` plus `missing: ["events"]`, never a sha256 of nothing."""
    here = life.cut(tmp_path / "events.jsonl")

    assert here["sha256"] is None and here["bytes"] == 0 and here["missing"] == ["events"]


def test_a_malformed_line_is_skipped_and_the_rest_read(tmp_path: Path) -> None:
    """Half a line (a lane killed mid-append) must not make the page refuse to render."""
    path = tmp_path / "events.jsonl"
    path.write_text('{"type": "lane.claimed", "lane": "a"}\n{"broken\n')

    assert [row["lane"] for row in life.read_events(path)] == ["a"]


# --- the page: the three numbers that may never be invented -----------------


def page_for(rows: list[dict], *, covered: list[dict] | None = None, tmp_path: Path) -> list[str]:
    """Render the real page over hand-made rows, with the context a live pass would supply."""
    path = tmp_path / "events.jsonl"
    life.append(path, rows)
    context = {
        "claims": 1,
        "merges": len(covered or []),
        "runs": 0,
        "flips": 0,
        "first_reds": 0,
        "unattributed_merges": 0,
        "covered": covered or [],
        "wip": [],
        "classes": {"a": "code"},
    }
    return life.page(life.read_events(path), context, path)[0]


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


# --- the lake seam, against a real duckdb -----------------------------------


def lake_with(tmp_path: Path, observations: list[tuple[str, int, str, str]]) -> Path:
    """A lake at the path `VISIBILITY_HOME` resolves to, holding one node's outcomes."""
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "visibility.duckdb"
    conn = duckdb.connect(str(path))
    conn.execute(
        "CREATE TABLE runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP, stage VARCHAR,"
        " exit_code INTEGER, verdict VARCHAR, passed INTEGER, failed INTEGER, skipped INTEGER,"
        " xfail INTEGER, host VARCHAR)"
    )
    conn.execute(
        "CREATE TABLE git_snapshots (run_id VARCHAR PRIMARY KEY, sha VARCHAR,"
        " branch VARCHAR, dirty BOOLEAN, subject VARCHAR, committed_at TIMESTAMP)"
    )
    conn.execute(
        "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
        " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR)"
    )
    base = datetime(2026, 12, 14, 0, 0, tzinfo=UTC)
    for index, (node, hour, outcome, sha) in enumerate(observations):
        run_id = f"r{index}"
        failed = 1 if outcome == "failed" else 0
        conn.execute(
            "INSERT INTO runs VALUES (?, ?, 'verify-fast', 0, ?, ?, ?, 0, 0, 'h')",
            [run_id, base + timedelta(hours=hour), outcome, 1 - failed, failed],
        )
        conn.execute(
            "INSERT INTO git_snapshots VALUES (?, ?, 'lane/a', false, 's', ?)",
            [run_id, sha * 8, base + timedelta(hours=hour)],
        )
        conn.execute(
            "INSERT INTO test_results VALUES (?, ?, 't.py', 1, ?, NULL, NULL)",
            [run_id, node, outcome],
        )
    conn.close()
    return path


def test_the_lake_seam_finds_a_flip_and_refuses_a_first_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`passed` then `failed` is a regression; a node never seen green is a first red.

    The seam is `VISIBILITY_HOME`, the override the observer itself honours, so this test
    exercises the real SQL (`read_flips`) and never the real lake.
    """
    lake_with(
        tmp_path,
        [
            ("t.py::test_flip", 1, "passed", "a"),
            ("t.py::test_flip", 2, "failed", "b"),
            ("t.py::test_never_green", 2, "failed", "b"),
        ],
    )
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))

    flips, firsts = life.read_flips()

    assert [flip["node"] for flip in flips] == ["t.py::test_flip"]
    assert [first["node"] for first in firsts] == ["t.py::test_never_green"]


def test_a_gate_run_that_failed_is_not_a_lane_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lane's green is a run that passed; a red run at the same branch is not one."""
    lake_with(tmp_path, [("t.py::test_x", 1, "failed", "a")])
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))

    runs = life.read_runs()

    assert [run["green"] for run in runs] == [False]


# --- coverage that survives `git gc` ----------------------------------------
#
# The failure this block prevents is the one that outlived every other rule here: a rate built on
# a sha no ref reaches. `merge-base --is-ancestor` still answers for such an object, so it covers
# every landing under it, and the next `git gc` deletes the object and the coverage both. A rate
# that disappears is worse than NOT MEASURED, because someone quotes it in between.


def git_in(tree: Path, *args: str) -> str:
    """One git call in a fixture repo: real objects, so reachability is measured, not mocked."""
    return str(
        proc_run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=tree,
            env={"PATH": os.environ.get("PATH", ""), "HOME": str(tree)},
            timeout=60,
        ).stdout
    )


def repo_with(tmp_path: Path, count: int) -> tuple[Path, list[str]]:
    """A real repository of `count` linear commits, and their shas in order."""
    tree = tmp_path / "repo"
    tree.mkdir()
    git_in(tree, "init", "-q")
    shas = []
    for index in range(count):
        (tree / "f.txt").write_text(str(index), encoding="utf-8")
        git_in(tree, "add", "f.txt")
        git_in(tree, "commit", "-q", "-m", f"c{index}")
        shas.append(git_in(tree, "rev-parse", "HEAD").strip())
    return tree, shas


def test_reachability_separates_a_live_sha_from_a_deleted_one(tmp_path: Path) -> None:
    """Three states, because a wrong sha and a collected object are different failures."""
    tree, (live, dropped) = repo_with(tmp_path, 2)
    git_in(tree, "reset", "-q", "--hard", live)

    fate = life_sources.reachability(tree, [live, dropped, "f" * 40])

    assert fate[live] == "reachable"
    assert fate[dropped] == "unreachable"  # still in the object database: ancestry answers for it
    assert fate["f" * 40] == "absent"  # what the same sha becomes after `git gc`


def test_a_gate_run_at_the_landing_is_gate_and_a_later_run_is_lake(tmp_path: Path) -> None:
    """The two rules, named apart: a run *at* the merge sha is stronger than a run above it."""
    tree, (first, second) = repo_with(tmp_path, 2)
    at = datetime(2026, 12, 14, 0, 0, tzinfo=UTC)
    merges = [
        {"merge_sha": first, "ts": at.timestamp(), "subject": "land(lane/a): one — 1 commit"},
        {"merge_sha": second, "ts": at.timestamp(), "subject": "land(lane/b): two — 1 commit"},
    ]
    later = [{"sha": second, "started_at": at + timedelta(hours=1)}]

    graded = life.cover(merges, later, {second: "reachable"}, tree)

    assert [item["covered_by"] for item in graded] == ["lake", "gate"]


@pytest.mark.parametrize("fate", ["unreachable", "absent"])
def test_a_run_the_next_gc_deletes_covers_nothing(tmp_path: Path, fate: str) -> None:
    """Coverage that names a disappearing object is not coverage; the landing stays unknown."""
    tree, (first, second) = repo_with(tmp_path, 2)
    at = datetime(2026, 12, 14, 0, 0, tzinfo=UTC)
    merges = [
        {"merge_sha": first, "ts": at.timestamp(), "subject": "land(lane/a): one — 1 commit"},
        {"merge_sha": second, "ts": at.timestamp(), "subject": "land(lane/b): two — 1 commit"},
    ]
    later = [{"sha": second, "started_at": at + timedelta(hours=1)}]

    graded = life.cover(merges, later, {second: fate}, tree)

    assert [item["covered"] for item in graded] == [False, False]
    assert [item["covered_by"] for item in graded] == [None, None]
    assert [item["vanished"] for item in graded] == [True, True]


def test_a_covered_landing_whose_run_was_red_is_counted_not_hidden(tmp_path: Path) -> None:
    """`0 regressions / N covered` over red runs reads as a healthy tree; count it instead."""
    covered = [
        {
            "merge_sha": "9" * 8,
            "ts": moment(ago_hours=5).timestamp(),
            "subject": "land(lane/a): x — 1 commit",
            "covered": True,
            "covered_by": "gate",
            "covered_green": False,
        }
    ]
    row = event("landing.merged", moment(ago_hours=5), lane="a", merge_sha="9" * 8, branch="lane/a")

    text = "\n".join(page_for([row], covered=covered, tmp_path=tmp_path))

    assert "observed red 1" in text
