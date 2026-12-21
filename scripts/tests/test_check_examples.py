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
- **a sibling gate's code is never quoted as the tool's.** `make verdict` prints a table of
  other gates, so a block with more than one distinct code names none of them, and the row's
  verdict does not move when only a sibling's code does.
- **measuring nothing is not green.** Every row skipped exits 3, never 0.

Reverting this file leaves the tree unchanged; reverting the classifier makes
`test_two_rows_one_disagreement`, `test_make_masked` and
`test_a_sibling_gates_code_is_never_quoted_as_the_tools` red.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import check_examples as ce  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]


def _git(*args: str) -> str:
    """What git says the tree is, asked the same way the tool asks it."""
    return proc.run(["git", *args], cwd=ce.ROOT).stdout.strip()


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
    text = _doc("uv run python scripts/cost.py \\", "    --cap 2000", "make search TERM=volume")
    examples = ce.docs_examples(text, "docs/fixture.md")

    assert [example.command for example in examples] == [
        "uv run python scripts/cost.py --cap 2000",
        "make search TERM=volume",
    ]


# --- a write is refused, and the refusal is named -------------------------------------------


def test_a_write_is_skipped_and_named() -> None:
    """`--write` never reaches the runner, and the summary names the token that refused it."""
    text = _doc("make concepts ARGS=--write", "make search TERM=volume")
    examples = ce.docs_examples(text, "docs/fixture.md")
    ran: list[str] = []

    def run(command: str) -> tuple[int, str]:
        ran.append(command)
        return (0, "")

    rows = ce.classify_all(examples, runner=run)

    assert ran == ["make search TERM=volume"], "a write must never be executed"
    assert rows[0].verdict == "skipped (writes: --write)"
    assert "--write" in ce.summary(rows)


def test_a_pipe_to_a_writer_is_refused() -> None:
    """A redirect or a pipe is a write even when no forbidden word appears."""
    for command in ("make mttc > /tmp/out.txt", "make mttc | tee /tmp/out.txt"):
        assert ce.refusal(command), command


# --- a target that never existed is a row, not a skip ---------------------------------------


def test_missing_target_is_a_row_not_a_skip(monkeypatch) -> None:
    """`make brief` is checked against the real Makefile first; the safety rule never sees it."""
    monkeypatch.setattr(ce, "targets", lambda root=None: {"search", "explain", "mttc"})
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
    monkeypatch.setattr(ce, "targets", lambda root=None: {"search"})
    monkeypatch.setattr(ce, "FILLERS", {"<term>": "volume"})
    examples = ce.docs_examples(
        _doc("make search TERM=<term>", "make search TERM=<widget>"), "docs/fixture.md"
    )
    rows = ce.classify_all(examples, runner=_runner({}))

    assert rows[0].verdict == "ok", "a known filler substitutes and the line runs"
    assert rows[0].example.command == "make search TERM=volume"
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


def _verdict_block(*gates: tuple[str, int], own: int = 2) -> str:
    """`make verdict`'s real block: a `WHAT RAN` table of *other* gates, then its own code."""
    ran = "".join(f"  {gate:<14} exit {code}  0 introduced, 54 fixed\n" for gate, code in gates)
    return (
        "VERDICT: NOT SAFE: one module has no evidence   base db5085eb\n"
        "\nBASE  db5085eb -> HEAD 320dd557  lane/exit-attrib  652 file(s) changed\n"
        "\nWHAT RAN\n"
        + ran
        + f"\nverdict: exit {own} — 0 = SAFE; 1 = NOT SAFE; 2 = UNKNOWN, unmeasurable; 3 = usage\n"
    )


