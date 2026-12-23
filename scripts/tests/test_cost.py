"""The cost oracle's own falsifiers (`scripts/cost.py`).

The tool answers "what will this command cost me, before I start it?" out of two
records that already exist: `memory.jsonl` (peak MB and sequential seconds, per file,
from `scripts/mem_profile.py`) and the visibility lake (per-file duration, per run). A joiner of
two records can lie in exactly four ways, and each one is a test here with real input:

- **an unknown file looking cheap.** A file with no row anywhere prints `UNKNOWN` and
  `? MB`, never `0`: the lie class this repository spent a night removing. This is the
  guard the brief asks for.
- **measuring nothing and exiting green.** A missing memory lake is exit 2 — the tool
  measured nothing, so it cannot answer — and so is a command it cannot resolve.
- **a command quietly narrowed.** `mem_profile.resolve` drops a spec that matches no
  file and says nothing; `cost.py` must name it instead. `-k` keeps the files and says
  the answer is an upper bound rather than refusing to answer at all.
- **two clocks blended.** The memory seconds are sequential and guard-timed; the lake's
  `total_ms` is contended parallel wall clock. Both are printed, neither is averaged.

The lake tests build a real DuckDB with the two tables the join uses, so the SQL itself
runs instead of being mocked; the file paths are the real ones `scripts/mem_profile.py` measured.
"""

from __future__ import annotations

import datetime as dt
import re
import sys
import time
from datetime import UTC
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import cost  # noqa: E402  # pyrefly: ignore[missing-import]
import peak  # noqa: E402  # pyrefly: ignore[missing-import]

REPO = SCRIPTS.parent
# The two files `scripts/mem_profile.py` really measured (`.cache/tdt-visibility/memory.jsonl`).
CHEAP = "backend/tests/test_config.py"
ALSO_CHEAP = "backend/tests/test_job_queue.py"
# Real, present, and (on today's lake) with no memory row: the unknown-file case.
NO_ROW = "backend/tests/test_default_paper.py"


def memory_lake(tmp_path: Path, *rows: str) -> Path:
    """A memory lake holding exactly `rows`, in append order."""
    path = tmp_path / "memory.jsonl"
    path.write_text("".join(line + "\n" for line in rows))
    return path


def row(file: str, peak_mb: int, seconds: float, commit: str = "2a0d8675") -> str:
    return (
        f'{{"commit": "{commit}", "exit": 0, "file": "{file}", "peak_mb": {peak_mb}, '
        f'"seconds": {seconds}, "ts": "2026-12-14T02:27:08Z"}}'
    )


def lake_at(tmp_path: Path, *files: str) -> Path:
    """A real lake with the two tables the duration join reads, and rows for `files`."""
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "visibility.duckdb"
    conn = duckdb.connect(str(path))
    conn.execute("create table runs (run_id varchar, started_at timestamp, stage varchar)")
    conn.execute(
        "create table test_results (run_id varchar, file varchar, nodeid varchar, total_ms bigint)"
    )
    conn.execute("insert into runs values ('r1', '2026-12-14 03:00:00', 'pytest')")
    for name in files:
        conn.execute(
            "insert into test_results values ('r1', ?, ?, 1000)", [name, name + "::test_a"]
        )
        conn.execute(
            "insert into test_results values ('r1', ?, ?, 2000)", [name, name + "::test_b"]
        )
    conn.close()
    return path


def row_line(text: str, name: str) -> str:
    """The table row for `name` -- not the `cost of:` header or the `not known (never 0)` line.

    Both quote the file name, and both carry digits that are not this file's price; only a
    row ending in its state is the row.
    """
    return next(
        line
        for line in text.splitlines()
        if name in line and line.rstrip().endswith(("KNOWN", "PARTIAL", "UNKNOWN"))
    )


def run(*argv: str) -> int:
    """One invocation of the tool, as the reader sees it: the exit code (stdout via capsys)."""
    return cost.main(list(argv))


# --- 1. the lie class: an unmeasured file is unknown, never zero -----------------------


