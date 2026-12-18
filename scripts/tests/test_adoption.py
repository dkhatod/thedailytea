"""`make adoption` bites: per session, on a lake built here, and `0 of 0` is never `0 of N`.

Every test writes its own lake -- the real one is another lane's evidence and it grows while this
file runs. The two shapes that must never be confused are the reason the instrument exists: a lake
where **nobody bypassed because nobody worked** and a lake where **nobody bypassed** are the same
green `0` on a page that does not print its denominator, and the numbers below are the ones the
brief quoted from the night of 15 Dec, replayed rather than restated.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import adoption  # noqa: E402  # pyrefly: ignore[missing-import]


def _receipt(cmd: str, **extra: object) -> dict[str, object]:
    """One guard receipt: the fields the page reads, and nothing it does not."""
    return {"ts": "2026-12-15T14:00:00Z", "cmd": cmd, "seconds": 1, "exit": 0, **extra}


def lake(tmp_path: Path, *sessions: list[dict[str, object]]) -> Path:
    """A `receipts.jsonl` holding one list of receipts per session, in order."""
    path = tmp_path / "receipts.jsonl"
    rows = [row for session in sessions for row in session]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def answer(path: Path) -> adoption.Answer:
    """The page's data, or a failed assertion when the lake a test just wrote cannot be read."""
    got = adoption.read(path)
    assert got is not None, f"the lake this test wrote at {path} did not read"
    return got


# --- the unit is a session, never an invocation -----------------------------------------------


def test_forty_bare_pytest_runs_are_one_bypassing_session_not_forty(tmp_path: Path) -> None:
    """The rule the column is named after: a page that printed forty would say the harness is
    unloved when it means one brief routed one agent wrong."""
    path = lake(
        tmp_path,
        [_receipt("uv run pytest harness/tests -q", lane="a-lane") for _ in range(40)],
    )
    got = answer(path)
    assert got.named == 1, got.named
    assert len(got.bypassing) == 1, "one lane, one bypassing session"
    assert got.counted("pytest") == 40, "and the forty is counted in the commands column"
    assert "0 of 1" in adoption.rate_line(got), adoption.rate_line(got)


def test_three_sessions_two_bypassing_one_scoped_is_one_of_three(tmp_path: Path) -> None:
    """The brief's fixture: the rate is a fraction of *sessions*, so 2 bypasses over 3 is 1/3."""
    path = lake(
        tmp_path,
        [
            _receipt("uv run pytest a -q", lane="bare-1"),
            _receipt("python3 -m pytest b", lane="bare-1"),
        ],
        [_receipt("make verify-static", lane="bare-2")],
        [_receipt("make tests FILES=a.py", lane="scoped")],
    )
    got = answer(path)
    assert (got.named, got.using_scoped, len(got.bypassing)) == (3, 1, 2)
    line = adoption.rate_line(got)
    assert "1 of 3" in line, line
    assert "33%" in line, line


# --- the denominator, which is the whole instrument ---------------------------------------------


def test_a_lake_with_no_session_says_zero_of_zero_and_never_zero_of_n(tmp_path: Path) -> None:
    """An empty lake is not a clean record: the wording carries it, the exit code repeats it."""
    path = lake(tmp_path)
    got = answer(path)
    line = adoption.rate_line(got)
    assert "0 of 0 measured" in line, line
    assert "0 of " not in line.replace("0 of 0", ""), f"a `0 of N` over no sessions: {line}"
    assert adoption.main(["--path", str(path)]) == 2, "measured nothing is exit 2, not a green 0"


def test_a_lake_it_cannot_read_exits_two_and_names_the_path(tmp_path: Path) -> None:
    """Absence is not a pass: the repo's rule everywhere else, and the one a report breaks."""
    missing = tmp_path / "not-there" / "receipts.jsonl"
    assert adoption.main(["--path", str(missing)]) == 2
    assert adoption.read(missing) is None


def test_the_denominator_separates_the_lake_from_the_receipts(tmp_path: Path) -> None:
    """`17 of 44` and `44 of 44` are different pages: a run is a receipt only if a kit names it."""
    path = lake(
        tmp_path,
        [_receipt("uv run pytest a -q", lane="one")],
        [_receipt("uv run python -m harness.core.selftest", lane="two", kit="selftest")],
        [_receipt("true", lane="three", kit="selftest")],
    )
    got = answer(path)
    assert (got.named, got.commanded, got.with_receipt) == (3, 3, 1), (
        "a `kit` beside a `cmd` that does not invoke it is a label, not a receipt"
    )
    text = "\n".join(adoption.denominators(got))
    assert "3 in the lake" in text and "1 with a receipt" in text, text


# --- what counts as the old form, which is where this page can lie ------------------------------