def test_a_sibling_gates_code_is_never_quoted_as_the_tools() -> None:
    """The first `exit N` in `make verdict`'s block is a sibling's, so no code is quoted.

    Measured on `lane/exit-attrib`: three comment lines crossed a size budget and this row's
    stated code changed from `exit 0` to `exit 1` — `verify-static`'s code, then `check-sizes`'.
    """
    block = _verdict_block(("verify-static", 0), ("check-sizes", 1))
    examples = ce.docs_examples(_doc("make verdict"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({"make verdict": (2, block)}))

    assert rows[0].verdict == "make-masked"
    assert rows[0].detail == "make returned 2; the block prints 3 distinct codes, so none is quoted"
    assert "exit 0" not in rows[0].detail, "verify-static's code is not the verdict's"
    assert "exit 1" not in rows[0].detail, "check-sizes' code is not the verdict's"


def test_one_distinct_code_is_still_quoted() -> None:
    """A block that prints exactly one code, nonzero, keeps the column `make mttc` needs."""
    block = _verdict_block(("check-sizes", 1), own=1)
    examples = ce.docs_examples(_doc("make verdict"), "docs/fixture.md")
    rows = ce.classify_all(examples, runner=_runner({"make verdict": (2, block)}))

    assert rows[0].verdict == "make-masked"
    assert rows[0].detail == "the tool printed exit 1; make returned 2"


def test_the_verdict_holds_at_two_budgets() -> None:
    """Same command, same tree, one variable: a sibling goes red, the row's verdict may not move."""
    rows: dict[str, ce.Row] = {}
    for name, sizes in (("within", 0), ("over", 1)):
        block = _verdict_block(("verify-static", 0), ("check-sizes", sizes))
        examples = ce.docs_examples(_doc("make verdict"), "docs/fixture.md")
        rows[name] = ce.classify_all(examples, runner=_runner({"make verdict": (2, block)}))[0]

    assert rows["within"].verdict == rows["over"].verdict == "make-masked", (
        "a sibling's code decides how the tool is described, never whether it is a finding"
    )
    assert "exit 0" not in rows["over"].detail and "exit 1" not in rows["over"].detail
    assert rows["over"].detail == (
        "make returned 2; the block prints 3 distinct codes, so none is quoted"
    )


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


# --- the run as data, for the page that reads it ---------------------------------------------


def _rows():
    """Two rows, one agreed and one not: enough for every count to have a value but 0 and 1."""
    text = _doc(
        "scripts/check_sizes.py", "scripts/check_doc_citations.py", "make concepts ARGS=--write"
    )
    examples = ce.docs_examples(text, "docs/fixture.md")
    return ce.classify_all(
        examples, runner=_runner({"scripts/check_sizes.py": (3, "size: 2 over")})
    )


def test_the_json_states_the_counts_the_summary_line_states(tmp_path: Path) -> None:
    """One run, two renderings: a number in the JSON that the line does not say is a second owner.

    `make report` used to transcribe the last line of this tool's stdout, which is why a
    disagreement count could not be re-read later without re-running a 50 s sweep. The file and the
    line must still be the same measurement, or the page is quoting a tool that disagrees with
    itself.
    """
    rows = _rows()
    document = ce.record(rows, root=tmp_path, seconds=12.34)
    summary = ce.summary(rows)

    assert f"{document['examples']} examples, {document['ran']} ran" in summary, summary
    assert f"{document['skipped']} skipped" in summary, summary
    assert f"{document['unrunnable']} unrunnable, {document['disagreed']} disagreed" in summary
    assert document["disagreed"] == 1 and document["ran"] == 2, document
    assert document["seconds"] == 12.3


def test_the_json_names_the_tree_it_measured_not_the_clock(tmp_path: Path) -> None:
    """`at` and `sha` come from git: a committed artefact that moves when nothing was measured
    makes `make report ARGS=--check` red in every lane that re-captures the same tree."""
    out = tmp_path / "examples.json"
    code = ce.main(
        [
            "--root",
            str(ce.ROOT),
            "--only",
            "docs/testing-visibility.md",
            "--no-run",
            "--json",
            str(out),
        ]
    )
    document = json.loads(out.read_text(encoding="utf-8"))

    assert code == 3, "a static-only sweep measured nothing; it still writes what it saw"
    assert document["sha"] == _git("rev-parse", "--short", "HEAD")
    assert document["at"] == _git("log", "-1", "--format=%cs")
    assert set(document) >= {
        "examples",
        "ran",
        "skipped",
        "disagreed",
        "unrunnable",
        "seconds",
        "at",
        "sha",
    }


def test_the_text_this_tool_prints_does_not_change_with_json(capsys, tmp_path: Path) -> None:
    """`--json` adds a file, not a line: every lane and every doc reads the same stdout."""
    argv = ["--root", str(ce.ROOT), "--only", "docs/testing-visibility.md", "--no-run"]
    code = ce.main(argv)
    plain = capsys.readouterr().out
    code_with = ce.main([*argv, "--json", str(tmp_path / "examples.json")])
    with_json = capsys.readouterr().out

    assert (code, plain.rsplit("  [", 1)[0]) == (code_with, with_json.rsplit("  [", 1)[0])


def test_an_unwritable_json_path_is_named_not_a_traceback(capsys, tmp_path: Path) -> None:
    """A filename where a directory should be is a usage error with the path in it."""
    blocker = tmp_path / "blocker"
    blocker.write_text("", encoding="utf-8")
    code = ce.main(
        [
            "--root",
            str(ce.ROOT),
            "--only",
            "docs/testing-visibility.md",
            "--no-run",
            "--json",
            str(blocker / "examples.json"),
        ]
    )

    assert code == 2
    assert "json" in capsys.readouterr().err
