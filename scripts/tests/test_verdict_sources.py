"""The readers: what each gate said, read from its own words and its own schema.

Split from `test_verdict.py` (the rules) because a reader and a rule fail differently: a rule
is wrong when it lets an absence count as a pass, a reader is wrong when it misreads a gate's
sentence. Each reader is fed the tool's real output -- captured from this tree -- and the lake
one is fed the observer's real schema, because a join that drops rows reads as "nothing was
red".
"""

from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

import duckdb
import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

# `verdict` first, and `harness/bin` only after it. `harness/` carries no `__init__.py`, so it
# is a namespace package -- and a namespace portion loses to a *real* module found later on the
# path, which is exactly what `harness/bin/harness.py` is. Adding that directory first makes
# `from harness.core import proc` fail with "`harness` is not a package", three imports away
# from the cause. Importing `verdict` settles `harness` while `harness/bin` is still absent.
import verdict  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_sources as sources  # noqa: E402  # pyrefly: ignore[missing-import]

sys.path.append(str(SCRIPTS.parent / "harness" / "bin"))
from tdt_test_visibility import lake  # noqa: E402  # pyrefly: ignore[missing-import]

NOW = datetime.datetime(2026, 12, 14, 3, 0, 0)

# --- reading each gate's own words ----------------------------------------------------
#
# A parser that misreads a gate is how a red tree reads as clean, so each reader is fed
# the tool's real output above. The trap in every one of them is the same: a zero that
# means "clean" and a zero that means "nothing was checked" look identical unless the
# reader says which it saw.

STATIC_OUT = """static_delta vs origin/main

ruff: 1 introduced, 12 pre-existing, 0 fixed
  INTRODUCED:
    scripts/probe.py|F401
format: 0 introduced, 3 pre-existing, 0 fixed
pyrefly: 0 introduced, 2 pre-existing, 1 fixed
sizes: 0 introduced, 2 pre-existing, 0 fixed

static_delta: FAIL - this tree introduces 1 static failure(s)
"""


def test_static_delta_names_what_it_introduced_from_its_own_output() -> None:
    """The one line that blocks: `path|CODE` under INTRODUCED, read as a red by name."""
    read = sources.read_static(STATIC_OUT, 1)

    assert [red.name for red in read.introduced] == ["scripts/probe.py"]
    assert read.introduced[0].gate == "ruff F401"
    assert read.preexisting == 19  # 12 + 3 + 2 + 2: attributed, never absorbed
    assert read.explained


STATIC_WITH_EXIT_NOTE = """static_delta vs HEAD

ruff: 0 introduced, 1 pre-existing, 0 fixed (ruff check exit 1, base ruff check exit 1)
format: 1 introduced, 6 pre-existing, 0 fixed (ruff format exit 1, base ruff format exit 1)
  INTRODUCED:
    scripts/probe.py

static_delta: FAIL - this tree introduces 1 static failure(s)
"""


def test_the_tool_exit_note_beside_a_count_does_not_blind_the_reader() -> None:
    """`static_delta` names the tool's exit code on every header; the counts must still parse.

    This reader required the header to end at `fixed`, so one more true sentence on that line
    would have made every check read as zero -- the gate's own bug class, in its consumer
    (14 Dec).
    """
    read = sources.read_static(STATIC_WITH_EXIT_NOTE, 1)

    assert read.preexisting == 7  # 1 + 6, still attributed with the note present
    assert [red.name for red in read.introduced] == ["scripts/probe.py"]
    assert read.explained


#: A header with a clause that is not the exit note: the note is tolerated in parentheses today,
#: and any other second sentence on that line read as no header at all — every count zero.
STATIC_TRAILING_CLAUSE = """static_delta vs HEAD

ruff: 1 introduced, 12 pre-existing, 0 fixed (ruff check exit 1) -- diffed since 1084f1ea
  INTRODUCED:
    scripts/probe.py|F401

static_delta: FAIL - this tree introduces 1 static failure(s)
"""


def test_a_trailing_clause_after_the_exit_note_does_not_blind_the_reader() -> None:
    """`static_delta` prints counts first and prose after; the counts are the field read."""
    read = sources.read_static(STATIC_TRAILING_CLAUSE, 1)

    assert read.preexisting == 12
    assert [red.name for red in read.introduced] == ["scripts/probe.py"]
    assert read.explained