def test_an_unknown_file_is_never_zero(tmp_path, capsys):
    """A file with no memory row and no lake row must not print 0 MB or 0.0 s.

    The whole point of the tool: a lane that reads 0 for an unmeasured file believes
    it and starts a 10 GB run.
    """
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    code = run(
        "--memory", str(mem), "--lake", str(tmp_path / "none.duckdb"), "--", "pytest", CHEAP, NO_ROW
    )
    text = capsys.readouterr().out
    assert NO_ROW in text, text
    unknown_line = row_line(text, NO_ROW)
    assert "UNKNOWN" in unknown_line, unknown_line
    # Not just "0 MB": the numeric cells before the file name must contain no digit at all,
    # or a bare `0` (which a lane reads as free) slips through.
    cells = unknown_line.split(NO_ROW)[0]
    assert not any(char.isdigit() for char in cells), f"a number beside an unknown file: {cells!r}"
    assert code == 1
    assert "?" in unknown_line


def test_missing_memory_lake_exits_2(tmp_path, capsys):
    """No lake at all: the tool measured nothing, so it answers with an exit code, not a 0."""
    code = run(
        "--memory",
        str(tmp_path / "absent.jsonl"),
        "--lake",
        str(tmp_path / "absent.duckdb"),
        "--",
        "pytest",
        CHEAP,
    )
    text = capsys.readouterr()
    assert code == 2
    assert "0 MB" not in text.out + text.err
    assert "unknown" in (text.out + text.err).lower()


# --- 2. resolution: what a command expands to, and what it refuses --------------------


def test_directory_expands_to_test_files():
    sel = cost.clarify(["pytest", "backend/tests/test_config.py", "backend/tests"])
    assert CHEAP in sel.files
    # A directory expands by name (`test_*.py`), never by collecting: that would pay the
    # memory the tool is about to price.
    assert all(Path(f).name.startswith("test_") for f in sel.files)
    assert sel.files == sorted(sel.files)
    assert sel.reason == ""


def test_a_missing_path_is_named_not_dropped():
    """`mem_profile.resolve` drops an unmatched spec silently. That is not allowed here."""
    sel = cost.clarify(["pytest", "backend/tests/nope_missing.py", CHEAP])
    assert "backend/tests/nope_missing.py" in sel.missing
    assert CHEAP in sel.files


def test_k_is_an_upper_bound_not_a_refusal():
    """`-k` cannot be resolved without collecting, so the price is a labelled upper bound."""
    sel = cost.clarify(["pytest", "backend/tests", "-k", "test_config"])
    assert sel.reason == ""
    assert any("-k" in caveat and "upper bound" in caveat for caveat in sel.caveats)


def test_a_node_id_prices_its_whole_file():
    sel = cost.clarify(["pytest", CHEAP + "::test_x"])
    assert CHEAP in sel.files
    assert any("upper bound" in caveat for caveat in sel.caveats)


def test_not_a_pytest_command_refuses_and_points_at_explain(capsys):
    code = run("--", "make", "verify-fast")
    text = capsys.readouterr()
    assert code == 2
    assert "make explain" in text.err
    assert "pytest" in text.err


def test_no_path_uses_testpaths_not_everything():
    """`pytest` with no paths runs pyproject's `testpaths`, not the whole repository."""
    sel = cost.clarify(["pytest"])
    assert sel.files and all(f.startswith("backend/tests/") for f in sel.files), sel.files[:3]


# --- 3. the exit table ---------------------------------------------------------------


def test_all_known_exits_0(tmp_path, capsys):
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3), row(ALSO_CHEAP, 238, 1.7))
    code = run(
        "--memory",
        str(mem),
        "--lake",
        str(tmp_path / "none.duckdb"),
        "--",
        "pytest",
        CHEAP,
        ALSO_CHEAP,
    )
    text = capsys.readouterr().out
    assert code == 0
    assert "239" in text and "2.3" in text
    assert "0 unknown" in text