def test_a_test_file_whose_name_contains_the_script_is_not_the_script(tmp_path: Path) -> None:
    """`scripts/tests/test_tests_cmd.py` is a test *of* the tool. A substring rule called it the
    tool, which would have counted the bare run as adoption -- the false positive that makes the
    rate read better than the night was."""
    path = lake(
        tmp_path,
        [
            _receipt("uv run pytest scripts/tests/test_tests_cmd.py -q", lane="bare"),
            _receipt("uv run python scripts/tests_cmd.py", lane="scoped"),
        ],
    )
    got = answer(path)
    assert [one.name for one in got.bypassing] == ["bare"], [one.name for one in got.bypassing]
    assert got.using_scoped == 1, "the one real scoped run is the only scoped run"


def test_the_whole_tree_static_form_is_the_one_with_no_selection(tmp_path: Path) -> None:
    """`make verify-static FILES=a.py` is the scoped recipe under its other name: 1 row in
    tonight's lake spells it that way, and counting it as the whole tree would be wrong."""
    path = lake(
        tmp_path,
        [
            _receipt("make verify-static", lane="whole"),
            _receipt("make verify-static FILES=scripts/x.py", lane="files"),
            _receipt("make verify-static-changed BASE=HEAD", lane="changed"),
        ],
    )
    got = answer(path)
    assert [one.name for one in got.bypassing] == ["whole"], [one.name for one in got.bypassing]
    assert got.counted("static") == 1


def test_the_whole_gate_is_read_from_its_own_stage_receipt(tmp_path: Path) -> None:
    """A lane that types `make verify-fast` leaves the *suite stage's* guarded row behind, so the
    word `verify-fast` in the line is the witness -- not the target, which is gone by then."""
    path = lake(
        tmp_path,
        [
            _receipt(
                "uv run python harness/bin/observe run verify-fast -- uv run pytest backend/tests",
                lane="gate",
            )
        ],
    )
    assert [one.name for one in answer(path).bypassing] == ["gate"]


def test_a_launcher_is_not_the_command(tmp_path: Path) -> None:
    """`perl -e 'alarm N; exec @ARGV' <cmd>` and `uv run --with <pkg>` are wrappers this fleet uses:
    a reader that stopped at the launcher would file a real bare pytest as neither form."""
    path = lake(
        tmp_path,
        [
            _receipt("perl -e 'alarm 600; exec @ARGV' make verify-static", lane="wrapped"),
            _receipt("uv run --no-project --with pytest python -m pytest x -q", lane="withs"),
        ],
    )
    got = answer(path)
    assert {one.name for one in got.bypassing} == {"wrapped", "withs"}
    assert got.counted("static") == 1 and got.counted("pytest") == 1


# --- the page a lane reads ----------------------------------------------------------------------


def test_the_top_line_names_the_next_command_a_lane_should_type(tmp_path: Path) -> None:
    """A diagnosis with no next command is a complaint. The most common old form picks the one."""
    path = lake(
        tmp_path,
        [_receipt("uv run pytest a -q", lane="one"), _receipt("make verify-static", lane="two")],
    )
    line = adoption.rate_line(answer(path))
    assert "Next:" in line and "make tests" in line, line


def test_an_argument_nobody_audited_is_a_refusal(tmp_path: Path) -> None:
    """A mode that does not exist must not exit 0 with a page on it."""
    path = lake(tmp_path, [_receipt("uv run pytest a", lane="one")])
    assert adoption.main(["--path", str(path), "--json"]) == 2


def test_the_lake_is_read_through_its_owner_and_never_a_hardcoded_home() -> None:
    """The one rule a future edit breaks by accident: the path is `receipts_path()`, not `~/.cache`.

    Read off the source, because the defect is a literal nobody can trigger on a machine that has
    the lake -- the owner is `harness/bin/tdt_test_visibility/lake_receipts.py::receipts_path`,
    which is `home.run_root()`, and a worktree's lake is wherever that resolves.
    """
    source = (SCRIPTS / "adoption.py").read_text(encoding="utf-8")
    assert "receipts_path" in source, "the owner of the path must be the imported name"
    assert "expanduser" not in source, "`~` in the path is the hardcode this rule forbids"
    assert ".cache" not in source, "the lake's location is the owner's fact, not this module's"


def test_a_torn_line_is_counted_and_never_fatal(tmp_path: Path) -> None:
    """The guard appends while other guards append, so a half-written last line is expected."""
    path = tmp_path / "receipts.jsonl"
    path.write_text(
        json.dumps(_receipt("uv run pytest a -q", lane="one")) + "\n" + '{"cmd": "make te',
        encoding="utf-8",
    )
    got = answer(path)
    assert (got.rows, got.unreadable, got.named) == (1, 1, 1)
    assert "not JSON" in "\n".join(adoption.caveats(got))


