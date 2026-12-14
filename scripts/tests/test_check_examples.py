"""The invocation-honesty check's own falsifiers (`scripts/check_examples.py`).

A documented command that cannot succeed as documented cost six lanes between two commands
and twenty minutes each. The check earns its place only if each of these is true, and every
one of them is a test with a fixture doc and a **injected runner**, so no test spawns a
process and no test depends on what this machine happens to measure:

- **it classifies, it does not just print.** Two rows, one green and one that returns 3 where
  the line promised 0, is exactly `1 disagreed`.
- **a write is skipped and named.** An example containing `--write` never runs, and the token
  that refused it appears in the summary line — a skip nobody can expand is the same disease
  as a count nobody can parse.
- **a target that never existed is a row, not a skip.** `make brief` is checked against the
  real Makefile before the safety rule is asked anything, because "not read-only" would bury
  the one class that cost the most.
- **a placeholder is named.** `TERM=<thing>` with no filler says `placeholder: <thing>`, and a
  filler substitutes rather than skips.
- **`make` disguises the code the tool printed**, and the check says so in its own column.
- **measuring nothing is not green.** Every row skipped exits 3, never 0.

Reverting this file leaves the tree unchanged; reverting the classifier makes
`test_two_rows_one_disagreement` and `test_make_masked` red.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_examples as ce  # noqa: E402  # pyrefly: ignore[missing-import]


def _doc(*lines: str) -> str:
    """A fenced `sh` block holding `lines`, as a person reads it in a doc."""
    return "Some prose.\n\n```sh\n" + "\n".join(lines) + "\n```\n"


def _runner(table: dict[str, tuple[int, str]]):
    """A runner that answers from a table, so no test spawns a process."""

    def run(command: str) -> tuple[int, str]:
        return table.get(command, (0, ""))

    return run


# --- it classifies, it does not just print ---------------------------------------------------


def test_two_rows_one_disagreement() -> None:
    """One line exits 0 where it promised 0; the other returns 3 where it promised 0."""
    text = _doc("scripts/check_doc_citations.py", "scripts/check_sizes.py")
    examples = ce.docs_examples(text, "docs/fixture.md")
    rows = ce.classify_all(
        examples, runner=_runner({"scripts/check_sizes.py": (3, "size: 2 over")})
    )

    assert len(rows) == 2
    assert [row.verdict for row in rows] == ["ok", "disagreed"]
    assert rows[1].measured == 3
    summary = ce.summary(rows)
    assert "2 examples" in summary
    assert "1 disagreed" in summary


def test_continuation_joins_into_one_command() -> None:
    """A line ending in `\\` is one command, not two broken ones."""
    text = _doc("uv run python scripts/cost.py \\", "    --cap 2000", "make find TERM=volume")
    examples = ce.docs_examples(text, "docs/fixture.md")

    assert [example.command for example in examples] == [
        "uv run python scripts/cost.py --cap 2000",
        "make find TERM=volume",
    ]


# --- a write is refused, and the refusal is named -------------------------------------------


def test_a_write_is_skipped_and_named() -> None:
    """`--write` never reaches the runner, and the summary names the token that refused it."""
    text = _doc("make concepts ARGS=--write", "make find TERM=volume")
    examples = ce.docs_examples(text, "docs/fixture.md")
    ran: list[str] = []

    def run(command: str) -> tuple[int, str]:
        ran.append(command)
        return (0, "")

    rows = ce.classify_all(examples, runner=run)

    assert ran == ["make find TERM=volume"], "a write must never be executed"
    assert rows[0].verdict == "skipped (writes: --write)"
    assert "--write" in ce.summary(rows)


def test_a_pipe_to_a_writer_is_refused() -> None:
    """A redirect or a pipe is a write even when no forbidden word appears."""
    for command in ("make mttc > /tmp/out.txt", "make mttc | tee /tmp/out.txt"):
        assert ce.refusal(command), command


# --- a target that never existed is a row, not a skip ---------------------------------------


def test_missing_target_is_a_row_not_a_skip(monkeypatch) -> None:
    """`make brief` is checked against the real Makefile first; the safety rule never sees it."""
    monkeypatch.setattr(ce, "targets", lambda root=None: {"find", "explain", "mttc"})
    examples = ce.docs_examples(_doc("make brief"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({}))

    assert rows[0].verdict == "missing target"
    assert not rows[0].verdict.startswith("skipped")


def test_missing_script_is_a_row(monkeypatch, tmp_path) -> None:
    """A documented script that is not on disk is a row, even though it would be allowed to run."""
    monkeypatch.setattr(ce, "targets", lambda root=None: set())
    examples = ce.docs_examples(_doc("scripts/check_absent.py"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({}), root=tmp_path)

    assert rows[0].verdict == "missing script"


# --- a placeholder is named, never silently dropped -----------------------------------------


def test_placeholder_is_named(monkeypatch) -> None:
    """An unfilled token is skipped with the token printed, never dropped off the count."""
    monkeypatch.setattr(ce, "targets", lambda root=None: {"find"})
    monkeypatch.setattr(ce, "FILLERS", {"<term>": "volume"})
    examples = ce.docs_examples(
        _doc("make find TERM=<term>", "make find TERM=<widget>"), "docs/fixture.md"
    )
    rows = ce.classify_all(examples, runner=_runner({}))

    assert rows[0].verdict == "ok", "a known filler substitutes and the line runs"
    assert rows[0].example.command == "make find TERM=volume"
    assert rows[1].verdict == "skipped (placeholder: <widget>)"


# --- make disguises the code the tool printed -----------------------------------------------


def test_make_masked() -> None:
    """`make` returns 2 for any failed recipe; the tool's own printed code gets its own column."""
    text = _doc("make mttc")
    examples = ce.docs_examples(text, "docs/fixture.md")
    rows = ce.classify_all(
        examples,
        runner=_runner({"make mttc": (2, "mttc: exit 3 — UNKNOWN, insufficient history")}),
    )

    assert rows[0].verdict == "make-masked"
    assert rows[0].measured == 2
    summary = ce.summary(rows)
    assert "make-masked" in summary


def test_a_plain_make_failure_with_no_printed_code_is_a_disagreement() -> None:
    """No self-declared code means no excuse: `make` returning 2 stays a disagreement."""
    examples = ce.docs_examples(_doc("make concepts"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({"make concepts": (2, "make: *** Error 1")}))

    assert rows[0].verdict == "disagreed"


# --- measuring nothing is not green ---------------------------------------------------------


def test_nothing_measured_is_not_green() -> None:
    """Every row skipped is exit 3, and the summary says how many ran."""
    examples = ce.docs_examples(_doc("make concepts ARGS=--write"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({}))

    assert ce.exit_code(rows) == 3
    assert "0 ran" in ce.summary(rows)


def test_a_report_with_findings_is_still_exit_zero() -> None:
    """v1 reports: a disagreement is a finding printed, not a gate closed."""
    examples = ce.docs_examples(_doc("scripts/check_sizes.py"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({"scripts/check_sizes.py": (3, "")}))

    assert ce.exit_code(rows) == 0


def test_fail_flag_is_the_whole_difference_between_report_and_gate() -> None:
    """The gate is one flag, not a rewrite: same rows, one code."""
    examples = ce.docs_examples(_doc("scripts/check_sizes.py"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({"scripts/check_sizes.py": (3, "")}))

    assert ce.exit_code(rows, fail=True) == 1
    assert ce.exit_code(rows, fail=False) == 0
