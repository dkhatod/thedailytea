"""`scripts/piped.py` bites: the fraction over a small lake, and `0 of 0` is never `0 of N`.

Every test here writes its own lake — the real one is another lane's evidence and it grows while the
file runs. The two shapes that must never be confused are the reason the instrument exists: a lake
where *no instrument ran* and a lake where *no instrument was piped* are the same green `0` on a
page that does not print its denominator, and an empty or missing lake exits **2**, never 0.

Run them with `uv run pytest scripts/tests/test_piped.py -q`.
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
ROOT = SCRIPTS.parent
if str(ROOT) not in sys.path:  # `harness.core.proc` is the repo's one proc primitive
    sys.path.insert(0, str(ROOT))

import piped  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]


def _receipt(cmd: str, **extra: object) -> dict[str, object]:
    """One guard receipt: the fields this page reads, and nothing it does not."""
    return {"ts": "2026-12-15T14:00:00Z", "cmd": cmd, "exit": 0, "sha": "a" * 40, **extra}


def lake(tmp_path: Path, *rows: dict[str, object]) -> Path:
    """A `receipts.jsonl` holding these receipts, in order."""
    path = tmp_path / "receipts.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def answer(path: Path) -> piped.Answer:
    """The page's data, or a failed assertion when the lake a test just wrote cannot be read."""
    got = piped.read(path)
    assert got is not None, f"the lake this test wrote at {path} did not read"
    return got


def _run(argv: list[str]) -> tuple[int, str, str]:
    """`piped.py`'s own exit code, stdout and stderr — the page's contract, not its data."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = piped.main(argv)
    return code, out.getvalue(), err.getvalue()


# --- the fraction, which is the whole instrument ------------------------------------------------


def test_a_piped_instrument_and_a_whole_one_are_one_of_two(tmp_path: Path) -> None:
    """The brief's fixture: two instrument invocations, one sliced and one read whole."""
    path = lake(
        tmp_path,
        _receipt("uv run python scripts/parameter_proofs.py | tail -3", lane="slicer"),
        _receipt("uv run python scripts/parameter_proofs.py", lane="reader"),
    )
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (2, 1, 1, 0)
    line = piped.rate_line(got)
    assert "1 of 2 instrument invocations" in line, line
    assert "50%" in line, line
    text = "\n".join(piped.counts(got))
    assert "2" in text and "1" in text, text


def test_the_page_carries_the_window_the_sha_and_the_reason_it_is_not_zero_of_zero(
    tmp_path: Path,
) -> None:
    """`the number with its denominator · the window · the sha`: the brief's report, on the page."""
    path = lake(
        tmp_path,
        _receipt("uv run python scripts/quick.py", ts="2026-12-15T10:00:00Z", sha="b" * 40),
        _receipt(
            "uv run python scripts/quick.py | head -2", ts="2026-12-15T12:00:00Z", sha="c" * 40
        ),
    )
    got = answer(path)
    text = piped.render(got)
    assert "2026-12-15T10:00:00Z -> 2026-12-15T12:00:00Z" in text, text
    assert "cccccccccccc" in text, "the newest row's sha is the tree the reading is read on"
    assert "2 distinct sha(s)" in text, text
    assert "piped invocations" in text and "| head" in text, text


# --- the denominator, which is the whole instrument ---------------------------------------------


def test_a_lake_with_no_instrument_row_says_zero_of_zero_and_exits_two(tmp_path: Path) -> None:
    """Tests ran, no instrument did: absence is not a clean record, and the wording carries it."""
    path = lake(tmp_path, _receipt("uv run pytest harness/tests/test_x.py -q", lane="one"))
    got = answer(path)
    assert got.measured() is False
    line = piped.rate_line(got)
    assert "0 of 0 measured" in line, line
    assert "0 of " not in line.replace("0 of 0", ""), f"a `0 of N` over nothing: {line}"
    assert piped.main(["--path", str(path)]) == 2, "measured nothing is exit 2, not a green 0"


def test_an_empty_lake_exits_two_and_not_zero(tmp_path: Path) -> None:
    """An empty file is `0 of 0`: the page prints it and the exit code refuses it."""
    path = lake(tmp_path)
    code, out, err = _run(["--path", str(path)])
    assert code == 2, (code, out, err)
    assert "0 of 0 measured" in out, out
    assert "MEASURED NOTHING" in err, err