def test_a_session_with_no_lane_and_a_head_branch_is_one_named_bucket(tmp_path: Path) -> None:
    """Inventing an identity is a second guess on a missing field; one named bucket is the honest
    answer, and the page says how many rows went into it."""
    path = lake(
        tmp_path,
        [_receipt("uv run pytest a -q"), _receipt("uv run pytest b -q", branch="HEAD")],
    )
    got = answer(path)
    assert [one.name for one in got.sessions] == [adoption.DETACHED]
    assert got.sessions[0].unattributed_rows == 2
    assert adoption.DETACHED in "\n".join(adoption.caveats(got))


@pytest.mark.parametrize(
    ("cmd", "old", "scoped"),
    [
        ("uv run pytest x -q", {"pytest"}, False),
        ("uv run python scripts/tests_cmd.py", set(), True),
        ("make tests FILES=a.py", set(), True),
        ("make verify-static", {"static"}, False),
        ("make verify-static-changed", set(), True),
        ("make verify-fast", {"gate"}, False),
        ("make selftest", set(), False),
        ("uv run python -m harness.core.selftest", set(), False),
        ("", set(), False),
    ],
)
def test_the_three_pairs_classify_the_spellings_the_lake_actually_holds(
    cmd: str, old: set[str], scoped: bool
) -> None:
    """The table under the page, as a table that can fail: `make selftest` is not `make tests`."""
    got_scoped, got_old = adoption.verdict(cmd)
    assert (set(got_old), got_scoped) == (old, scoped), (cmd, got_old, got_scoped)


# --- the window: stated, echoed, and refused when it is not a stamp ---------------------------


def _run(argv: list[str]) -> tuple[int, str, str]:
    """`adoption.py`'s own exit code, stdout and stderr -- the page's contract, not its data."""
    import io
    from contextlib import redirect_stderr, redirect_stdout

    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = adoption.main(argv)
    return code, out.getvalue(), err.getvalue()


def test_a_bound_that_is_not_a_stamp_is_refused_for_both_flags(tmp_path: Path) -> None:
    """`--until not-a-date` used to discard nothing and print the all-time rate as if asked for.

    `--since not-a-date` only looked correct: it dropped every row, so the page reached
    MEASURED NOTHING by accident. Both are now refused by name, before any row is read, and the
    message says the shape -- because a bare date is the trap a reader actually types.
    """
    path = lake(tmp_path, [_receipt("uv run pytest harness/tests -q", lane="a", kit="quick")])

    for flag in ("--since", "--until"):
        code, out, err = _run(["--path", str(path), flag, "not-a-date"])
        assert code == 2, (flag, out)
        assert f"{flag} 'not-a-date' is not an ISO-8601 UTC stamp" in err, err
        assert "2026-12-15T00:00:00Z" in err, err  # the shape to type, not just the refusal


def test_a_window_that_ends_before_it_starts_is_refused_rather_than_measuring_nothing(
    tmp_path: Path,
) -> None:
    """An empty window asked for by hand is a typo, and `0 of 0` would read as a finding."""
    path = lake(tmp_path, [_receipt("make tests FILES=a.py", lane="a", kit="quick")])

    code, _out, err = _run(
        [
            "--path",
            str(path),
            "--since",
            "2026-12-16T00:00:00Z",
            "--until",
            "2026-12-15T00:00:00Z",
        ]
    )

    assert code == 2 and "is after --until" in err, err


def test_the_page_echoes_the_window_it_was_asked_for(tmp_path: Path) -> None:
    """A rate is a fraction of a period: the period on the page is the one asked for, or none is."""
    path = lake(
        tmp_path,
        [
            {
                **_receipt("make tests FILES=a.py", lane="a", kit="quick"),
                "ts": "2026-12-15T01:00:00Z",
            },
            {
                **_receipt("make tests FILES=b.py", lane="b", kit="quick"),
                "ts": "2026-12-16T01:00:00Z",
            },
        ],
    )

    code, out, _err = _run(
        ["--path", str(path), "--since", "2026-12-16T00:00:00Z", "--until", "2026-12-16T23:00:00Z"]
    )

    assert code == 0, out
    assert "window asked: 2026-12-16T00:00:00Z -> 2026-12-16T23:00:00Z" in out, out
    assert "rows: 1 (2026-12-16T01:00:00Z -> 2026-12-16T01:00:00Z)" in out, out


