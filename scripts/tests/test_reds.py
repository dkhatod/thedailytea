"""`make reds`: the ledger that makes hiding impossible, and the three exits it promises.

The rule it serves is the owner's, and it is a rule rather than a preference because three lanes
in one night each spent a turn proving a red was pre-existing -- and each was right, and each was
still standing on a broken floor. So a red is either `fixed` or `accepted` **with a reason, an
owner and an expiry**, and "pre-existing" is not a status.

What a test of this can and cannot see: it reads a ledger and a JUnit report written by hand, so
it pins the *semantics* (which state exits which code) and not the suite. The suite is the caller's
problem -- `make reds` runs it, and a run it cannot read is exit 2 rather than a quiet green.

FALSIFIER: make an `accepted` row's expiry yesterday and drop its `owner`; this file goes red on
`test_an_accepted_row_past_its_expiry_is_an_open_red` and
`test_an_accepted_row_without_reason_owner_and_expiry_is_refused`, which is the whole point of the
state: an acceptance is a debt with a date, never a place to put a red.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import warnings
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import reds  # noqa: E402  # pyrefly: ignore[missing-import]
import reviews  # noqa: E402  # pyrefly: ignore[missing-import]

TODAY = "2026-12-14"

#: The two reds `JUNIT` reports, named once: a test that changes one changes this line only.
PAGE = reds.Red(suite="scripts/tests", test="test_the_committed_page_is_current")
LAKE = reds.Red(suite="harness/tests", test="test_ingest_names_the_lake")

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" errors="0" failures="1" skipped="0" tests="3" time="0.30">
    <testcase classname="scripts.tests.test_report" name="test_the_committed_page_is_current"
              file="scripts/tests/test_report.py" time="0.10">
      <failure message="assert 1 == 0">the page is stale</failure>
    </testcase>
    <testcase classname="harness.tests.test_visibility_honesty" name="test_ingest_names_the_lake"
              file="harness/tests/test_visibility_honesty.py" time="0.10">
      <error message="FileNotFoundError">no such file</error>
    </testcase>
    <testcase classname="scripts.tests.test_report" name="test_the_page_has_rows"
              file="scripts/tests/test_report.py" time="0.10" />
  </testsuite>
</testsuites>
"""


def a_row(**over: object) -> dict[str, object]:
    """One ledger row, fixed by default: every test below changes exactly what it is about."""
    row: dict[str, object] = {
        "id": "report-page",
        "state": "fixed",
        "source": "red",
        "test": "test_the_committed_page_is_current",
        "suite": "scripts/tests",
        "cause": "the committed page said `static delta: committed 50 introduced … live 0`",
        "introduced_at": "unknown",
        "owner": "observe output shape",
        "opened": "2026-12-14",
        "fix_commit": "168bf4bfd",
    }
    row.update(over)
    return row


def a_review_row(**over: object) -> dict[str, object]:
    """A row no test reports: it names no test, and `found_by` cites the review that found it.

    The citation is real -- `evidence/reviews/raw-reasons.md §1` is a heading in this repo -- so
    the fixture is a row the rule can honour. A test about a *bad* citation passes its own.
    """
    row = a_row(
        source="review",
        found_by="2026-12-15 blind review of the reason table (evidence/reviews/raw-reasons.md §1)",
    )
    for absent in ("test", "suite", "cause"):
        del row[absent]
    row.update(over)
    return row


def a_ledger(tmp_path: Path, *rows: dict[str, object]) -> Path:
    written = tmp_path / "reds.jsonl"
    written.write_text("".join(json.dumps(one) + "\n" for one in rows), encoding="utf-8")
    return written


def a_report(tmp_path: Path, body: str = JUNIT) -> Path:
    written = tmp_path / "junit.xml"
    written.write_text(body, encoding="utf-8")
    return written