def test_partial_is_exit_1_with_a_known_duration(tmp_path, capsys):
    """The lake knows the time and the memory lake does not know the peak: exit 1, `? MB`."""
    lake = lake_at(tmp_path, NO_ROW)
    code = run(
        "--memory", str(tmp_path / "absent.jsonl"), "--lake", str(lake), "--", "pytest", NO_ROW
    )
    text = capsys.readouterr().out
    assert code == 1
    line = row_line(text, NO_ROW)
    assert "?" in line, line
    assert "3.0" in line, line  # 1000 ms + 2000 ms, in seconds, from the real SQL sum
    assert "partial" in text
    # A duration IS known, so the block must not claim otherwise (seen on real data: a row with
    # 1.0 s beside "no memory row and no lake duration").
    assert "nothing known: no memory row and no lake duration" not in text
    # And its age comes from the lake's `started_at`, which is not the memory lake's format.
    assert re.search(rf"\d\.\d\s+{re.escape(NO_ROW)}", line), line


def test_two_clocks_are_printed_and_never_averaged(tmp_path, capsys, monkeypatch):
    """Memory says 2.0 s, the lake says 30.0 s: print both, and no number between them."""
    # The age column is a real-clock float against the fixture's fixed ts (2.5 days today) and
    # collides with the forbidden strings; age is another test's subject, so pin it here.
    monkeypatch.setattr(cost, "_age_days", lambda stamp, now: "0.0")
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.0))
    lake = lake_at(tmp_path, CHEAP)  # 3000 ms
    code = run("--memory", str(mem), "--lake", str(lake), "--", "pytest", CHEAP)
    text = capsys.readouterr().out
    assert code == 0
    line = row_line(text, CHEAP)
    assert "2.0" in line and "3.0" in line, line
    # Two columns, each the measurement it names: peak MB, mem s, lake s, tests, age d, file.
    cells = line.split()
    assert cells[1] == "2.0" and cells[2] == "3.0", f"two clocks, two columns: {line}"
    for blended in ("2.5", "5.0", "1.5"):
        assert blended not in text, f"a blended clock {blended} appeared: {line}"
    assert "average" in text or "never" in text


def test_seconds_without_the_lake_still_answer(tmp_path, capsys):
    """The common case today: a memory row, no lake row. Not partial, not unknown."""
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    code = run("--memory", str(mem), "--lake", str(tmp_path / "none.duckdb"), "--", "pytest", CHEAP)
    assert code == 0


# --- 3b. the clock says what load it was read under ----------------------------------


@pytest.fixture(autouse=True)
def steady_load(monkeypatch):
    """A fixed machine load for every test here.

    The real load is printed on the clock line, so a test that pinned no load would read the
    machine's mood into its assertions -- and `test_two_clocks_are_printed_and_never_averaged`
    forbids the strings `2.5`, `5.0` and `1.5`, which a real load average prints. Pinned, the
    load is a parameter of the test, not of the machine.
    """
    monkeypatch.setattr(cost, "machine_load", lambda: cost.Load(2.0, 1.0, 0.5, 8))


@pytest.fixture(autouse=True)
def steady_clock(monkeypatch):
    """A pinned wall clock for every test here, for the same reason as `steady_load`.

    The fixture rows are dated 2026-12-14 and the tool prints each row's age in days, so the
    age column is the calendar: two days later it reads `2.5`, which `test_two_clocks_...`
    forbids as a blended clock even though it is the age of the row. Pinned one day after the
    fixture, the age column is a parameter of the test and never the day it ran.
    """

    class Fixed(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 15, 3, 0, 0, tzinfo=tz or UTC)

    monkeypatch.setattr(cost, "datetime", Fixed)


def test_the_clock_line_carries_the_machine_load(tmp_path, capsys):
    """0.40 s at load 7 and 11 s at load 33 for the same command: a wall clock with no load is a
    number the reader cannot compare with anything, including their own earlier run."""
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    code = run("--memory", str(mem), "--lake", str(tmp_path / "none.duckdb"), "--", "pytest", CHEAP)
    text = capsys.readouterr().out
    clock = next(line for line in text.splitlines() if line.startswith("time:"))
    assert code == 0
    assert "load 2.0 1.0 0.5 on 8 cores" in clock, f"the clock must carry its load: {clock!r}"