def test_every_fraction_is_printed_with_the_population_it_divides_by(tmp_path: Path) -> None:
    """Five defensible adoption fractions come out of one lake; the page may not print just one.

    The numbers here are the shape of the real ones: the same numerator over four populations
    spans an order of magnitude, and a bare `adoption: 13%` is a sentence a reader completes for
    themselves -- usually with "of lanes", which this never measured.
    """
    scoped_row = {
        **_receipt("make tests FILES=a.py WHY=x", lane="scoped"),
        "kit": "quick",
        "cmd": "uv run python scripts/quick.py make tests FILES=a.py",
    }
    path = lake(
        tmp_path,
        [_receipt("uv run pytest harness/tests -q", lane="bare-a") for _ in range(9)],
        [_receipt("uv run pytest harness/tests -q", lane="bare-b") for _ in range(9)],
        [scoped_row],
    )

    _code, out, _err = _run(["--path", str(path)])

    assert "fractions, each with the population it is a fraction of:" in out, out
    assert "scoped invocations / invocations" in out, out
    assert "scoped sessions / all sessions in the window" in out, out
    assert "scoped sessions / sessions with a corroborated kit" in out, out
    assert "sessions with a corroborated kit / all sessions" in out, out
    assert "1 of 3" in out, out  # sessions, the widest population here
    assert "a self-selected population, not a fleet" in out, out


def test_the_three_bytes_states_are_printed_apart(tmp_path: Path) -> None:
    """`0 measured` was the same sentence for "no field", "null" and "measured" -- so say which."""
    path = lake(
        tmp_path,
        [
            {**_receipt("make tests FILES=a.py", lane="a"), "bytes_out": 40},
            {**_receipt("make tests FILES=b.py", lane="b"), "bytes_out": None},
            _receipt("make tests FILES=c.py", lane="c"),  # the field does not exist at all
        ],
    )

    _code, out, _err = _run(["--path", str(path)])

    assert "bytes_out: 1 measured · 1 unmeasurable (null: a terminal or a pipe) · 1" in out, out


# --- the committed sample: a fresh clone reproduces a fraction, never NOT MEASURED ---------------

SAMPLE_HOME = SCRIPTS.parent / "evidence" / "adoption-sample"
SAMPLE_WINDOW = [
    "--since",
    "2026-12-15T00:00:00Z",
    "--until",
    "2026-12-16T23:59:59Z",
]


def test_the_committed_sample_lake_prints_a_fraction_through_visibility_home(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A fresh clone has no `.cache/` lake, so `make adoption` refuses (exit 2) there.

    `evidence/adoption-sample/receipts.jsonl` is the committed synthetic lake that lets the
    documented command reproduce the page from a clone before anything ran under the guard. The
    path comes from `VISIBILITY_HOME` (the runs root), never a flag the recipe typed.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(SAMPLE_HOME))
    code, out, err = _run([*SAMPLE_WINDOW])
    assert code == 0, (code, out, err)
    assert "adoption: 1 of 3 sessions used a scoped command (33%)" in out, out
    assert "scoped sessions / all sessions in the window            1 of 3 (33%)" in out, out
    assert "rows: 5 (2026-12-15T09:00:12Z -> 2026-12-15T11:05:10Z)" in out, out
    assert "unparsed: 0 line(s)" in out, out
    assert "window asked: 2026-12-15T00:00:00Z -> 2026-12-16T23:59:59Z" in out, out


def test_the_adoption_page_documents_the_sample_command_and_the_missing_lake() -> None:
    """The page promised `make adoption` but never named the window flags, `VISIBILITY_HOME` or
    that a fresh clone has no lake -- the gap the P1 exit proof hit. Pin all four so the doc, the
    sample and the command cannot drift apart."""
    page = (SCRIPTS.parent / "docs" / "harness" / "ADOPTION.md").read_text(encoding="utf-8")
    assert (
        'VISIBILITY_HOME=evidence/adoption-sample make adoption ADOPTION_ARGS="--since '
        '2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z"'
    ) in page, "the page must carry the literal one-command sample reproduction"
    assert "a fresh clone has no `receipts.jsonl`" in page
    assert "deliberately not `TDT_VISIBILITY_HOME`" in page
    assert '`ADOPTION_ARGS="--since 2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z"`' in page


def test_the_sample_readme_names_the_live_recipe_and_never_the_retired_alias() -> None:
    """The blocker at 94937b7c: the sample README still advertised retired `make lake`, which
    exits 2 (`No rule to make target 'lake'`), so the second copy of the recipe the page pins had
    silently rotted. Pin the README too, so the retired alias cannot reappear in the one file a
    fresh clone reads first."""
    readme = (SAMPLE_HOME / "README.md").read_text(encoding="utf-8")
    assert (
        'VISIBILITY_HOME=evidence/adoption-sample make adoption ADOPTION_ARGS="--since '
        '2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z"'
    ) in readme, "the sample README must carry the live one-command reproduction"
    assert "make lake" not in readme, "retired `make lake` alias must not come back"