def a_job(tmp_path: Path, ledger: Path, *, report: Path | None = None) -> reds.Job:
    return reds.Job(
        ledger=ledger,
        report=report if report is not None else a_report(tmp_path),
        today=TODAY,
        dirty=False,
    )


def test_both_reds_in_the_report_are_read_with_their_suite_and_plain_name(tmp_path: Path) -> None:
    """A failure and an error are reds; the passing case in the same file is not."""
    found = reds.discover(a_report(tmp_path))

    assert found == {
        reds.Red(suite="scripts/tests", test="test_the_committed_page_is_current"),
        reds.Red(suite="harness/tests", test="test_ingest_names_the_lake"),
    }


def test_a_report_with_no_file_attribute_is_read_from_its_classname(tmp_path: Path) -> None:
    """pytest 9 writes `classname` and `name` and no `file=`: a suite read from the dotted name.

    Measured on this repo's own run: `<testcase classname="scripts.tests.test_report" name="…" />`
    with no `file` attribute at all, so a reader that insists on `file` puts every red in `"./"`
    and two suites with the same test name become one row.
    """
    body = JUNIT.replace('\n              file="scripts/tests/test_report.py"', "").replace(
        '\n              file="harness/tests/test_visibility_honesty.py"', ""
    )

    found = reds.discover(a_report(tmp_path, body))

    assert found == {
        reds.Red(suite="scripts/tests", test="test_the_committed_page_is_current"),
        reds.Red(suite="harness/tests", test="test_ingest_names_the_lake"),
    }


def test_a_collection_error_is_a_red_named_by_its_file(tmp_path: Path) -> None:
    """A module that cannot import is red for the whole tree, and pytest names the *file*.

    Measured at this base: `harness/tests/test_capacity.py` imports `harness.core.capacity`, which
    the commit that added the test did not add, so `harness/tests` collects nothing at all and
    pytest writes `<testcase classname="" name="harness.tests.test_capacity"><error/></testcase>`.
    A ledger that cannot name that is a ledger with a hole where the worst red is.
    """
    body = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" errors="1" failures="0" skipped="0" tests="1" time="0.02">
    <testcase classname="" name="harness.tests.test_capacity" time="0.000">
      <error message="ImportError: cannot import name 'capacity'">x</error>
    </testcase>
  </testsuite>