def test_a_static_delta_that_could_not_run_is_unexplained_not_clean() -> None:
    """Exit 2 is "cannot check out the base": no evidence, so nothing may read it as green."""
    read = sources.read_static("static_delta: cannot check out nope: fatal: invalid reference\n", 2)

    assert not read.explained
    assert read.introduced == ()


SIZES_VACUOUS = "size: green (vacuous: nothing changed, so nothing was checked)\n"
SIZES_OUTSIDE = (
    "size: 2 changed file(s) are outside every scope, so they were not measured:"
    " harness/core/ids.py, harness/core/proc.py\n"
    "size: 2 changed file(s) checked, 0 over budget, 0 over ceiling\n"
)
SIZES_OVER = """size: scripts/probe.py: 704 lines, budget 700
size: scripts/explain_gates.py: 715 lines, over ceiling 700 (recorded debt)
size: 2 changed file(s) checked, 1 over budget, 1 over ceiling
"""


def test_a_vacuous_size_run_is_flagged_vacuous() -> None:
    """ "nothing changed" is a green that measured nothing, and the reader must know."""
    assert sources.read_sizes(SIZES_VACUOUS, 0).vacuous


def test_a_changed_file_outside_every_scope_is_named_from_the_size_output() -> None:
    """The other way to be told "green" while a file went unmeasured."""
    read = sources.read_sizes(SIZES_OUTSIDE, 1)

    assert [found.one for found in read.outside] == ["harness/core/ids.py", "harness/core/proc.py"]
    assert not read.vacuous
    assert read.explained


def test_an_over_budget_file_is_a_breach_and_a_recorded_ceiling_is_debt() -> None:
    """Growth blocks; a ceiling written down as its budget is debt, and the two differ."""
    read = sources.read_sizes(SIZES_OVER, 1)

    assert [red.name for red in read.introduced] == ["scripts/probe.py"]
    assert [found.one for found in read.debt] == [
        "scripts/explain_gates.py: 715 lines, over ceiling 700 (recorded debt)"
    ]
    assert read.explained


#: The same two lines with one more true thing on them: `--base` appends `, was N at REF` to a
#: breach, and a gate is free to append its baseline to a debt row. A line format belongs to the
#: tool that prints it, so a reader that anchors at the line's end goes blind the day it gains a
#: column — the state this pair was measured in (0 introduced beside the tool exiting 1).
SIZES_GROWN = """size: scripts/probe.py: 704 lines, budget 700, was 690 at origin/main
size: scripts/explain_gates.py: 715 lines, over ceiling 700 (recorded debt) -- baseline 12 Dec
size: 2 changed file(s) checked, 1 over budget, 1 over ceiling
"""


def test_a_new_clause_on_a_size_line_does_not_blind_the_reader() -> None:
    """The fields are the path and the count; the rest of the line belongs to the gate."""
    read = sources.read_sizes(SIZES_GROWN, 1)

    assert [red.name for red in read.introduced] == ["scripts/probe.py"]
    assert [found.one for found in read.debt] == [
        "scripts/explain_gates.py: 715 lines, over ceiling 700 (recorded debt)"
    ]
    assert read.explained


def test_a_size_run_body_this_reader_cannot_parse_is_unexplained() -> None:
    """Exit 1 with nothing named is a shape nobody has seen: unknown beats optimistic."""
    read = sources.read_sizes("size: something new happened\n", 1)

    assert not read.explained


# --- the tally, at test-name level, from names alone ----------------------------------

ROW_RED = sources.TestRow(
    "backend/tests/test_feed.py::test_compose", "backend/tests/test_feed.py", "failed"
)
ROW_OK = sources.TestRow(
    "backend/tests/test_feed.py::test_ok", "backend/tests/test_feed.py", "passed"
)
ROW_ALARM = sources.TestRow(
    "backend/tests/test_slow.py::test_render",
    "backend/tests/test_slow.py",
    "failed",
    "TimeoutError: backend/tests/test_slow.py::test_render timed out after 60s",
)


