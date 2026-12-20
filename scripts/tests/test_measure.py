"""`make measure` answers the two nouns two blind lanes paid 25 and 38 minutes to find.

The instrument's whole claim is that its map is *derived*, so the tests come in two kinds. The
first kind builds a tree whose answer nobody could have written by hand and asserts the index
finds it there. The second kind is the acceptance test the brief names: `spreads` and
`captions`/`refs` must produce a runnable command and the file that prints the number.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import measure  # noqa: E402  # pyrefly: ignore[missing-import]

ROOT = SCRIPTS.parent


def _tree(tmp_path: Path) -> Path:
    """A smallest tree the index can measure: one reporter, one Makefile target, one pin."""
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "widget_census.py").write_text(
        '''"""The widget census: how many widgets an edition owns and prints.

`uv run python scripts/widget_census.py` counts the widgets at every stage.
"""

import sys


def stage_lines(counts: dict[str, int]) -> list[str]:
    """One line per stage, with the share of the pool it kept."""
    total = max(1, sum(counts.values()))
    return [f"{name} {value} ({value / total:.1%})" for name, value in counts.items()]


if __name__ == "__main__":
    sys.stdout.write("\\n".join(stage_lines({"owned": 12, "printed": 9})) + "\\n")
''',
        encoding="utf-8",
    )
    (tmp_path / "Makefile").write_text(
        "widgets:\n\tuv run python scripts/widget_census.py $(ARGS)\n", encoding="utf-8"
    )
    tests = tmp_path / "scripts" / "tests"
    tests.mkdir()
    (tests / "test_gadget_band.py").write_text(
        """def test_a_gadget_band_is_a_share():
    gadget = {"band": 0.25}
    assert gadget["band"] == 0.25
""",
        encoding="utf-8",
    )
    return tmp_path


def test_the_map_is_derived_from_the_tree_not_written_by_hand(tmp_path: Path) -> None:
    """A reporter that exists only in this temporary tree is still found, by its own words."""
    rows = measure.scored(measure.build(_tree(tmp_path)), "widgets")
    assert rows, "the index did not see a reporter that its own tree states"
    best = rows[0]
    assert best.kind == "reporter"
    assert best.path == "scripts/widget_census.py"
    assert best.command == "make widgets", "the command must be the one the Makefile runs"
    printed = (tmp_path / best.path).read_text(encoding="utf-8").splitlines()[best.line - 1]
    assert "stdout.write" in printed, "the line named must be the one that prints the number"


def test_a_number_printed_by_a_helper_counts_as_the_reporter_printing_it(tmp_path: Path) -> None:
    """`probes/rhythm_report.py` prints `join(report(...))`: numbers one call away, and real."""
    rows = measure.scored(measure.build(_tree(tmp_path)), "widget")
    assert [row.kind for row in rows if row.path == "scripts/widget_census.py"] == ["reporter"]


def test_the_test_that_pins_a_number_is_a_row_and_says_what_it_pins(tmp_path: Path) -> None:
    """A noun no reporter prints is not a refusal when a test holds its number."""
    rows = measure.scored(measure.build(_tree(tmp_path)), "gadgets")
    assert [row.kind for row in rows] == ["pin"]
    assert rows[0].path == "scripts/tests/test_gadget_band.py"
    assert (
        rows[0].command
        == 'uv run pytest "scripts/tests/test_gadget_band.py::test_a_gadget_band_is_a_share" -q'
    )


# --- the acceptance test: the two nouns the blind lanes actually used ----------------------


def test_spreads_names_the_reporter_and_a_command_that_runs_with_no_input() -> None:
    rows = measure.scored(measure.build(ROOT), "spreads")
    best = rows[0]
    assert best.path == "backend/app/curated/probes/rhythm_report.py"
    assert best.kind == "reporter"
    assert best.command == "uv run python -m app.curated.probes.rhythm_report"
    assert " <" not in best.command, "a lane must be able to type this line and get the number"
    assert best.line > 0


def test_refs_names_the_critic_rule_that_counts_them() -> None:
    rows = measure.scored(measure.build(ROOT), "refs")
    best = rows[0]
    assert best.path == "backend/app/curated/critic/rules/membership.py"
    assert best.kind == "critic"
    assert "--rule refs" in best.command


def test_captions_answers_with_the_file_that_holds_the_number_and_a_runnable_command() -> None:
    """No reporter prints a caption number: the answer is the test that pins it, and says so."""
    rows = measure.scored(measure.build(ROOT), "captions")
    assert rows, "captions fell off the index"
    assert any(row.kind == "pin" for row in rows)
    for row in rows:
        assert row.path and row.line and row.command.startswith("uv run pytest ")


def test_the_answer_says_what_is_missing_instead_of_inventing_a_reporter() -> None:
    lines = measure.render("captions", measure.scored(measure.build(ROOT), "captions"), [])
    text = "\n".join(lines)
    assert "missing: no reporter in this tree prints a number about this noun" in text
    assert "Next: uv run pytest " in text


# --- refusal, which is half the instrument -------------------------------------------------


def test_an_unknown_noun_exits_two_and_lists_the_topics_the_index_names(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = measure.main(["no-such-noun-anywhere"])
    printed = capsys.readouterr().out
    assert code == 2, "a green empty table reads as 'nothing to see', which is the defect"
    assert "no reporter prints a number about 'no-such-noun-anywhere'" in printed
    assert "spread" in printed or "rhythm" in printed, "the refusal must name what it does hold"


def test_no_term_is_a_usage_line_not_a_table(capsys: pytest.CaptureFixture[str]) -> None:
    assert measure.main([]) == 2
    assert "make measure TERM=" in capsys.readouterr().err


def test_every_topic_the_index_names_answers_with_at_least_one_row() -> None:
    """The index may not name a topic it cannot answer: that is the empty table by another road."""
    rows = measure.build(ROOT)
    silent = [topic for topic in measure.topics(rows) if not measure.scored(rows, topic)]
    assert silent == []


def test_the_index_reports_its_own_size_so_a_reader_can_see_what_it_covers(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert measure.main(["--index"]) == 0
    printed = capsys.readouterr().out
    assert "topic(s) this index can name" in printed