def test_a_lake_it_cannot_read_exits_two_and_names_the_path(tmp_path: Path) -> None:
    """Absence is not a pass: the repo's rule everywhere else, and the one a report breaks."""
    missing = tmp_path / "not-there" / "receipts.jsonl"
    code, _, err = _run(["--path", str(missing)])
    assert code == 2, code
    assert "NOT MEASURED" in err and str(missing) in err, err
    assert piped.read(missing) is None


# --- what counts as an instrument, which is where this page can lie ------------------------------


@pytest.mark.parametrize(
    ("cmd", "entry"),
    [
        ("uv run python scripts/parameter_proofs.py --only x", "scripts/parameter_proofs.py"),
        ("perl -e 'alarm 600; exec @ARGV' uv run python scripts/quick.py", "scripts/quick.py"),
        ("env MEMGUARD_RECEIPTS=/tmp/x.jsonl uv run python scripts/lanes.py", "scripts/lanes.py"),
        ("uv run python -m harness.core.selftest", "harness.core.selftest"),
        ("make explain ARGS=denominator", "scripts/explain.py"),
        ("make parameter-proofs", "scripts/parameter_proofs.py"),
        ("bash -c uv run python scripts/explain.py claims | head -3", "scripts/explain.py"),
    ],
)
def test_the_instrument_set_is_read_from_the_command_string_and_the_makefile(
    cmd: str, entry: str
) -> None:
    """No list here: the entry is the script or module the command really executes."""
    assert piped.instrument(piped._body(piped.adoption.words(cmd)), piped.recipes()) == entry, cmd


@pytest.mark.parametrize(
    "cmd",
    [
        "uv run pytest scripts/tests/test_parameter_proofs.py -q",
        "uv run python scripts/tests_cmd.py --files x",
        "uv run ruff check scripts/parameter_proofs.py",
        "uv run python -m ruff check scripts/parameter_proofs.py",
        "make tests FILES=a.py",
        "uv run python -c 'import scripts.parameter_proofs'",
        "true",
        "git coworktree add -b lane/x /tmp/wt-x",
    ],
)
def test_a_test_or_a_linter_is_not_an_instrument_even_when_it_names_one(cmd: str) -> None:
    """A test *of* the tool, a linter handed its path, and a code string are not the tool."""
    assert piped.instrument(piped._body(piped.adoption.words(cmd)), piped.recipes()) is None, cmd


def test_a_make_target_whose_recipe_is_not_resolved_is_named_and_not_silently_dropped(
    tmp_path: Path,
) -> None:
    """`make verify-static`'s recipe holds an `ifeq`, so the reader stops: reported, not hidden."""
    path = lake(tmp_path, _receipt("make verify-static", lane="gate"))
    got = answer(path)
    assert got.invocations == 0
    assert got.unresolved["verify-static"] == 1
    assert "make verify-static (1)" in "\n".join(piped.caveats(got))


# --- how a pipe is classified ------------------------------------------------------------------


def test_a_quoted_bar_is_not_a_pipe_and_a_pipe_inside_bash_c_is(tmp_path: Path) -> None:
    """`cmd` is a shell string: `grep -E 'a|b'` is an argument, a bare `|` token is a pipe."""
    assert piped.pipe_state("uv run python scripts/explain.py claims | grep -E 'a|b'")[0] == (
        piped.PIPED
    )
    quoted = "uv run python scripts/explain.py claims --pattern 'a|b'"
    assert piped.pipe_state(quoted)[0] == piped.UNPIPED, quoted
    wrapped = "bash -c 'uv run python scripts/explain.py denominator | tail -6'"
    assert piped.pipe_state(wrapped) == (piped.PIPED, ["tail"], ""), wrapped
    no_space = "bash -c 'uv run python scripts/check_sizes.py 2>&1|tail -3'"
    assert piped.pipe_state(no_space)[0] == piped.PIPED, no_space


def test_a_quoted_bash_c_script_is_an_instrument_row_and_its_pipe_is_a_pipe(tmp_path: Path) -> None:
    """The script a `bash -c '... | tail -3'` row quotes is shell code, not one opaque argument.

    Read unsplit the row named no instrument and left the denominator without a word: a lake that
    held one piped instrument page printed `0 of 0` and exited 2.
    """
    quoted = "bash -c 'uv run python scripts/parameter_proofs.py claims | tail -3'"
    assert piped.instrument(piped._body(piped.adoption.words(quoted)), piped.recipes()) == (
        "scripts/parameter_proofs.py"
    ), quoted
    assert piped.pipe_state(quoted) == (piped.PIPED, ["tail"], ""), quoted
    path = lake(tmp_path, _receipt(quoted, lane="quoted"))
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (1, 1, 0, 0), got.why
    assert got.measured() is True
    code, out, err = _run(["--path", str(path)])
    assert code == 0, (code, out, err)
    assert "1 of 1 instrument invocations" in out, out