def test_a_red_the_base_did_not_have_is_introduced() -> None:
    """NEW RED by name: the one line that blocks a merge, carrying its own name."""
    read = sources.read_tally((ROW_RED, ROW_OK), ())

    assert [red.name for red in read.introduced] == ["backend/tests/test_feed.py::test_compose"]


def test_a_red_the_base_had_is_named_at_base_and_not_introduced() -> None:
    """STILL RED by name: the inherited set, attributed to the base and not blocking."""
    read = sources.read_tally((ROW_RED,), (ROW_RED,))

    assert read.introduced == ()
    assert [red.name for red in read.at_base] == ["backend/tests/test_feed.py::test_compose"]


def test_a_red_with_no_base_run_is_unattributed_not_introduced() -> None:
    """ "Ours" needs a base to compare with: without one, the honest word is unattributed."""
    read = sources.read_tally((ROW_RED,), None)

    assert read.introduced == ()
    assert read.at_base == ()
    assert [red.name for red in read.unattributed] == ["backend/tests/test_feed.py::test_compose"]


def test_a_timeout_under_load_is_unmeasured_not_a_new_red() -> None:
    """The per-test alarm is the machine's, not the change's: named, never a new red."""
    read = sources.read_tally((ROW_ALARM,), ())

    assert read.introduced == ()
    assert [found.one for found in read.unmeasured] == ["backend/tests/test_slow.py::test_render"]


def test_a_red_the_base_had_and_this_tree_fixed_is_reported_fixed() -> None:
    """FIXED by name, so "we cleared five and added one" is measurable."""
    read = sources.read_tally((), (ROW_RED,))

    assert [found.one for found in read.fixed] == ["backend/tests/test_feed.py::test_compose"]


# --- the lake, read as SQL over its own schema ----------------------------------------
#
# The query is the part most likely to be wrong in a way no exception reports: a join
# that drops rows reads as "nothing was red". These tests run the real SQL against an
# in-memory lake built from the observer's own schema.

import datetime  # noqa: E402

sys.path.insert(0, str(SCRIPTS.parent / "harness" / "bin"))

NOW = datetime.datetime(2026, 12, 14, 3, 0, 0)


def a_lake(
    rows: list[tuple[str, str, str, str, bool]], file: str = "backend/tests/test_probe.py"
) -> duckdb.DuckDBPyConnection:
    """One run per `(run_id, stage, verdict, sha, dirty)`, with the schema the lake owns."""
    conn = duckdb.connect(":memory:")
    lake.ensure_schema(conn)
    for index, (run_id, stage, verdict_name, sha, dirty) in enumerate(rows):
        conn.execute(
            "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [
                run_id,
                NOW,
                NOW,
                stage,
                0 if verdict_name == "green" else 1,
                verdict_name,
                1,
                0,
                0,
                0,
                "h",
            ],
        )
        conn.execute(
            "INSERT INTO git_snapshots VALUES (?,?,?,?,?,?)",
            [run_id, sha, "lane/x", dirty, "subject", NOW],
        )
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code,"
            " signature, total_ms) VALUES (?,?,?,?,?,?,?,?)",
            [
                run_id,
                f"{file}::test_{index}",
                file,
                1,
                "failed" if verdict_name == "red" else "passed",
                None,
                "",
                1,
            ],
        )
    return conn


def a_test_row(run_id: str, nodeid: str, outcome: str) -> tuple[str, str, str, str]:
    return (run_id, nodeid, "backend/tests/test_probe.py", outcome)


def test_the_lake_counts_the_test_files_a_suite_run_covered() -> None:
    """Coverage is what makes a partial run visible: 1 file of 213 is not the suite."""
    conn = a_lake([("r1", "verify-fast", "green", "aaaa", False)])

    read = sources.read_lake(conn, "aaaa", "bbbb", files=("backend/tests/test_probe.py",))

    assert read.covered == 1
    assert [run.run_id for run in read.runs] == ["r1"]
    assert not read.has_base