def test_load_above_the_core_count_says_the_clock_is_not_quotable(tmp_path, capsys, monkeypatch):
    """Load 33 on 18 cores is more runnable work than the machine has cores: the same command
    read 0.40 s at load 7. The number is contention, and the tool has to say so."""
    monkeypatch.setattr(cost, "machine_load", lambda: cost.Load(33.0, 30.0, 20.0, 18))
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    run("--memory", str(mem), "--lake", str(tmp_path / "none.duckdb"), "--", "pytest", CHEAP)
    text = capsys.readouterr().out
    assert "not quotable" in text, f"a contended clock must be named as one: {text!r}"
    assert "33.0 on 18 cores" in text


def test_a_quiet_machine_prints_no_unquotable_warning(tmp_path, capsys):
    """The warning is a fact about this reading, not decoration: below the core count, absent."""
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    run("--memory", str(mem), "--lake", str(tmp_path / "none.duckdb"), "--", "pytest", CHEAP)
    assert "not quotable" not in capsys.readouterr().out


def test_a_platform_without_a_load_average_says_so(tmp_path, capsys, monkeypatch):
    """Nothing measured is never green and never silent: no getloadavg is a fact to print."""
    monkeypatch.setattr(cost, "machine_load", lambda: None)
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    run("--memory", str(mem), "--lake", str(tmp_path / "none.duckdb"), "--", "pytest", CHEAP)
    text = capsys.readouterr().out
    assert "load NOT MEASURED" in text


# --- 4. the tool's own cost, and its recording argv ----------------------------------


def test_the_estimate_is_under_a_second(tmp_path):
    """It exists to save minutes, so one use must be far below one second."""
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    started = time.monotonic()
    code = cost.main(
        ["--memory", str(mem), "--lake", str(tmp_path / "none.duckdb"), "--", "pytest", CHEAP]
    )
    elapsed = time.monotonic() - started
    assert code == 0
    assert elapsed < 1.0, f"{elapsed:.2f}s: a cost oracle slower than a second is a ritual"


def test_the_unknown_list_is_capped_but_counted(tmp_path, capsys):
    """500 unknowns must not print 500 names; the count stands in, and the rows are above."""
    missing = [f"backend/tests/test_gone_{n:02d}.py" for n in range(14)]
    code = run(
        "--memory",
        str(memory_lake(tmp_path)),
        "--lake",
        str(tmp_path / "x.duckdb"),
        "--",
        "pytest",
        *missing,
    )
    text = capsys.readouterr().out
    assert code == 2
    line = next(line for line in text.splitlines() if line.startswith("not known"))
    assert "... and 4 more" in line, line
    assert line.count("test_gone_") == 10, line


def test_record_argv_delegates_to_the_profiler():
    """`--record` must not re-implement the guard: it hands the files to `mem_profile`."""
    argv = cost.record_argv([CHEAP], cap_mb=3072, cap_s=240, extras=("-m", "not slow"))
    assert argv[:1] == [CHEAP]
    assert "--cap-mb" in argv and "3072" in argv
    assert argv[argv.index("--extra") :] == ["--extra", "-m", "--extra", "not slow"]


# --- 5. the memory question: will this be killed, not only how long ---------------------
# Why this section exists: a lane read `cost.py`, understood it, and declined to use it --
# "it models the clock while the risk was memory". Both numbers come from the same recorded
# rows, so the answer a lane needs is one line: does this die under the cap I am about to use?


def priced(
    capsys, memory: Path, *command: str, cost_flags: tuple[str, ...] = ()
) -> tuple[int, str]:
    """One run against a synthetic memory lake and no visibility lake: (exit code, stdout).

    `cost_flags` go before the `--` (the tool's own); `command` after it (pytest's selection).
    """
    code = run(
        "--memory",
        str(memory),
        "--lake",
        str(memory.parent / "none.duckdb"),
        *cost_flags,
        "--",
        "pytest",
        *command,
    )
    return code, capsys.readouterr().out