def test_a_pipe_inside_a_command_substitution_is_not_a_pipe_of_the_instrument(
    tmp_path: Path,
) -> None:
    """`$(ls | head -3)` reads `ls` into an argument; the instrument's page never reaches it."""
    sub = "uv run python scripts/parameter_proofs.py --dir $(ls scripts | head -3)"
    assert piped.pipe_state(sub) == (piped.UNPIPED, [], ""), sub
    ticked = "uv run python scripts/parameter_proofs.py --dir `ls scripts | head -3`"
    assert piped.pipe_state(ticked)[0] == piped.UNPIPED, ticked
    mixed = "uv run python scripts/parameter_proofs.py --dir $(ls | head -1) | tail -3"
    assert piped.pipe_state(mixed) == (piped.PIPED, ["tail"], ""), mixed
    path = lake(
        tmp_path,
        _receipt(sub, lane="subs"),
        _receipt("uv run python scripts/parameter_proofs.py | tail -3", lane="slicer"),
    )
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (2, 1, 1, 0), got.why


def test_a_literal_backtick_is_an_argument_and_the_pipe_after_it_is_still_a_pipe(
    tmp_path: Path,
) -> None:
    """One literal backtick used to hide every real pipe after it: bash reads it as a character.
    A single-quoted or escaped backtick is an argument; a double-quoted one still substitutes.
    """
    quoted = "uv run python scripts/parameter_proofs.py --pattern 'a\\`b' | tail -3"
    assert piped.pipe_state(quoted) == (piped.PIPED, ["tail"], ""), quoted
    escaped = "uv run python scripts/parameter_proofs.py --pattern a\\`b | tail -3"
    assert piped.pipe_state(escaped) == (piped.PIPED, ["tail"], ""), escaped
    live = 'uv run python scripts/parameter_proofs.py --dir "`ls scripts | head -3`"'
    assert piped.pipe_state(live)[0] == piped.UNPIPED, live
    path = lake(tmp_path, _receipt(quoted, lane="literal"))
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (1, 1, 0, 0), got.why
    code, out, err = _run(["--path", str(path)])
    assert code == 0, (code, out, err)
    assert "1 of 1 instrument invocations" in out, out


def test_a_backtick_that_never_pairs_is_unclassifiable_and_counted(tmp_path: Path) -> None:
    """`shlex` reads a backtick as an ordinary character, so an unmatched one printed unpiped:
    where its pipe sits is unknown, and the row is counted with its reason instead."""
    unpaired = "uv run python scripts/parameter_proofs.py --dir `ls scripts | head -1"
    state, consumers, why = piped.pipe_state(unpaired)
    assert (state, consumers) == (piped.UNKNOWN, []), (state, consumers, why)
    assert "backtick" in why, why
    path = lake(
        tmp_path,
        _receipt(unpaired, lane="unpaired"),
        _receipt("uv run python scripts/parameter_proofs.py", lane="whole"),
    )
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (2, 0, 1, 1), got.why
    assert any("backtick" in reason for reason in got.why), got.why


def test_an_unpaired_backtick_inside_a_quoted_bash_c_script_is_unclassifiable_and_counted(
    tmp_path: Path,
) -> None:
    """The `-c` word is re-read by a shell that never saw the outer quotes, so its backticks are
    live: an unmatched one errors that shell, and the row is counted rather than called piped."""
    unpaired = "bash -c 'uv run python scripts/parameter_proofs.py --dir `ls scripts | head -1'"
    assert piped.instrument(piped._body(piped.adoption.words(unpaired)), piped.recipes()) == (
        "scripts/parameter_proofs.py"
    ), unpaired
    state, consumers, why = piped.pipe_state(unpaired)
    assert (state, consumers) == (piped.UNKNOWN, []), (state, consumers, why)
    assert "backtick" in why, why
    path = lake(
        tmp_path,
        _receipt(unpaired, lane="inner-unpaired"),
        _receipt("uv run python scripts/parameter_proofs.py", lane="whole"),
    )
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (2, 0, 1, 1), got.why
    assert any("backtick" in reason for reason in got.why), got.why