def test_the_newest_run_at_a_sha_decides_a_tests_outcome() -> None:
    """A red the later run fixed is not red: the newest outcome wins, as the lake says."""
    conn = a_lake([("r1", "verify-fast", "red", "aaaa", False)])
    later = NOW + datetime.timedelta(minutes=1)  # the second run, one minute after the first
    conn.execute(
        "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ["r2", later, later, "verify-fast", 0, "green", 1, 0, 0, 0, "h"],
    )
    conn.execute(
        "INSERT INTO git_snapshots VALUES (?,?,?,?,?,?)", ["r2", "aaaa", "lane/x", False, "s", NOW]
    )
    conn.execute(
        "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code,"
        " signature, total_ms) VALUES (?,?,?,?,?,?,?,?)",
        [
            "r2",
            "backend/tests/test_probe.py::test_0",
            "backend/tests/test_probe.py",
            1,
            "passed",
            None,
            "",
            1,
        ],
    )

    read = sources.read_lake(conn, "aaaa", "bbbb", files=("backend/tests/test_probe.py",))

    assert [[row.outcome for row in run.rows] for run in read.runs] == [
        ["passed"],
        ["failed"],
    ], "one entry per run, each carrying only its own rows, newest run first"


def test_a_run_the_observer_called_unknown_is_not_evidence() -> None:
    """Observer verdict "unknown" is "the observation cannot be trusted", not a pass."""
    conn = a_lake([("r1", "verify-fast", "unknown", "aaaa", False)])

    read = sources.read_lake(conn, "aaaa", "bbbb", files=("backend/tests/test_probe.py",))

    assert read.runs == ()
    assert [one for one in read.other if one.startswith("verify-fast")]


def test_a_run_at_this_sha_in_another_stage_is_named_not_counted() -> None:
    """A two-test smoke run is evidence of something, never of the suite."""
    conn = a_lake([("r1", "fe-smoke", "green", "aaaa", False)], file="src/lib/x.test.ts")

    read = sources.read_lake(conn, "aaaa", "bbbb", files=("backend/tests/test_probe.py",))

    assert read.runs == ()
    assert read.covered == 0
    assert read.other == ("fe-smoke/green",)


def test_a_dirty_run_is_read_and_marked_dirty() -> None:
    """A run over an uncommitted tree is still evidence; the reader must know it was."""
    conn = a_lake([("r1", "verify-fast", "green", "aaaa", True)])

    read = sources.read_lake(conn, "aaaa", "bbbb", files=("backend/tests/test_probe.py",))

    assert [run.dirty for run in read.runs] == [True]
    assert read.runs[0].overlay is None, "this lake recorded no content: unknown, not clean"


# --- the exit code, which CI and a shell only ever see --------------------------------


def test_unknown_never_exits_zero() -> None:
    """A caller that checks only "did it exit 0" must never read UNKNOWN as a pass."""
    assert verdict.exit_code("SAFE") == 0
    assert verdict.exit_code("NOT SAFE") == 1
    assert verdict.exit_code("UNKNOWN") == 2


# --- an input that is itself unreliable says so, in the basis -------------------------

STATIC_LEAKED = """static_delta vs HEAD

pyrefly: 0 introduced, 8 pre-existing, 14 fixed
  fixed:
    ../../../../../../private/var/folders/x/T/static-delta-base-abc/scripts/a.py|bad-return
    ../../../../../../private/var/folders/x/T/static-delta-base-abc/scripts/b.py|bad-return

static_delta: PASS — every remaining failure predates this base
"""


def test_base_signatures_that_escaped_the_worktree_are_counted() -> None:
    """A base signature relativised into `../../../..` matches nothing, so it is not a fix.

    Measured on this host: `static_delta` checks its base ref out under `tempfile.mkdtemp()`
    and reports base signatures as `../../../../..private/var/...`, so an unchanged tree can
    report fourteen "fixed" failures it never had. Counting them lets the verdict disclose
    an attribution it cannot vouch for instead of quietly inflating its own numbers.
    """
    read = sources.read_static(STATIC_LEAKED, 0)

    assert read.leaked == 2
    assert read.fixed == 14


def test_a_clean_read_reports_no_leak() -> None:
    """The detector must not fire on a base whose paths are relative, or it says nothing."""
    assert sources.read_static(STATIC_OUT, 1).leaked == 0


