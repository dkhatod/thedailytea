"""`scripts/life_derive.py`: four event types, and the shape of a row none of them may invent.

Each test names the failure it prevents, because the failures here are one failure in different
clothes: a row that states a fact nobody observed. A `lane.claimed` reconstructed from a branch's
first commit, a green credited to two lanes that shared one branch, a merge given a lane by path
overlap -- each reads as a record and is a guess, so each is labelled `backfilled` and quarantined
from every total the page prints.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from life_derive import (  # noqa: E402  # pyrefly: ignore[missing-import]
    SCHEMA,
    claim_rows,
    green_rows,
    merge_rows,
    regress_rows,
)
from life_sources import (  # noqa: E402  # pyrefly: ignore[missing-import]
    TYPES,
    LifeError,
    append,
    cut,
    events_path,
    identity,
    read_claims,
    read_events,
)
from lifefix import event, moment  # noqa: E402  # pyrefly: ignore[missing-import]

# --- the shape of a row ------------------------------------------------------


def test_an_absent_field_is_null_and_named_never_invented() -> None:
    """A green with no sha says `null` and names it; it must not carry a plausible sha."""
    row = event("lane.green", moment(), lane="x", sha=None, base=None)

    assert row["sha"] is None
    assert "sha" in row["missing"]
    assert row["lane"] == "x"
    assert row["schema"] == SCHEMA


def test_a_row_type_outside_the_four_is_refused() -> None:
    """`run.finished` is FRAMEWORK's log, not this one: a fifth type is a silent fifth metric."""
    with pytest.raises(LifeError):
        event("run.finished", moment(), lane="x")


def test_identity_is_the_dedupe_key_for_each_type() -> None:
    """Append-only means two derivations of one event must not write two rows."""
    assert identity(event("lane.claimed", moment(), lane="a")) != identity(
        event("lane.claimed", moment(), lane="b")
    )
    assert identity(
        event("landing.merged", moment(), lane="a", merge_sha="abc", branch="lane/a")
    ) == identity(event("landing.merged", moment(), lane="a", merge_sha="abc", branch="lane/a"))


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
        *claim_rows(claims),
        *green_rows(claims, runs),
        *merge_rows(merges),
        *regress_rows(flips, merges),
    ]

    assert sorted({row["type"] for row in rows}) == sorted(TYPES)
    assert [row["commits"] for row in rows if row["type"] == "landing.merged"] == [2]