def test_a_pipe_inside_a_quoted_bash_c_substitution_is_not_a_pipe_of_the_instrument(
    tmp_path: Path,
) -> None:
    """`bash -c '… `ls | head -1`'` and its double-quoted spelling: the pipe is inside the
    substitution the inner shell runs, so the instrument's own page never reaches it."""
    paired = "bash -c 'uv run python scripts/parameter_proofs.py --dir `ls scripts | head -1`'"
    assert piped.pipe_state(paired) == (piped.UNPIPED, [], ""), paired
    doubled = 'bash -c "uv run python scripts/parameter_proofs.py --dir \\`ls scripts | head -1\\`"'
    assert piped.pipe_state(doubled) == (piped.UNPIPED, [], ""), doubled
    path = lake(
        tmp_path,
        _receipt(paired, lane="inner-paired"),
        _receipt("uv run python scripts/parameter_proofs.py | tail -3", lane="slicer"),
    )
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (2, 1, 1, 0), got.why


def test_an_escaped_backslash_before_a_backtick_matches_real_bash(tmp_path: Path) -> None:
    """A blanket unmask ate a single-quoted literal backslash, reading all three shapes wrong:
    two backslashes + paired backtick is valid bash (unpiped); one backslash before a bare
    backtick is a syntax error (unclassifiable); a literal backtick before a second instrument
    still pipes to tail."""
    script = "uv run python scripts/parameter_proofs.py"
    doubled = f"bash -c '{script} --dir \\\\`ls`'"
    bare = f"bash -c '{script} --dir \\`ls | head -1`'"
    tailed = f"bash -c '{script} --dir \\`ls; {script} | tail -3'"
    for cmd in (doubled, bare, tailed):
        assert piped.instrument(piped._body(piped.adoption.words(cmd)), piped.recipes()) == (
            "scripts/parameter_proofs.py"
        ), cmd
    assert piped.pipe_state(doubled) == (piped.UNPIPED, [], ""), doubled
    state, consumers, why = piped.pipe_state(bare)
    assert (state, consumers) == (piped.UNKNOWN, []), (state, consumers, why)
    assert "backtick" in why, why
    assert piped.pipe_state(tailed) == (piped.PIPED, ["tail"], ""), tailed

    def bash(script: str) -> proc.Ran:
        return proc.run(["bash", "-c", script], input="")

    assert bash("bash -c 'true --dir \\\\`printf x`'").code == 0, "valid bash"
    assert bash("bash -c 'true --dir \\`printf x | cat`'").code != 0, "bash syntax error"
    ran = bash("bash -c 'true --dir \\`printf x; printf \"a\\nb\\n\" | tail -1'")
    assert (ran.code, ran.stdout) == (0, "b\n"), ran.stderr

    path = lake(
        tmp_path,
        _receipt(doubled, lane="doubled"),
        _receipt(bare, lane="bare"),
        _receipt(tailed, lane="tailed"),
    )
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (3, 1, 1, 1), got.why
    assert got.consumers == {"tail": 1}, got.consumers


def test_an_unbalanced_quote_inside_a_quoted_bash_c_script_is_counted_not_dropped(
    tmp_path: Path,
) -> None:
    """The entry is named before the quote that will not close, so the row is unclassifiable in
    the denominator — not a row that leaves it, which printed `0 of 0` and exited 2."""
    broken = (
        "bash -c 'uv run python scripts/parameter_proofs.py --pattern \"unterminated | tail -3'"
    )
    assert piped.instrument(piped._body(piped.adoption.words(broken)), piped.recipes()) == (
        "scripts/parameter_proofs.py"
    ), broken
    state, _, why = piped.pipe_state(broken)
    assert state == piped.UNKNOWN and "unbalanced quote" in why, (state, why)
    path = lake(tmp_path, _receipt(broken, lane="inner"))
    got = answer(path)
    assert (got.invocations, got.unknown, got.piped) == (1, 1, 0), got.why
    assert got.measured() is True
    code, _, err = _run(["--path", str(path)])
    assert code == 0, ("counted unclassifiable, not MEASURED NOTHING", err)


def test_an_unbalanced_quote_is_unclassifiable_and_never_guessed_into_a_column(
    tmp_path: Path,
) -> None:
    """A string shlex cannot read is counted with its reason, not called unpiped."""
    broken = "uv run python scripts/parameter_proofs.py 'unterminated"
    path = lake(
        tmp_path,
        _receipt(broken, lane="broken"),
        _receipt("uv run python scripts/parameter_proofs.py", lane="whole"),
    )
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (2, 0, 1, 1), got.why
    assert any("unbalanced quote" in why for why in got.why), got.why
    assert "1 x " in "\n".join(piped.counts(got))