def test_an_unchanged_tree_that_fixed_something_is_disclosed() -> None:
    """An unchanged tree cannot have fixed a failure: that is the base side aliasing.

    Measured in a clean worktree (nothing changed against its own HEAD): `static_delta`
    reported `0 introduced, 15 pre-existing, 14 fixed`, because the base worktree has no
    virtualenv for pyrefly and its base signatures are spelled differently. The verdict
    cannot vouch for `fixed` or `introduced` when that happens, so it says so -- and it is
    disclosed rather than fatal, because the direction of the error is over-blame: a base
    signature that matches nothing can add to `introduced`, never subtract from it.
    """
    aliased = sources.StaticRead(preexisting=15, fixed=14)

    note = verdict.static_aliasing(aliased, changed=())

    assert note is not None
    assert "14" in note.one
    assert note.command.startswith("uv run python scripts/static_delta.py")
    assert verdict.static_aliasing(aliased, changed=("scripts/probe_ruff.py",)) is None


def test_coverage_is_asked_of_the_test_files_that_reach_the_change() -> None:
    """The denominator is the change's own tests, so a scoped run can be SAFE honestly.

    The fast gate names 609 test files; requiring a run to cover all of them makes SAFE
    unreachable on a machine that cannot run the whole gate in one process (measured: 5222
    MB > a 4096 MB cap). So the bar is the tests that reach this change, and the suite-wide
    numbers are printed beside it -- a declared scope, never an unstated one.
    """
    files = ("scripts/tests/test_verdict.py", "scripts/tests/test_check_sizes.py")

    assert verdict.tests_that_reach(("scripts/verdict.py",), files) == (
        "scripts/tests/test_verdict.py",
    )


def test_a_changed_non_python_file_names_no_test() -> None:
    """`Makefile` is not a module: it must not pull a test file in by substring accident."""
    files = ("scripts/tests/test_verdict.py",)

    assert verdict.tests_that_reach(("Makefile", "docs/testing-visibility.md"), files) == ()


def test_an_outcome_the_reader_does_not_know_is_red_not_green() -> None:
    """A collection error is a red: an unknown word in the lake must never read as a pass.

    pytest writes `error` for a file that cannot even import, and the observer records
    whatever word its runner produced. A reader that only counted `failed` would report a
    tree whose new test module does not import as having nothing wrong with it.
    """
    read = sources.read_tally(
        (sources.TestRow("backend/tests/test_x.py::test_1", "backend/tests/test_x.py", "error"),),
        (),
    )

    assert [red.name for red in read.introduced] == ["backend/tests/test_x.py::test_1"]


def test_a_skipped_or_passed_row_is_not_a_red() -> None:
    """The other half of that rule: the outcomes that are not failures stay not failures."""
    rows = (
        sources.TestRow("a::t", "a", "passed"),
        sources.TestRow("a::u", "a", "skipped"),
        sources.TestRow("a::v", "a", "xfail"),
    )

    assert sources.read_tally(rows, ()).introduced == ()


def test_a_red_carries_the_premise_the_test_stated() -> None:
    """A red's detail is the test's own premise, not the lake's signature hash.

    `signature` is a normalised fingerprint: useful for grouping, useless to a reader. The
    premise -- the first line of the test's docstring, where a test already states what it
    assumed -- is verify_tally's own reading, reused rather than re-derived.
    """
    row = sources.TestRow(
        "scripts/tests/test_verdict.py::test_unknown_never_reads_as_safe",
        "scripts/tests/test_verdict.py",
        "failed",
        "ceba53d68fc41836",
    )

    (red,) = sources.read_tally((row,), ()).introduced

    assert red.detail.startswith("The one property a reader skims for")


# --- escalation: the declared list of paths the gate refuses to judge -----------------
#
# "Changing one of these means the evidence gate cannot answer; run verify-fast." The list is
# data, so the two ways it can lie are tested here: a prefix that matches too much, and a file
# that is missing (which must raise, never escalate nothing).


def an_escalations(tmp_path: Path, families: list[dict[str, object]]) -> Path:
    document = tmp_path / "escalation_paths.json"
    document.write_text(json.dumps({"_about": "declared", "families": families}), encoding="utf-8")
    return document