def test_a_recorded_peak_says_when_it_was_measured(tmp_path, capsys):
    """A peak is a measurement with a date, not a property of the file. Say which."""
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    code, text = priced(capsys, mem, CHEAP)
    assert code == 0
    assert "peak: 239 MB (measured 2026-12-14T02:27:08Z)" in text, text


def test_an_unmeasured_peak_is_a_question_mark_never_zero(tmp_path, capsys):
    """The batch ceiling may not read as a ceiling over a file nobody measured."""
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3))
    code, text = priced(capsys, mem, CHEAP, NO_ROW)
    assert code == 1
    line = next(line for line in text.splitlines() if "? (unmeasured)" in line)
    assert "1 of 2" in line, line
    assert "peak: 0 MB" not in text and "0 MB (measured" not in text, text


def test_a_peak_below_the_guard_sample_is_unmeasured_not_zero(tmp_path, capsys):
    """A row from a child shorter than the guard's 0.5 s sample records 0 MB: that is unknown."""
    mem = memory_lake(tmp_path, row(CHEAP, 0, 0.3))
    _, text = priced(capsys, mem, CHEAP, cost_flags=("--cap", "2000"))
    assert "0 MB (measured" not in text, text
    assert "? (unmeasured)" in text, text
    assert "cap: unknown at 2000 MB" in text, text


def test_a_cap_says_the_selection_fits(tmp_path, capsys):
    """The question a lane actually asks: does this die under the cap I am about to use?"""
    code, text = priced(
        capsys, memory_lake(tmp_path, row(CHEAP, 239, 2.3)), CHEAP, cost_flags=("--cap", "2000")
    )
    assert code == 0
    assert "cap: fits at 2000 MB" in text, text


def test_a_cap_says_the_selection_would_be_killed(tmp_path, capsys):
    """239 MB alone against a 200 MB cap: the kill is certain, and it is not a test failure."""
    code, text = priced(
        capsys, memory_lake(tmp_path, row(CHEAP, 239, 2.3)), CHEAP, cost_flags=("--cap", "200")
    )
    assert code == 0, "a kill verdict is not a gate: the exit code stays the estimate's"
    line = next(line for line in text.splitlines() if "would be killed" in line)
    assert "cap: would be killed at 200 MB" in line and "239 MB" in line, line


def test_a_cap_is_unknown_when_one_file_has_no_peak(tmp_path, capsys):
    """One unpriced file can be the one that dies, so no verdict may be claimed for the set."""
    code, text = priced(
        capsys,
        memory_lake(tmp_path, row(CHEAP, 239, 2.3)),
        CHEAP,
        NO_ROW,
        cost_flags=("--cap", "2000"),
    )
    assert code == 1
    line = next(line for line in text.splitlines() if line.startswith("cap:"))
    assert "cap: unknown at 2000 MB" in line, line
    assert "no recorded peak for 1 of 2 file(s)" in line, line


def test_the_batch_bound_says_peaks_accumulate_in_one_worker(tmp_path, capsys):
    """Two files in one process compose: 477 MB of rows less one 230 MB interpreter."""
    mem = memory_lake(tmp_path, row(CHEAP, 239, 2.3), row(ALSO_CHEAP, 238, 1.7))
    code, text = priced(capsys, mem, CHEAP, ALSO_CHEAP)
    assert code == 0
    line = next(line for line in text.splitlines() if line.startswith("peak:"))
    assert "at most 247 MB" in line, line
    assert "accumulate" in line and "477" in line and "230" in line, line


def test_workers_divide_the_bound_because_the_guard_kills_one_process(tmp_path, capsys):
    """`-n 2` over four 1 000 MB files: two files per worker, so 2 000 - 230 = 1 770 MB each."""
    flat = [CHEAP, ALSO_CHEAP, NO_ROW, "backend/tests/test_account.py"]
    mem = memory_lake(tmp_path, *[row(name, 1000, 10.0) for name in flat])
    code, text = priced(capsys, mem, "-n", "2", *flat)  # pytest's flags: after the `--`
    assert code == 0
    line = next(line for line in text.splitlines() if line.startswith("peak:"))
    assert "at most 1770 MB" in line and "per worker" in line, line
    assert "estimated" in line, line