</testsuites>
"""

    found = reds.discover(a_report(tmp_path, body))

    assert found == {reds.Red(suite="harness/tests", test="test_capacity.py")}


def test_a_parametrised_red_is_matched_by_its_function_name(tmp_path: Path) -> None:
    """`test_x[arm-1]` and `test_x[arm-2]` are one row: the cause is the test, not the arm."""
    found = reds.discover(
        a_report(
            tmp_path,
            JUNIT.replace(
                '<testcase classname="scripts.tests.test_report" name="test_the_page_has_rows"\n'
                '              file="scripts/tests/test_report.py" time="0.10" />',
                '<testcase classname="scripts.tests.test_report"'
                ' name="test_the_page_has_rows[arm-1]"\n'
                '              file="scripts/tests/test_report.py" time="0.10">\n'
                '      <failure message="arm 1 is red">x</failure>\n'
                "    </testcase>",
            ),
        )
    )

    assert reds.Red(suite="scripts/tests", test="test_the_page_has_rows") in found


def test_a_ledger_that_tracks_every_red_is_green(tmp_path: Path) -> None:
    """Tracking a red is not the same as fixing it: an accepted red is a tracked red."""
    accepted = {"reason": "fixture drift, owned and dated", "expiry": "2027-01-15"}
    ledger = a_ledger(
        tmp_path,
        a_row(state="accepted", fix_commit=None, accepted=accepted),
        a_row(
            id="lake",
            test="test_ingest_names_the_lake",
            suite="harness/tests",
            state="accepted",
            fix_commit=None,
            accepted=accepted,
        ),
    )

    verdict = reds.evaluate(reds.read(a_ledger_path := ledger), reds.discover(a_report(tmp_path)))

    assert verdict.code == 0, verdict.text()
    assert a_ledger_path.exists()


def test_a_red_in_no_row_is_untracked_and_exits_1(tmp_path: Path) -> None:
    ledger = a_ledger(tmp_path, a_row())

    verdict = reds.evaluate(reds.read(ledger), reds.discover(a_report(tmp_path)))

    assert verdict.code == 1
    assert "UNTRACKED (new)" in verdict.text()
    assert "test_ingest_names_the_lake" in verdict.text()


def test_an_open_row_exits_1_even_when_the_suite_is_green(tmp_path: Path) -> None:
    """The row a lane opens and never closes: a green run must not erase the debt."""
    ledger = a_ledger(
        tmp_path, a_row(state="open"), a_row(id="lake", test="test_ingest_names_the_lake")
    )

    verdict = reds.evaluate(reds.read(ledger), set())

    assert verdict.code == 1
    assert "open" in verdict.text()


def test_an_accepted_row_with_reason_owner_and_a_future_expiry_is_green(tmp_path: Path) -> None:
    ledger = a_ledger(
        tmp_path,
        a_row(
            state="accepted",
            owner="harness",
            fix_commit=None,
            accepted={
                "reason": "a render that finishes under a runner is its own design",
                "expiry": "2026-12-21",
            },
        ),
    )

    verdict = reds.evaluate(reds.read(ledger), {PAGE})

    assert verdict.code == 0, verdict.text()
    assert "3 accepted" in verdict.text() or "1 accepted" in verdict.text()


def test_an_accepted_row_past_its_expiry_is_an_open_red(tmp_path: Path) -> None:
    ledger = a_ledger(
        tmp_path,
        a_row(
            state="accepted",
            fix_commit=None,
            accepted={
                "reason": "a render under a runner is its own design",
                "expiry": "2026-12-13",
            },
        ),
    )

    verdict = reds.evaluate(reds.read(ledger), {PAGE})

    assert verdict.code == 1
    assert "EXPIRED" in verdict.text()


def test_an_accepted_row_without_reason_owner_and_expiry_is_refused(tmp_path: Path) -> None:
    """A row this reader cannot honour refuses the run rather than being quietly ignored."""
    for missing in ("reason", "expiry"):
        accepted = {"reason": "because", "expiry": "2026-12-21"}
        del accepted[missing]
        ledger = a_ledger(
            tmp_path,
            a_row(
                id=f"no-{missing}",
                state="accepted",
                fix_commit=None,
                accepted=accepted,
            ),
        )

        verdict = reds.evaluate(reds.read(ledger), {PAGE})

        assert verdict.code == 1, missing
        assert missing in verdict.text(), verdict.text()


def test_an_accepted_row_with_no_owner_is_refused(tmp_path: Path) -> None:
    ledger = a_ledger(
        tmp_path,
        a_row(
            state="accepted",
            owner="",
            fix_commit=None,
            accepted={"reason": "because", "expiry": "2026-12-21"},
        ),
    )

    verdict = reds.evaluate(reds.read(ledger), {PAGE})

    assert verdict.code == 1
    assert "owner" in verdict.text()


def test_a_row_marked_fixed_whose_test_is_red_is_not_fixed(tmp_path: Path) -> None:
    """The ledger and the suite disagree: the row lied, or the fix was reverted. Either is red."""
    ledger = a_ledger(
        tmp_path,
        a_row(state="fixed"),
        a_row(id="lake", test="test_ingest_names_the_lake", suite="harness/tests"),
    )

    verdict = reds.evaluate(reds.read(ledger), reds.discover(a_report(tmp_path)))

    assert verdict.code == 1, verdict.text()
    assert "STILL RED" in verdict.text()


def test_a_dirty_tree_is_exit_2_because_it_cannot_vouch_for_itself(tmp_path: Path) -> None:
    ledger = a_ledger(tmp_path, a_row())

    verdict = reds.main(
        [],
        reds.Job(ledger=ledger, report=a_report(tmp_path), today=TODAY, dirty=True),
    )

    assert verdict == 2


def test_a_report_it_cannot_read_is_exit_2_not_a_green_tree(tmp_path: Path) -> None:
    """A run whose report says nothing is a measurement that did not happen: never `0 reds`."""
    ledger = a_ledger(tmp_path, a_row())

    verdict = reds.main(
        [], reds.Job(ledger=ledger, report=Path("/nonexistent/junit.xml"), today=TODAY, dirty=False)
    )

    assert verdict == 2


def test_the_summary_says_what_it_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A census for the reader: how many open, accepted (and how many expire this week), fixed."""
    ledger = a_ledger(
        tmp_path,
        a_row(state="open", id="a"),
        a_row(state="open", id="b"),
        a_row(
            state="accepted",
            id="c",
            test="test_the_committed_page_is_current",
            fix_commit=None,
            accepted={"reason": "r", "expiry": "2026-12-21"},
        ),
        a_row(
            state="accepted",
            id="d",
            test="test_ingest_names_the_lake",
            fix_commit=None,
            accepted={"reason": "r", "expiry": "2026-12-16"},
        ),
        a_row(id="e", test="test_a_fixed_one"),
    )

    code = reds.main(
        [], reds.Job(ledger=ledger, report=a_report(tmp_path), today=TODAY, dirty=False)
    )

    printed = capsys.readouterr().out
    assert code == 1
    assert "Reds: 2 open · 2 accepted (2 expire this week) · 1 fixed this month" in printed, printed


