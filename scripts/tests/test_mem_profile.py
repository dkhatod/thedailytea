"""The memory meter's own falsifiers (`scripts/mem_profile.py`).

Memory became a visible cost tonight because a lane was killed at 779 s and 10 GB and
nobody could say which file owned it. This file pins the ways a meter like this lies,
each with a real input rather than a mock of one:

- **an unmeasured file looking cheap.** A missing receipt, an empty one, or a guard that
  wrote no verdict is an *error* (`NoReceipt`), never a zero row. This is the guard the
  brief asks for; the stub-guard test proves the profiler refuses to write a row at all.
- **a kill read as a plain failure.** `KILLED FOR MEMORY … exit 137` and `child failed …
  exit 3` both carry a peak, and the first must not be mistaken for the second: one is
  the cap, the other is a red test.
- **the lake remembering the wrong run.** Re-profiling a file appends a newer row, and
  the reader takes the newest — an old 900 MB row must not outlive a new 40 MB one.

The receipt shapes are pinned twice: literally (so a shape change is a red test, not a
silent zero) and through the real `scripts/memguard.sh` on `true` (so a wording change in
the guard itself is caught here rather than in the next lane's sweep).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import mem_profile  # noqa: E402  # pyrefly: ignore[missing-import] - SCRIPTS on the path
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

REPO = SCRIPTS.parent

# The five verdict shapes scripts/memguard.sh can write. Kept verbatim: a scrape of the
# guard's own output is the only thing that keeps these honest, and the real-guard test
# below fails when the wording moves.
OK = "MEMGUARD: ok: peak 41 MB of cap 512 MB, 12s, exit 0; command: uv run pytest x.py "
FAILED = (
    "MEMGUARD: child failed: peak 208 MB of cap 512 MB, 31s, exit 3; command: uv run pytest x.py "
)
MEMORY = (
    "MEMGUARD: KILLED FOR MEMORY after 42s: peak 10047 MB > cap 10000 MB; exit 137; "
    "command: uv run pytest backend/tests/test_big.py "
)
TIMEOUT = (
    "MEMGUARD: KILLED FOR TIMEOUT after 240s (peak 900 MB); exit 124; command: uv run pytest x.py "
)
TIMEOUT_ABORT = (
    "MEMGUARD: KILLED FOR TIMEOUT after 240s: SIGABRT to process group 4711, grace 5s, then "
    "SIGKILL tree (peak 903 MB); exit 124; command: uv run pytest x.py "
)


def stub_guard(tmp_path: Path, line: str | None) -> Path:
    """A guard that writes exactly `line` to MEMGUARD_RECEIPT and exits 0.

    `line=None` writes nothing: the guard was run, the run was not measured.
    """
    path = tmp_path / "guard.sh"
    body = "#!/bin/sh\n"
    if line is not None:
        body += f'printf "%s\\n" "{line}" >> "$MEMGUARD_RECEIPT"\n'
    path.write_text(body + "exit 0\n")
    path.chmod(0o755)
    return path


def test_a_green_receipt_parses_its_peak_seconds_and_exit() -> None:
    got = mem_profile.parse_receipt(OK + "\n")
    assert (got.peak_mb, got.seconds, got.exit, got.kind) == (41, 12, 0, "ok")


def test_a_red_child_is_measured_not_called_ok() -> None:
    """A failing test is still a measurement: exit 3 with its own peak, kind `failed`."""
    got = mem_profile.parse_receipt(FAILED)
    assert (got.peak_mb, got.seconds, got.exit, got.kind) == (208, 31, 3, "failed")


def test_a_memory_kill_is_not_a_plain_137() -> None:
    got = mem_profile.parse_receipt(MEMORY)
    assert (got.peak_mb, got.seconds, got.exit, got.kind) == (10047, 42, 137, "killed-memory")


@pytest.mark.parametrize("line", [TIMEOUT, TIMEOUT_ABORT], ids=["plain", "sigabrt"])
def test_a_timeout_kill_still_carries_its_peak(line: str) -> None:
    got = mem_profile.parse_receipt(line + "\n")
    assert (got.peak_mb, got.exit, got.kind) == (
        900 if line is TIMEOUT else 903,
        124,
        "killed-timeout",
    )


def test_the_last_verdict_wins_when_a_receipt_holds_two() -> None:
    """A guard appends: a retried file must not be read as its first, cheaper attempt."""
    got = mem_profile.parse_receipt(OK + "\n" + MEMORY + "\n")
    assert got.kind == "killed-memory" and got.peak_mb == 10047


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\n",
        "collected 4 items\n4 passed\n",
        "MEMGUARD: the child's log holds whatever it printed\n",
    ],
    ids=["empty", "blank", "no-guard-line", "explanation-only"],
)
def test_a_missing_receipt_is_an_error_not_a_zero(text: str) -> None:
    with pytest.raises(mem_profile.NoReceipt):
        mem_profile.parse_receipt(text)


def test_a_missing_receipt_file_is_an_error_not_a_zero(tmp_path: Path) -> None:
    with pytest.raises(mem_profile.NoReceipt):
        mem_profile.load_receipt(tmp_path / "absent.receipt")


def test_the_real_guard_writes_a_line_this_parser_reads(tmp_path: Path) -> None:
    """Format drift, caught at the source: the guard's own output, parsed."""
    receipt = tmp_path / "real.receipt"
    # Through the shared primitive, not a raw runner: the ratchet in
    # harness/tests/test_primitive_duplication.py is about one owner per primitive, and a test is
    # not exempt from it (it caught this file on the night it was written).
    done = proc.run(
        (str(mem_profile.GUARD), "512", "30", "true"),
        env={
            "MEMGUARD_RECEIPT": str(receipt),
            "MEMGUARD_QUIET": "1",
            # Do not queue for a core: this test reads the guard's receipt line, and the capacity
            # wait is load-dependent (41 s idle; over the 30 s cap under a full land-suite run).
            "MEMGUARD_CAPACITY": "0",
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        },
        timeout=60,
    )
    assert done.code == 0, done.stderr
    got = mem_profile.load_receipt(receipt)
    # `true` can finish inside one 0.5 s sample, so its honest peak is 0 MB: a measured
    # zero, not an unmeasured hole. The end-to-end test below is what proves a real peak.
    assert (got.exit, got.kind) == (0, "ok") and got.peak_mb >= 0