def test_an_escalation_matches_its_prefix_and_never_a_shared_stem(tmp_path: Path) -> None:
    """`backend/app/worker.py` escalates that file, not `backend/app/worker_helpers.py`."""
    document = an_escalations(
        tmp_path,
        [
            {
                "name": "concurrency",
                "paths": ["backend/app/worker.py", "backend/app/jobs/"],
                "reason": "a race is not a module's evidence",
            }
        ],
    )

    exact = sources.read_escalations(document, ["backend/app/worker.py", "backend/app/fetch/x.py"])
    shared_stem = sources.read_escalations(document, ["backend/app/worker_helpers.py"])
    directory = sources.read_escalations(document, ["backend/app/jobs/run.py"])

    assert [(one.path, one.family) for one in exact] == [("backend/app/worker.py", "concurrency")]
    assert exact[0].reason == "a race is not a module's evidence", "the file's words, not ours"
    assert shared_stem == (), "a file entry is a path, never a prefix"
    assert [one.path for one in directory] == ["backend/app/jobs/run.py"]


def test_an_unreadable_escalation_list_raises_rather_than_escalating_nothing(
    tmp_path: Path,
) -> None:
    """Absence of the list is not "nothing escalates": that would read as a pass."""
    with pytest.raises(sources.EscalationError):
        sources.read_escalations(tmp_path / "absent.json", ["backend/app/worker.py"])


# --- the lake's own spelling of a path, shared with the claim kit ---------------------


def test_a_vitest_path_counts_as_executed_without_the_frontend_prefix() -> None:
    """The lake stores `src/lib/paper/sources.test.ts`; the tree has `frontend/src/...`."""
    tested = {"src/lib/paper/sources.test.ts", "backend/tests/test_probe.py"}

    assert sources.executed("frontend/src/lib/paper/sources.test.ts", tested)
    assert sources.executed("backend/tests/test_probe.py", tested)
    assert not sources.executed("frontend/src/lib/paper/other.test.ts", tested), (
        "a suffix rule must not match a sibling file with a different name"
    )


def test_the_lake_reads_a_run_at_every_qualifying_sha() -> None:
    """A run at a sha that differs from HEAD only outside the change is still this tree."""
    conn = a_lake(
        [
            ("r1", "verify-fast", "green", "aaaa", False),
            ("r2", "verify-fast", "green", "cccc", False),
        ]
    )

    read = sources.read_lake(conn, ("aaaa", "cccc"), "bbbb", files=("backend/tests/test_probe.py",))

    assert read.covered == 1
    assert {run.run_id for run in read.runs} == {"r1", "r2"}, "both candidate shas are read"
    assert not read.has_base


def test_a_receipt_is_named_as_something_that_ran_and_never_as_suite_evidence() -> None:
    """A guarded run (`make tests`) is evidence that something ran; it has no per-test rows.

    The structural half is the reason this can be trusted: `read_lake` keeps runs that covered a
    file the fast gate names, and a receipt has no rows to cover anything with. Reverting
    `read_lake(..., receipts=...)` names it in `other` instead -- which the last assert catches.
    """
    conn = a_lake([("receipt-1", sources.RECEIPT_STAGE, sources.RECEIPT_STAGE, "aaaa", False)])
    # a_lake writes one test_results row per run; delete it, because a receipt has none by design.
    conn.execute("DELETE FROM test_results WHERE run_id = 'receipt-1'")
    conn.execute("UPDATE runs SET exit_code = 5 WHERE run_id = 'receipt-1'")
    conn.execute(
        "INSERT INTO env_snapshots (run_id, parameters, extra) VALUES (?,?,?)",
        [
            "receipt-1",
            "{}",
            json.dumps(
                {
                    "cmd": "uv run python scripts/pytest_counts.py harness/tests/test_gate.py -q",
                    "seconds": 41,
                    "peak_mb": 604,
                }
            ),
        ],
    )

    read = sources.read_lake(conn, "aaaa", "bbbb", files=("backend/tests/test_probe.py",))

    assert read.runs == (), "a receipt may never be read as a suite run"
    assert read.covered == 0
    assert read.other == (), "a receipt is named in receipt(s), not lost among other stages"
    assert [one.command for one in read.receipts] == [
        "uv run python scripts/pytest_counts.py harness/tests/test_gate.py -q"
    ]
    assert [(one.seconds, one.peak_mb, one.code) for one in read.receipts] == [(41, 604, 5)], (
        "the guard's own numbers, read as they were written"
    )