def test_a_row_that_names_no_test_prints_its_source_instead_of_a_blank(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A review row has no `suite` and no `test`, so its test cell is `-::-` *and* the column says
    `review`: the dash is now a statement rather than a field nobody filled in."""
    row = a_review_row(
        id="reds-raw-reasons-plain-check-true",
        state="accepted",
        owner="scripts/edition_reel owner",  # wider than the 22-char owner column
        fix_commit=None,
        accepted={"reason": "r", "expiry": "2026-12-21"},
    )
    ledger = a_ledger(tmp_path, row)

    reds.main([], a_job(tmp_path, ledger))

    printed = capsys.readouterr().out
    line = next(one for one in printed.splitlines() if "plain-check-true" in one)
    header = next(one for one in printed.splitlines() if one.lstrip().startswith("id"))
    assert line.split()[0] == "reds-raw-reasons-plain-check-true", printed
    assert line.split()[1] == "accepted", printed
    assert line.rstrip().endswith(" -::-"), printed
    assert header.index("state") == line.index("accepted"), printed
    # The owner here floods its 22-char column, so the cells after it cannot be aligned by
    # index; their order and content is what the row promises.
    assert line.rstrip().endswith("review  -::-"), printed


def test_json_carries_the_counts_per_week_so_the_floor_is_a_series(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = a_ledger(
        tmp_path,
        a_row(state="open", id="a", opened="2026-12-08"),
        a_row(id="b", test="test_a_fixed_one", opened="2026-12-08", closed="2026-12-14"),
    )

    code = reds.main(
        ["--json"], reds.Job(ledger=ledger, report=a_report(tmp_path), today=TODAY, dirty=False)
    )

    said = json.loads(capsys.readouterr().out)
    assert code == 1, "the open row is still open"
    assert said["open"] == 1
    assert [week["week"] for week in said["weeks"]] == ["2026-12-07", "2026-12-14"], said["weeks"]
    assert said["weeks"][0]["open"] == 1 and said["weeks"][-1]["open"] == 1
    assert said["trend"] == "2 data points", said["trend"]


def test_one_week_of_history_says_so_instead_of_inventing_a_slope(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = a_ledger(tmp_path, a_row(state="open", id="a", opened="2026-12-14"))

    reds.main(
        ["--json"], reds.Job(ledger=ledger, report=a_report(tmp_path), today=TODAY, dirty=False)
    )

    said = json.loads(capsys.readouterr().out)
    assert said["trend"] == "1 data point (no series yet)", said["trend"]


def test_a_review_row_that_names_a_test_is_refused(tmp_path: Path) -> None:
    """Absence is not a statement, and neither is a name for a test nobody runs.

    The row the schema exists to end: `test: "review code-2: <id>"` passed the old assertion
    because the string was not empty, and named a test that does not exist.
    """
    ledger = a_ledger(
        tmp_path,
        a_review_row(
            state="accepted",
            fix_commit=None,
            test="review code-2: invented",
            suite="static",
            accepted={"reason": "r", "expiry": "2026-12-21"},
        ),
    )

    verdict = reds.evaluate(reds.read(ledger), {PAGE})

    assert verdict.code == 1, verdict.text()
    assert "REFUSED" in verdict.text() and "invented data" in verdict.text(), verdict.text()


def test_a_red_row_with_no_test_is_refused(tmp_path: Path) -> None:
    """The other direction: a red is reported by a test, so its row names one."""
    row = a_row(state="open")
    del row["test"]
    ledger = a_ledger(tmp_path, row)

    verdict = reds.evaluate(reds.read(ledger), {PAGE})

    assert verdict.code == 1, verdict.text()
    assert "red row with no test" in verdict.text(), verdict.text()


def test_a_row_with_no_source_is_refused_rather_than_defaulted(tmp_path: Path) -> None:
    """No default. Defaulting to `red` is how the ambiguity comes back in one line of YAML."""
    row = a_row(state="open")
    del row["source"]
    ledger = a_ledger(tmp_path, row)

    verdict = reds.evaluate(reds.read(ledger), {PAGE})

    assert verdict.code == 1, verdict.text()
    assert "source" in verdict.text(), verdict.text()
    # The same row, one field added, is well formed: the refusal is about the missing statement.
    assert reds.shape(a_row()) == ""


def test_a_review_row_is_a_tracked_row_and_greens_the_floor(tmp_path: Path) -> None:
    """A review row accepts a debt no suite reports; it must not read as an untracked red."""
    ledger = a_ledger(
        tmp_path,
        a_review_row(
            state="accepted",
            fix_commit=None,
            accepted={"reason": "no test reports it yet", "expiry": "2026-12-21"},
        ),
    )

    verdict = reds.evaluate(reds.read(ledger), set())

    assert verdict.code == 0, verdict.text()
    assert "UNTRACKED" not in verdict.text(), verdict.text()


def test_found_by_must_cite_a_review_row_a_section_or_a_gate(tmp_path: Path) -> None:
    """Four citations resolve and nothing else does: the field names a thing a reader can open.

    `2026-12-15 no` was the reviewer's probe: a date prefix and thirteen characters were the whole
    check, so a `red` row reclassified as `review` gave `shape() == ""`, code 0 and `refused 0`.
    """
    (tmp_path / "evidence" / "reviews").mkdir(parents=True)
    (tmp_path / "evidence" / "reviews.jsonl").write_text(
        json.dumps({"id": "rev-1"}) + "\n", encoding="utf-8"
    )
    (tmp_path / "evidence" / "reviews" / "raw-reasons.md").write_text(
        "# Review\n\n## 1. One\n\n## 2. Two\n", encoding="utf-8"
    )
    (tmp_path / "Makefile").write_text("reds:\n\t@echo reds\n", encoding="utf-8")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "static_delta.py").write_text("", encoding="utf-8")

    for citation in (
        "evidence/reviews.jsonl#rev-1",
        "evidence/reviews/raw-reasons.md §2",
        "make reds",
        "static_delta --base 1084f1eaa",
    ):
        row = a_review_row(found_by=f"2026-12-15 blind review ({citation})")
        assert reds.shape(row, root=tmp_path) == "", citation

    # The gate in backticks, outside the parentheses: two shipped rows cite their gate this way,
    # so the citation is read wherever it is written and the punctuation is free.
    backticked = a_review_row(found_by="2026-12-14 a `make reds` run, the gate reports it")
    assert reds.shape(backticked, root=tmp_path) == ""

    for citation in (
        "evidence/reviews.jsonl#rev-2",
        "evidence/reviews/raw-reasons.md §9",
        "make not-a-gate",
        "no_such_script --flag",
        "some prose in brackets",
        "2026-12-15 no",
    ):
        row = a_review_row(found_by=f"2026-12-15 blind review ({citation})")
        problem = reds.shape(row, root=tmp_path)
        assert problem and "found_by" in problem, (citation, problem)
        # And the printer refuses it, because it is the same rule: one function, two readers.
        verdict = reds.evaluate([row], set(), today=dt.date(2026, 12, 15), root=tmp_path)
        assert verdict.code == 1, (citation, verdict.text())
        assert "REFUSED" in verdict.text() and "found_by" in verdict.text(), verdict.text()


def test_a_found_by_with_no_date_is_refused_by_name(tmp_path: Path) -> None:
    """The date says *when*; it is still required, and still the first thing the field says."""
    row = a_review_row(found_by="blind review, no date (evidence/reviews.jsonl#rev-1)")

    problem = reds.shape(row, root=tmp_path)

    assert problem and "found_by" in problem and "date" in problem, problem


def test_a_red_row_reclassified_as_a_review_must_cite_the_review(tmp_path: Path) -> None:
    """The reviewer's own probe, on a scratch copy of the shipped row it was run against.

    `edition-reel-page-shots` is an accepted `red`. Reclassifying it as `review` -- dropping
    `test`, `suite` and `cause`, adding `found_by: "2026-12-15 no"` -- used to give code 0 and
    `refused 0`: the door out of `red` cost one word. It now refuses and names the field. What it
    does not do is forbid the reclassification: some findings no suite reports, so the row may be
    a review -- it must cite the review, the section or the gate that found it.
    """
    shipped = next(row for row in reds.read(reds.LEDGER) if row["id"] == "edition-reel-page-shots")
    reclassified = {
        key: value for key, value in shipped.items() if key not in ("test", "suite", "cause")
    }
    reclassified["source"] = "review"
    future = {"reason": shipped["accepted"]["reason"], "expiry": "2027-01-15"}
    reclassified["accepted"] = future

    no_citation = {**reclassified, "found_by": "2026-12-15 no"}
    verdict = reds.evaluate([no_citation], set(), today=dt.date(2026, 12, 15))
    assert verdict.code == 1, verdict.text()
    assert "REFUSED" in verdict.text(), verdict.text()
    assert "found_by" in verdict.text(), verdict.text()
    assert "edition-reel-page-shots" in verdict.text(), verdict.text()

    cited = {
        **reclassified,
        "found_by": (
            "2026-12-15 blind review of the page shots "
            "(evidence/reviews.jsonl#2026-12-15-code2-facts)"
        ),
    }
    quoted = reds.evaluate([cited], set(), today=dt.date(2026, 12, 15))
    assert quoted.code == 0, quoted.text()


def test_every_axis_reds_the_rule_and_the_printer(tmp_path: Path) -> None:
    """A blind review's four probes, as four assertions on the one function both readers call.

    Before this rule the two definitions disagreed on all four: the printer held the owner and the
    expiry, the ledger test held the repeated id and `opened`, and `shape()` held neither. Each
    case below is checked on `faults` (what the ledger test calls) and on `evaluate` (the printer).
    """
    accepted = {"reason": "a render under a runner is its own design", "expiry": "2026-12-21"}
    yesterday = {**accepted, "expiry": "2026-12-13"}
    opened = a_row()
    del opened["opened"]
    cases: dict[str, tuple[list[dict[str, object]], str]] = {
        "owner deleted": (
            [a_row(state="accepted", fix_commit=None, accepted=accepted, owner="")],
            "owner",
        ),
        "expiry gone by": (
            [a_row(state="accepted", fix_commit=None, accepted=yesterday)],
            "expired",
        ),
        "id names two reds": ([a_row(), a_row()], "names two reds"),
        "no opened": ([opened], "opened"),
    }

    for axis, (rows, field) in cases.items():
        found = reds.faults(rows, today=dt.date(2026, 12, 15))
        assert found, axis
        assert field in found[0].said, (axis, [fault.said for fault in found])
        verdict = reds.evaluate(rows, {PAGE}, today=dt.date(2026, 12, 15))
        assert verdict.code == 1, (axis, verdict.text())
        assert field in verdict.text().lower(), (axis, verdict.text())


def test_the_printer_refuses_exactly_what_the_rule_refuses(tmp_path: Path) -> None:
    """The drift guard: the printer's REFUSED lines are the rule's faults, one for one."""
    accepted = {"reason": "r", "expiry": "2026-12-21"}
    rows = [
        a_row(id="no-owner", state="accepted", fix_commit=None, accepted=accepted, owner=""),
        a_row(id="no-opened", opened=""),
        a_row(id="twice", test="test_twice"),
        a_row(id="twice", test="test_twice"),
        a_row(
            id="lapsed",
            state="accepted",
            fix_commit=None,
            accepted={"reason": "r", "expiry": "2026-12-13"},
        ),
        a_row(id="fine", test="test_a_fixed_one"),
    ]

    verdict = reds.evaluate(rows, {PAGE, reds.Red(suite="scripts/tests", test="test_a_fixed_one")})

    today = dt.date.today()
    expected = [fault.said for fault in reds.faults(rows, today=today) if not fault.expired]
    assert verdict.refused == expected, verdict.text()
    assert [row["id"] for row in verdict.expired] == ["lapsed"], verdict.text()
    assert "EXPIRED" in verdict.text(), verdict.text()


#: What the fast gate says about a lapsed acceptance: named, dated, routed -- and not fatal.
LAPSE = (
    "ACCEPTANCE LAPSED — {said} — fatal in `make reds`, never in this gate: fix it, or re-accept "
    "it with a reason and a new date in a commit, which is the decision the date asks for"
)


def the_gate(rows: list[dict[str, object]], today: dt.date) -> tuple[list[str], list[str]]:
    """What the fast gate concludes about a ledger at one clock: (fatal faults, lapsed warnings).

    `make reds` fails on both; the gate fails on the first only. An expiry is a date, and a date
    is not a defect a lane can fix from its own diff -- it asks the accepting owner for a
    decision, and a gate tripwire on it makes every lane's fast gate red for a row none of them
    touched, which is pressure to edit the record rather than to make a decision. So the gate
    reports the lapse, naming the row and the reason it was accepted on, and leaves the refusal
    to the reader that is about reds; a *malformed* ledger still reds both. This is the split
    `scripts/reviews.py` already keeps: `check()` is the shape, `--due` is the expiry.
    """
    found = reds.faults(rows, today=today)
    return (
        [fault.said for fault in found if not fault.expired],
        [LAPSE.format(said=fault.said) for fault in found if fault.expired],
    )


def test_the_committed_ledger_is_itself_well_formed() -> None:
    """The ledger this repo ships must parse and honour its own rule, whatever its states are.

    The rule is `reds.faults`, the function the printer calls, so this test and `make reds` cannot
    disagree about what well formed means: an axis added to the rule reds both readers, and the
    four probes a blind review used to prove they disagreed (a deleted owner, an expiry gone by, a
    repeated id, a missing `opened`) are four assertions on one function rather than on two.

    The one axis this test routes instead of failing is the expiry: it is the gate's date, not the
    ledger's shape, and `the_gate` above says why. It is still said out loud, in every run, so a
    lapsed acceptance cannot go quiet -- it is `warnings.warn`, whose summary pytest prints even
    under `-q`, so the row is named in the gate output without reddening a lane that cannot fix
    it.
    """
    rows = reds.read(reds.LEDGER)

    assert rows, "evidence/reds.jsonl is the record; an empty one is not a clean floor"
    fatal, lapsed = the_gate(rows, dt.date.today())
    assert not fatal, "\n".join(fatal)
    for line in lapsed:
        warnings.warn(line, stacklevel=1)
    # Both kinds are in the record, so this test greens the review branch *and* the red one: a
    # ledger of one kind would pass while the other branch was never exercised. That is a claim
    # about this file's coverage, not an axis of well formedness, so it lives here and not in
    # `faults`: a repo whose floor is honestly all red is not malformed.
    assert {row["source"] for row in rows} == {"red", "review"}, "the ledger carries both kinds"


#: The acceptance the brief is about: a real row, a real date, and the clock that passes it.
CAPACITY = "capacity-module-missing"


def test_a_date_past_an_expiry_warns_the_gate_and_fails_make_reds() -> None:
    """`capacity-module-missing` expires 2026-12-16; on 12-17 it must be loud, and fatal once.

    Three rows under one clock: the shipped acceptance past its date, a valid one, and an
    `accepted` row with no date at all. The gate names the lapsed one and carries on, refuses the
    undated one, and says nothing about the valid one; `make reds` exits 1 on the lapse alone.
    """
    shipped = next(row for row in reds.read(reds.LEDGER) if row["id"] == CAPACITY)
    accepted = shipped["accepted"]
    expiry = dt.date.fromisoformat(accepted["expiry"])
    clock = expiry + dt.timedelta(days=1)
    rows: list[dict[str, object]] = [
        shipped,
        a_row(
            id="still-accepted",
            state="accepted",
            fix_commit=None,
            accepted={"reason": "r", "expiry": (clock + dt.timedelta(days=30)).isoformat()},
        ),
        a_row(
            id="no-date",
            state="accepted",
            fix_commit=None,
            accepted={"reason": "r", "expiry": ""},
        ),
    ]

    fatal, lapsed = the_gate(rows, clock)

    assert not any(CAPACITY in said for said in fatal), fatal
    assert any(CAPACITY in said and accepted["reason"] in said for said in lapsed), lapsed
    assert expiry.isoformat() in " ".join(lapsed), lapsed
    assert any("no-date" in said for said in fatal), fatal
    assert not any("still-accepted" in said for said in (*fatal, *lapsed)), (fatal, lapsed)

    alone = reds.evaluate([shipped, rows[1]], set(), today=clock)
    assert alone.code == 1, alone.text()
    assert CAPACITY in alone.text() and "EXPIRED" in alone.text(), alone.text()


def test_the_two_ledgers_lapse_an_expiry_on_the_same_day(tmp_path: Path) -> None:
    """One date, two ledgers, one boundary: honoured on its expiry date, lapsed the day after.

    `reds` and `reviews` both answer "is this still accepted?", and a lane reads one row in two
    places, so the boundary has one owner: `expiry < today`. The *warning* windows differ (reds'
    seven days is the census word "this week", reviews' fortnight is the lead time a re-run
    needs) and that is a difference in what each reader asks, not in what a lapse is.
    """
    day = dt.date(2026, 12, 16)
    for passed, lapsed in ((0, False), (1, True)):
        today = day + dt.timedelta(days=passed)
        red_row = a_row(
            state="accepted", fix_commit=None, accepted={"reason": "r", "expiry": day.isoformat()}
        )
        found = [fault.expired for fault in reds.faults([red_row], today=today)]
        assert bool(found) is lapsed, (passed, found)
        review = reviews.check(
            [{"id": "r", "expires": day.isoformat()}], root=tmp_path, tracked=set(), today=today
        )
        assert bool(review.expired) is lapsed, (passed, review.expired)
