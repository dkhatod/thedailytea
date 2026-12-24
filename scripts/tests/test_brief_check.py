"""`make brief-check`: the six false premises of one night, each as a row that must be refused.

A checker is proved by what it refuses **and** by what it passes, so every class below carries
both halves: the absent path is `ABSENT` and the path beside it is `OK`; the drifted `25/26` is
`DRIFTED` and the same row with the number the command prints is `OK`; a table of prose is exit 2
(a green over an empty set is the defect this tool exists to prevent, not its absence).

Re-derived, not copied: the brief's own example target `make impact` **now exists** (it landed
2026-12-14, `docs/harness/evidence`), so a fixture that used it would pass for the wrong reason.
The absent target is derived from the Makefile here (`_absent_target`), and the assertion that it
is absent is independent of the tool's opinion about it.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECK = ROOT / "scripts" / "brief_check.py"

_spec = importlib.util.spec_from_file_location("brief_check", CHECK)
assert _spec is not None and _spec.loader is not None
brief_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(brief_check)

#: A real path (the premise index's own module) and a real symbol in it: the control row.
REAL_PATH = "scripts/check_sizes.py"


def _absent_target() -> str:
    """A `make` target that neither the Makefile nor a `*.mk` beside it defines."""
    taken = brief_check._targets(ROOT)
    for candidate in ("brief-impact", "phantom-check-nobody-wrote"):
        if candidate not in taken:
            return candidate
    pytest.fail("every candidate target exists: the fixture needs re-deriving")


def _brief(tmp_path: pathlib.Path, *rows: str) -> pathlib.Path:
    body = "| premise | command |\n|---|---|\n" + "".join(f"{row}\n" for row in rows)
    path = tmp_path / "brief.md"
    path.write_text(f"# A brief under test\n\n{body}\n## The job\nsomething\n")
    return path


def _run(tmp_path: pathlib.Path, capsys, *rows: str) -> tuple[int, list[str]]:
    code = brief_check.report(_brief(tmp_path, *rows), ROOT).code
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    return code, lines


def test_an_absent_target_is_refused_and_a_present_one_passes(tmp_path, capsys):
    phantom = _absent_target()
    text = (ROOT / "Makefile").read_text()
    assert not any(line.startswith(f"{phantom}:") for line in text.splitlines()), (
        "the fixture target landed: re-derive it"
    )
    code, lines = _run(
        tmp_path,
        capsys,
        f"the gate exists | `make {phantom}` |",
        "the gate exists | `make verify-changed` |",
    )
    assert code == 1
    assert lines[0].startswith("ABSENT") and phantom in lines[0], lines
    assert lines[1].startswith("RESOLVES"), lines


def test_an_absent_path_is_refused_and_the_neighbour_passes(tmp_path, capsys):
    code, lines = _run(
        tmp_path,
        capsys,
        "a resolver lives there | `backend/app/core/sources/names.py` |",
        "the premise index lives there | `scripts/check_sizes.py` |",
    )
    assert code == 1
    assert lines[0].startswith("ABSENT") and "names.py" in lines[0], lines
    assert lines[1].startswith("RESOLVES") and REAL_PATH in lines[1], lines


def test_a_drifted_number_is_refused_and_the_same_row_true_passes(tmp_path, capsys):
    command = '`sh -c "echo 24/26 guards bit"`'
    drifted = _run(tmp_path, capsys, f"`sabotage` reports `25/26` guards bit | {command} |")
    assert drifted[0] == 1
    assert drifted[1][0].startswith("DRIFTED") and "25/26" in drifted[1][0], drifted

    true = _run(tmp_path, capsys, "`sabotage` reports `24/26` guards bit | " + command + " |")
    assert true[0] == 0 and true[1][0].startswith("OK"), true


def test_a_number_matches_across_the_separator_a_desk_varies(tmp_path, capsys):
    code, lines = _run(tmp_path, capsys, "`make explain` prints `16 660` B | `echo 16660` |")
    assert code == 0 and lines[0].startswith("OK"), lines


def test_a_symbol_in_a_docstring_is_not_a_definition(tmp_path, capsys):
    # `SKIPPED` appears in `scripts/brief_check.py`'s docstring and is bound nowhere: a grep for
    # the word would call this row OK, and the row would then be a lie the lane acts on.
    assert "SKIPPED" in CHECK.read_text()
    code, lines = _run(
        tmp_path,
        capsys,
        "the status is defined | `scripts/brief_check.py::SKIPPED` |",
        "the checker is defined | `scripts/brief_check.py::check` |",
    )
    assert code == 1
    assert lines[0].startswith("ABSENT") and "does not define SKIPPED" in lines[0], lines
    assert lines[1].startswith("RESOLVES"), lines


def test_a_present_symbol_passes():
    status, shape, detail, _ = brief_check.check(ROOT, "", "`scripts/check_sizes.py::main`")
    assert (status, shape) == ("RESOLVES", "symbol"), detail


def test_a_failing_command_is_not_a_drift_but_a_refusal(tmp_path, capsys):
    code, lines = _run(tmp_path, capsys, "it prints `7` | `sh -c 'exit 3'` |")
    assert code == 1
    assert lines[0].startswith("ABSENT") and "exit 3" in lines[0], lines


def test_no_table_and_a_table_of_prose_are_both_exit_2(tmp_path, capsys):
    plain = tmp_path / "plain.md"
    plain.write_text("# nothing to check here\n")
    code = brief_check.report(plain, ROOT).code
    assert code == 2, "a brief with no premises is the defect the tool exists for"

    prose = _brief(tmp_path, "`same command` | same command |", "`25/26` | the verb itself |")
    code = brief_check.report(prose, ROOT, banner=True).code
    assert code == 2, "a green over an empty set is not a pass"
    assert "nothing was measured" in capsys.readouterr().out, "the banner must say why it refused"


def test_the_output_is_one_line_per_row_for_a_ten_row_table(tmp_path, capsys):
    table = [f"row {n} | `make verify-changed` |" for n in range(10)]
    outcome = brief_check.report(_brief(tmp_path, *table), ROOT, banner=True)
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert outcome.code == 0
    assert all(line.startswith("RESOLVES") for line in lines[:-1]), lines
    assert len(lines) == 11 and len(lines) <= 20, f"{len(lines)} lines for 10 rows: {lines}"


def test_active_briefs_live_under_the_product_neutral_local_root(tmp_path):
    folder = tmp_path / "harness-local" / "briefs"
    folder.mkdir(parents=True)
    brief = folder / "example.md"
    brief.write_text("example\n", encoding="utf-8")
    assert brief_check._briefs(tmp_path) == [brief]


def test_a_real_brief_checks_green():
    brief = ROOT / "harness-local/briefs/parameter-debt.md"
    if not brief.exists():
        pytest.skip("harness-local/ is not versioned: no real brief to check")
    assert brief_check.report(brief, ROOT)[0] == 0


def test_a_broken_copy_of_a_real_brief_reds_and_names_the_row(tmp_path, capsys):
    real = ROOT / "harness-local/briefs/errors-view.md"
    if not real.exists():
        pytest.skip("harness-local/ is not versioned: no real brief to break")
    broken = tmp_path / "errors-view.md"
    broken.write_text(real.read_text().replace("`make tip-audit`", "`make tip-audit-gone`"))
    assert broken.read_text() != real.read_text(), "the copy did not break: the row moved"
    # The row number is derived from the copy, not hardcoded: the manager edits this brief, and a
    # fixture that pins `row 13` would one day refuse for the wrong reason.
    where = [
        number
        for number, line in enumerate(broken.read_text().splitlines(), start=1)
        if "tip-audit-gone" in line
    ]
    code = brief_check.report(broken, ROOT).code
    out = capsys.readouterr().out
    assert code == 1, out
    row = [line for line in out.splitlines() if "tip-audit-gone" in line]
    assert len(row) == 1 and row[0].startswith("ABSENT"), out
    assert f"row {where[0]} " in row[0], f"the line must name line {where[0]}: {row[0]}"


def test_a_target_green_says_it_proved_a_name_and_never_a_printed_number():
    """The 2026-12-15 dangerous green: `errors-view.md` row 13 read OK over a drifted premise."""
    brief = ROOT / "harness-local/briefs/errors-view.md"
    if not brief.exists():
        pytest.skip("harness-local/ is not versioned: no real brief to check")
    outcome = brief_check.report(brief, ROOT)
    assert outcome.code == 0, outcome
    assert (outcome.named, outcome.printed) == (1, 0), outcome.summary
    assert "1 resolve on a name, 0 green on a printed number" in outcome.summary, outcome.summary


def test_the_exit_line_carries_the_code_make_would_swallow(tmp_path, capsys):
    """`make` reports 2 for any failed recipe, so 1 and 2 are one number at that surface."""
    brief = _brief(
        tmp_path,
        "the resolver lives there | `backend/app/core/sources/names.py` |",
        "the gate exists | `make verify-changed` |",
        '`sabotage` reports `25/26` guards bit | `sh -c "echo 24/26 of 26"` |',
    )
    outcome = brief_check.report(brief, ROOT, banner=True)
    assert outcome.code == 1, outcome
    printed = capsys.readouterr().out.splitlines()[-1]
    assert printed.startswith("brief-check: exit 1 — "), printed
    assert "1 resolve on a name, 0 green on a printed number" in printed, printed
    assert "2 refused, 0 prose" in printed, printed


def test_the_exit_line_for_a_prose_table_says_nothing_was_measured(tmp_path, capsys):
    brief = _brief(tmp_path, "`same command` | same command |", "the read | `wc -c` |")
    outcome = brief_check.report(brief, ROOT, banner=True)
    assert outcome.code == 2, outcome
    printed = capsys.readouterr().out.splitlines()[-1]
    assert printed.startswith("brief-check: exit 2 — "), printed
    assert "nothing was measured" in printed, printed


def test_an_escaped_pipe_in_a_command_cell_is_a_command_not_a_cell_break(tmp_path, capsys):
    code, lines = _run(tmp_path, capsys, r"the read is `3` B | `printf abc \| wc -c` |")
    assert code == 0 and lines[0].startswith("OK"), lines


def test_the_sweep_is_bounded_and_says_how_many_were_green(tmp_path, capsys, monkeypatch):
    """40 fixture briefs, 6 with a table: one line per row and per table brief, not per file.

    The checkout's own briefs are gitignored local state (325-417 files here), so a bound on the
    printed line count only means something against a corpus this test controls.
    """
    briefs = tmp_path / "briefs"
    briefs.mkdir()

    monkeypatch.setattr(brief_check, "_briefs", lambda _root: [])
    code = brief_check.main(["brief_check.py"])
    out = capsys.readouterr().out.splitlines()
    assert code == 2, "a checkout with no briefs must refuse, not pass"
    assert "measured nothing" in out[-1], out

    with_table = 6
    for n in range(40):
        body = "# A brief under test\n\nno premise table here\n"
        if n < with_table:
            body = (
                "# A brief under test\n\n| premise | command |\n|---|---|\n"
                f"| the premise index lives there | `{REAL_PATH}` |\n"
            )
        (briefs / f"brief-{n:02d}.md").write_text(body)
    monkeypatch.setattr(brief_check, "_briefs", lambda _root: sorted(briefs.glob("*.md")))
    code = brief_check.main(["brief_check.py"])
    out = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    count = [line for line in out if line.startswith("40 briefs: ")]
    assert len(count) == 1, out
    assert count[0].startswith(f"40 briefs: {with_table} exit 0 — "), count[0]
    assert f"{40 - with_table} with no table" in count[0], count[0]
    exit_line = [line for line in out if line.startswith("brief-check: exit ")]
    assert len(exit_line) == 1, out
    assert code == 1, count[0]
    assert len(out) == with_table * 2 + 3, out
    assert len(out) <= 30, f"{len(out)} lines: the sweep must stay a table, not a transcript"