def test_an_unmeasured_file_writes_no_row_and_exits_2(tmp_path: Path) -> None:
    lake = tmp_path / "memory.jsonl"
    rc = mem_profile.main(
        [
            "--guard",
            str(stub_guard(tmp_path, None)),
            "backend/tests/test_account.py",
            "--lake",
            str(lake),
            "--log-dir",
            str(tmp_path),
        ]
    )
    assert rc == 2
    assert not lake.exists() or lake.read_text() == ""


def test_the_newest_row_for_a_file_wins(tmp_path: Path) -> None:
    lake = tmp_path / "memory.jsonl"
    old = mem_profile.Row("a.py", 900, 60.0, 0, "aaa1111", "2026-01-01T00:00:00Z")
    new = mem_profile.Row("a.py", 40, 3.0, 0, "bbb2222", "2026-01-02T00:00:00Z")
    mem_profile.append_lake(lake, old)
    mem_profile.append_lake(lake, new)
    assert mem_profile.read_lake(lake)["a.py"] == new


def test_every_shard_together_covers_each_file_exactly_once() -> None:
    files = [f"f{i}.py" for i in range(7)]
    parts = [mem_profile.shard(files, i, 3) for i in (1, 2, 3)]
    assert sorted(f for part in parts for f in part) == sorted(files)
    assert all(len(part) == len(set(part)) for part in parts)


def test_the_report_ranks_by_peak_and_says_the_sum_is_not_a_peak(tmp_path: Path) -> None:
    rows = [
        mem_profile.Row("small.py", 100, 2.0, 0, "aaa1111", "2026-01-01T00:00:00Z"),
        mem_profile.Row("big.py", 900, 90.0, 0, "aaa1111", "2026-01-01T00:00:00Z"),
        mem_profile.Row("mid.py", 300, 30.0, 1, "aaa1111", "2026-01-01T00:00:00Z"),
    ]
    text = mem_profile.render_report(rows)
    order = [text.index(n) for n in ("big.py", "mid.py", "small.py")]
    assert order == sorted(order)
    assert "not a peak" in text and "1300" in text.replace(",", "")


def test_one_real_file_is_measured_end_to_end(tmp_path: Path) -> None:
    """The whole pipeline on real material: real guard, real pytest, real lake row."""
    test_file = tmp_path / "test_tiny.py"
    test_file.write_text("def test_it_runs():\n    assert 1 + 1 == 2\n")
    lake = tmp_path / "memory.jsonl"
    rc = mem_profile.main(
        [
            str(test_file),
            "--cap-mb",
            "2048",
            "--cap-s",
            "120",
            "--lake",
            str(lake),
            "--log-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    row = mem_profile.read_lake(lake)[str(test_file)]
    assert row.exit == 0 and row.peak_mb > 0 and row.seconds > 0


def test_a_selection_that_matches_nothing_is_an_error_not_a_report(tmp_path: Path) -> None:
    """A typo in FILES must not fall through to the lake report and look like a green map."""
    lake = tmp_path / "memory.jsonl"
    lake.write_text(
        '{"file": "a.py", "peak_mb": 5, "seconds": 1.0, "exit": 0, "commit": "c", "ts": "t"}\n'
    )
    rc = mem_profile.main(["backend/tests/test_does_not_exist.py", "--lake", str(lake)])
    assert rc == 2
