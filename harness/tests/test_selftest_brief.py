"""The brief page: the header, the rows that are red or could not look, and where the rest went.

`make selftest` printed 5 050 B and 19 of its 23 rows were green, so a lane that wanted the two reds
piped it through `grep`. The default now prints what a reader greps for, and `--full` prints the
page it used to.

The first test is the witness: put the green rows back in the default and it fails by name.
"""

from __future__ import annotations

from harness.core import selftest
from harness.core.selftest_page import Report, render


def row(name: str, invoker: str = "Makefile") -> selftest.Row:
    return selftest.Row(
        name=name,
        entry=f"scripts/{name}.py",
        command=f"python scripts/{name}.py",
        timeout=10.0,
        invoker=invoker,
        valid=selftest.Spec(args=(), expect="answers"),
        invalid=selftest.Spec(args=("--bad",), expect="refuses"),
    )


def outcome(name: str, **kw) -> selftest.Outcome:
    got = selftest.Outcome(
        row=row(name, invoker=kw.pop("invoker", "Makefile")),
        answer=kw.pop("answer", True),
        refuse=kw.pop("refuse", True),
    )
    for key, value in kw.items():
        setattr(got, key, value)
    return got


def page(*rows: selftest.Outcome, unlanded: bool = False, seconds: float = 1.0) -> Report:
    manifest = selftest.Manifest(
        rows=tuple(r.row for r in rows),
        unlanded=(selftest.Unlanded(name="who", where="a row for a script nobody has"),)
        if unlanded
        else (),
    )
    return Report(manifest=manifest, rows=list(rows), unregistered=(), seconds=seconds)


def test_a_green_row_is_not_on_the_brief_page_and_is_on_the_full_one() -> None:
    """Put one green row back in the default and this names it: the page is the grep."""
    report = page(outcome("green-thing"), outcome("red-thing", answer=False, reds=["exit 2: boom"]))
    brief = render(report, brief=True)
    assert "red-thing" in brief
    assert "green-thing" not in brief, brief
    assert "green-thing" in render(report), "the full page still names every row"


def test_a_red_row_carries_its_cause_once_and_the_brief_keeps_the_bytes_for_it() -> None:
    """The row's own column says `answer ✗`; the flag must spend its bytes on the cause instead."""
    brief = render(
        page(outcome("red-thing", answer=False, reds=["answer ✗ exit 2: boom"])), brief=True
    )
    assert "exit 2: boom" in brief, brief
    assert brief.count("answer ✗") == 1, brief


def test_a_not_measured_row_is_not_painted_as_a_red_on_the_brief() -> None:
    """The class the review asked for: a row that could not look says so in its own words."""
    brief = render(page(outcome("blind-thing", unmeasured=["no rg on PATH"])), brief=True)
    assert "NOT MEASURED (not a red)" in brief, brief
    assert "blind-thing" in brief


def test_the_manual_rows_are_named_and_their_reasons_are_not_printed() -> None:
    """Six reasons are over a kilobyte; the brief names the rows and says where the reasons are."""
    brief = render(
        page(
            outcome(
                "manual-thing",
                invoker="manual: because a person runs this one",
                accepted="because a person runs this one",
            )
        ),
        brief=True,
    )
    assert "manual-thing" in brief, brief
    assert "because a person runs this one" not in brief, brief
    assert "reasons on --full" in brief, brief
    assert "reasons printed" not in brief, "the page must not claim reasons it does not print"


def test_the_brief_names_the_sections_it_left_for_full() -> None:
    """An absence the reader cannot see is the failure this page exists to prevent."""
    brief = render(page(outcome("green-thing"), unlanded=True), brief=True)
    assert "1 not on this tree" in brief, brief
    assert "ARGS=--full" in brief, brief


def test_one_green_run_is_still_a_short_page_and_the_same_exit_code() -> None:
    report = page(outcome("green-thing"))
    assert report.exit_code() == 0
    brief = render(report, brief=True)
    assert len(brief.encode()) <= 500, brief
    assert "selftest: exit 0" in brief, brief