def test_no_cap_still_names_the_question_but_answers_only_the_clock(tmp_path, capsys):
    """Additive: without `--cap` there is no verdict, and the time line is the one it was."""
    code, text = priced(capsys, memory_lake(tmp_path, row(CHEAP, 239, 2.3)), CHEAP)
    assert code == 0
    assert "cap: not asked" in text, text
    assert "cap: fits" not in text and "cap: would be killed" not in text, text
    assert "time: 2.3 s over 1 known file(s), sequential and guard-timed" in text, text


def test_an_unknown_worker_count_is_not_divided_by_a_guess():
    """`-n auto` cannot say how many workers, so the bound stays the whole selection's.

    Conservative on purpose: dividing by a guessed count would print a number nobody measured,
    and the floor (the largest single file) is what settles a kill either way.
    """
    rows = [(1000, "2026-12-14T02:27:08Z"), (1000, "2026-12-14T02:27:08Z")]
    assert peak.demand_of(rows, ["-n", "auto"], 2) == peak.demand_of(rows, [], 2)


def test_committed_baseline_prices_a_file_with_no_local_row(tmp_path, capsys):
    baseline = tmp_path / "baseline.jsonl"
    baseline.write_text(row(CHEAP, 241, 3.0) + "\n")
    code = run(
        "--memory",
        str(tmp_path / "absent.jsonl"),
        "--baseline",
        str(baseline),
        "--lake",
        str(tmp_path / "none.duckdb"),
        "--cap",
        "1200",
        "--",
        "pytest",
        CHEAP,
    )
    text = capsys.readouterr().out
    assert code == 0
    assert "241" in row_line(text, CHEAP)
    assert "cap: fits at 1200 MB" in text


def test_a_newer_local_row_wins_over_the_committed_baseline(tmp_path, capsys):
    baseline = tmp_path / "baseline.jsonl"
    baseline.write_text(row(CHEAP, 999, 9.0) + "\n")
    newer = (
        f'{{"commit": "x", "exit": 0, "file": "{CHEAP}", "peak_mb": 241, '
        '"seconds": 3.0, "ts": "2026-12-20T00:00:00Z"}'
    )
    mem = memory_lake(tmp_path, newer)
    code = run(
        "--memory",
        str(mem),
        "--baseline",
        str(baseline),
        "--lake",
        str(tmp_path / "none.duckdb"),
        "--",
        "pytest",
        CHEAP,
    )
    text = capsys.readouterr().out
    assert code == 0
    line = row_line(text, CHEAP)
    assert "241" in line and "999" not in line


def test_the_committed_baseline_matches_the_heavy_markers():
    """A moved/missing test or a dropped marker fails here until the baseline or marker moves."""
    rows = cost.memory_history(Path("/nonexistent-memory.jsonl"))
    assert rows
    heavy = re.compile(
        r"pytestmark\s*=\s*(?:\[[^\]]*pytest\.mark\.heavy|pytest\.mark\.heavy)"
    )
    slow = re.compile(r"pytestmark\s*=\s*(?:\[[^\]]*pytest\.mark\.slow|pytest\.mark\.slow)")
    for name in rows:
        path = REPO / name
        assert path.is_file(), f"baseline row for a missing test: {name}"
        assert heavy.search(path.read_text()), f"baseline row without a heavy marker: {name}"
    marked = {
        str(path.relative_to(REPO))
        for path in (REPO / "backend/tests").glob("test_*.py")
        if heavy.search(path.read_text())
    }
    slow_heavy = {
        str(path.relative_to(REPO))
        for path in (REPO / "backend/tests").glob("test_*.py")
        if slow.search(path.read_text())
    }
    assert marked - slow_heavy <= set(rows), (
        f"heavy tests with no recorded peak: {sorted(marked - slow_heavy - set(rows))}"
    )