def test_a_command_at_the_guards_cut_with_no_pipe_visible_is_unclassifiable(tmp_path: Path) -> None:
    """`memguard.sh` cuts `cmd` at 160 bytes; the pipe this page measures is usually after it."""
    head = "uv run python scripts/pytest_counts.py "
    cut = head + "x" * (piped.CUT - len(head))
    assert len(cut) == piped.CUT
    path = lake(tmp_path, _receipt(cut, lane="cut"))
    got = answer(path)
    assert (got.invocations, got.piped, got.unpiped, got.unknown) == (1, 0, 0, 1), got.why
    assert any("160-byte cut" in why for why in got.why), got.why
    assert "160" in "\n".join(piped.caveats(got)) or got.why
    long_enough = cut + " | tail -3"
    assert piped.pipe_state(long_enough)[0] == piped.PIPED, (
        "a cut row that shows its pipe still counts"
    )


def test_a_row_with_no_command_is_in_no_column_and_is_counted(tmp_path: Path) -> None:
    """A receipt without a `cmd` cannot be called an instrument or not; the page says how many."""
    path = lake(tmp_path, _receipt("", lane="none"), _receipt("uv run python scripts/quick.py"))
    got = answer(path)
    assert (got.rows, got.no_cmd, got.invocations) == (2, 1, 1)
    assert "no `cmd`" in "\n".join(piped.caveats(got))


def test_a_torn_line_is_counted_and_never_fatal(tmp_path: Path) -> None:
    """The guard appends while other guards append, so a half-written last line is expected."""
    path = tmp_path / "receipts.jsonl"
    path.write_text(
        json.dumps(_receipt("uv run python scripts/quick.py", lane="one"))
        + '\n{"cmd": "make quick',
        encoding="utf-8",
    )
    got = answer(path)
    assert (got.rows, got.unreadable, got.invocations) == (1, 1, 1)
    assert "not JSON" in "\n".join(piped.caveats(got))


# --- the window, stated, echoed, and refused when it is not a stamp ----------------------------


def test_a_window_cuts_rows_before_anything_is_folded_and_is_printed(tmp_path: Path) -> None:
    """A fraction is of a period: the window is applied per row and stated on the page."""
    path = lake(
        tmp_path,
        _receipt(
            "uv run python scripts/quick.py | head -2", ts="2026-12-15T09:00:00Z", lane="early"
        ),
        _receipt("uv run python scripts/quick.py", ts="2026-12-15T14:00:00Z", lane="late"),
        _receipt("uv run python scripts/quick.py", ts="2026-12-15T20:00:00Z", lane="late"),
    )
    got = piped.read(path, since="2026-12-15T12:00:00Z")
    assert got is not None
    assert (got.rows, got.invocations, got.piped) == (2, 2, 0), "the early piped row is outside"
    text = "\n".join([piped.window(got), *piped.counts(got)])
    assert "since 2026-12-15T12:00:00Z" in text or "2026-12-15T12:00:00Z ->" in text, text


def test_a_bound_that_is_not_a_stamp_is_refused_for_both_flags(tmp_path: Path) -> None:
    """`--until not-a-date` would discard nothing and print the whole lake as if asked for."""
    path = lake(tmp_path, _receipt("uv run python scripts/quick.py", lane="one"))
    for flag in ("--since", "--until"):
        code, _, err = _run(["--path", str(path), flag, "not-a-date"])
        assert code == 2, (flag, code)
        assert "not an ISO-8601 UTC stamp" in err, err


def test_an_argument_nobody_audited_is_a_refusal(tmp_path: Path) -> None:
    """A mode that does not exist must not exit 0 with a page on it."""
    path = lake(tmp_path, _receipt("uv run python scripts/quick.py", lane="one"))
    assert piped.main(["--path", str(path), "--json"]) == 2


def test_the_lake_is_read_through_adoptions_home_and_never_a_hardcoded_one() -> None:
    """The one rule a future edit breaks by accident: the path is `receipts_path()`, not `~/.cache`.

    Read off the source, because the defect is a literal nobody can trigger on a machine that has
    the lake — the owner is `harness/bin/tdt_test_visibility/lake_receipts.py::receipts_path`, which
    is `home.run_root()`, and `scripts/adoption.py` is where this page reads it from.
    """
    source = (SCRIPTS / "piped.py").read_text(encoding="utf-8")
    assert "import adoption" in source, "the sibling instrument is the one home and rule owner"
    assert "receipts_path" in source, "the owner of the path must be the imported name"
    assert "expanduser" not in source, "`~` in the path is the hardcode this rule forbids"
    assert ".cache" not in source, "the lake's location is the owner's fact, not this module's"