def test_a_merge_without_the_land_convention_is_backfilled_and_quarantined() -> None:
    """A lane inferred from a branch name is a guess about which lane that branch was."""
    inferred = merge_rows(
        [
            {
                "merge_sha": "5" * 8,
                "ts": moment().timestamp(),
                "subject": "Merge pull request #9 from o/lane/old-thing",
            }
        ]
    )[0]
    primary = merge_rows(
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
        merge_rows(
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

    rows = green_rows(claims, runs)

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

    rows = green_rows(claims, runs)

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

    assert green_rows(claims, runs) == []


def test_a_regression_names_the_one_landing_between_green_and_red() -> None:
    """Two candidate merges are not an attribution: `introduced_by` is null and says so."""
    green_at, one, two, red_at = (moment(ago_hours=h) for h in (10, 8, 6, 4))
    merges = [
        {"merge_sha": "a" * 8, "ts": one.timestamp(), "subject": "land(lane/x): one — 1 commit"},
        {"merge_sha": "b" * 8, "ts": two.timestamp(), "subject": "land(lane/y): two — 1 commit"},
    ]
    alone = regress_rows(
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
    ambiguous = regress_rows(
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


def test_the_events_path_survives_a_poisoned_evidence_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A cached `evidence/` namespace package must not hide the sibling `scripts/evidence.py`.

    `test_land_train_derived_docs` loads census.py with scripts/ off sys.path, leaving the repo's
    `evidence/` namespace in sys.modules on that worker; a bare `from evidence import …` then
    raised ImportError on the path every lane run reads.
    """
    spec = importlib.util.spec_from_loader("evidence", loader=None, is_package=True)
    assert spec is not None
    namespace = importlib.util.module_from_spec(spec)
    namespace.__path__ = [str(ROOT / "evidence")]
    monkeypatch.setitem(sys.modules, "evidence", namespace)
    monkeypatch.delitem(sys.modules, "scripts.evidence", raising=False)

    got = events_path(tmp_path)

    assert got == tmp_path / ".cache" / "tdt-visibility" / "events.jsonl"


def test_append_is_idempotent_and_never_rewrites(tmp_path: Path) -> None:
    """A second pass over the same sources writes nothing; the cut must not move on a rerun."""
    path = tmp_path / "events.jsonl"
    rows = [event("lane.claimed", moment(), lane="a", sha="1" * 8, paths=[], evidence="primary")]

    first = append(path, rows)
    before = cut(path)
    second = append(path, rows)
    after = cut(path)

    assert len(first) == 1 and second == []
    assert before == after and before["bytes"] > 0 and len(before["sha256"]) == 64


def test_the_cut_changes_when_a_new_event_lands(tmp_path: Path) -> None:
    """The printed cut is only a cut if a new row moves it."""
    path = tmp_path / "events.jsonl"
    append(path, [event("lane.claimed", moment(ago_hours=9), lane="a", sha="1" * 8)])
    before = cut(path)
    append(path, [event("lane.claimed", moment(), lane="b", sha="2" * 8)])

    assert cut(path)["sha256"] != before["sha256"]


def test_the_cut_of_a_missing_file_is_null_and_names_what_is_missing(tmp_path: Path) -> None:
    """No file is `null` plus `missing: ["events"]`, never a sha256 of nothing."""
    here = cut(tmp_path / "events.jsonl")

    assert here["sha256"] is None and here["bytes"] == 0 and here["missing"] == ["events"]


def test_a_malformed_line_is_skipped_and_the_rest_read(tmp_path: Path) -> None:
    """Half a line (a lane killed mid-append) must not make the page refuse to render."""
    path = tmp_path / "events.jsonl"
    path.write_text('{"type": "lane.claimed", "lane": "a"}\n{"broken\n')

    assert [row["lane"] for row in read_events(path)] == ["a"]


# --- the shape a ledger row must be ---------------------------------------------------------------
#
# `read_events` guards `isinstance(parsed, dict)` 250 lines away in the same file, and its sibling
# `read_claims` did not: one `null` in `<git-common-dir>/tea-lanes/` became a `None` in the list and
# an `AttributeError` out of `claim_rows` (LAW-QUEUE 48: valid / malformed syntax / malformed
# shape). The fix is the guard that already existed, one file away -- not a new one.


def test_a_claim_file_that_is_not_an_object_is_skipped_not_passed_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = tmp_path / "tea-lanes"
    ledger.mkdir()
    (ledger / "a.json").write_text("null")
    (ledger / "b.json").write_text("[]")
    (ledger / "c.json").write_text('{"lane": "ok", "paths": ["a.py"]}')
    monkeypatch.setenv("TDTOBS_LANES_DIR", str(ledger))

    claims = read_claims(tmp_path)

    assert [claim["lane"] for claim in claims] == ["ok"], "a null/[] row was read as a claim"


def test_a_null_claim_does_not_reach_the_deriver(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The consumer is `claim_rows`, so the guard is proved there and not on the module."""
    ledger = tmp_path / "tea-lanes"
    ledger.mkdir()
    (ledger / "a.json").write_text("null")
    monkeypatch.setenv("TDTOBS_LANES_DIR", str(ledger))

    assert claim_rows(read_claims(tmp_path)) == []


def test_an_absent_git_is_not_measured_and_not_a_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`proc.run` caught timeouts only, so a missing binary was a `FileNotFoundError` traceback.

    Every row on this page is read from git, so the honest answer with no git is `NOT MEASURED`,
    exit 2 -- the same vocabulary as "no events". A page of zeros would be a measurement of nothing.
    """
    import life

    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))

    code = life.main(["--no-append", "--events", str(tmp_path / "events.jsonl")])

    held = capsys.readouterr()
    assert code == 2, held.out + held.err
    assert "NOT MEASURED (no git)" in held.err
    assert "Traceback" not in held.err
