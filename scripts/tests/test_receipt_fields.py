"""What the row says about the run: the fields a lake question is asked with, written once.

`test_memguard.py` is what a *kill* says; this is what an ordinary row says about itself. Split at
the size budget, not at a whim -- and split on the seam the receipt already has: the guard writes
`class` (what kind of run) and `bytes_out` (what the child printed) at the call site, because no
later reader can know either. `bytes_out` is a measurement, so the shapes it must not lie about get
a test each: a redirected child (a real number), a piped child (null, never zero), and a caller that
names the class (its word wins over the queue's measured fallback).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / "scripts" / "memguard.sh"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness.core import proc  # noqa: E402 - after REPO  # pyrefly: ignore[missing-import]
from memguard_support import run  # noqa: E402 - the guard invocation, one owner


def test_a_row_says_what_the_child_printed_and_what_kind_of_run_it_was(tmp_path: Path) -> None:
    """`bytes_out` and `class`: the two fields the lake's adoption question is asked with.

    `bytes_out` is *measured on the stream the child wrote to* -- the redirect target's growth,
    read through a copy of fd 1 -- so a run whose stdout is a file says how many bytes landed
    there. The number below is the child's own 5, not the length of its command line: a row that
    inferred "it printed something" from the argv would answer a different question.
    """
    rows = tmp_path / "runs" / "receipts.jsonl"
    out = tmp_path / "child.log"
    env = {
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    done = proc.run(
        ["sh", "-c", f'exec sh {GUARD} 512 30 sh -c "printf hello" > {out}'], env=env, timeout=60
    )
    assert done.code == 0, done.stderr
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["bytes_out"] == 5, row
    assert row["class"] == "lane", row  # nothing named a class and the queue held no gate rung
    assert out.read_bytes() == b"hello", out.read_bytes()  # the child's own stream is untouched


def test_gnu_stat_follows_the_symlinked_fd_or_bytes_out_is_the_link_length(
    tmp_path: Path,
) -> None:
    """On Linux `/dev/fd/8` is a symlink and GNU `stat` does not follow it without `-L`.

    macOS's `/dev/fd` is not a symlink and BSD `stat -f%z` answers first, so the GNU fallback only
    runs where `-f%z` does not exist. The shim below plays GNU `stat` for the one path the guard
    measures: `-f` is refused, `-c%s` is lstat (the length of the target path, never the file's
    bytes) and `-Lc%s` follows the link to the redirect target's size.
    """
    out = tmp_path / "child.log"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stat = bin_dir / "stat"
    stat.write_text(
        "#!/bin/sh\n"
        'case "$1" in\n'
        '  -f*) echo "stat: cannot read file system information" >&2; exit 1 ;;\n'
        '  -c%s) printf %s "${#FD_TARGET}"; exit 0 ;;\n'
        '  -Lc%s) wc -c < "$FD_TARGET" | tr -d " "; exit 0 ;;\n'
        "esac\n"
        "exit 1\n",
        encoding="utf-8",
    )
    stat.chmod(0o755)
    rows = tmp_path / "runs" / "receipts.jsonl"
    env = {
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_QUIET": "1",
        "FD_TARGET": str(out),
        "PATH": f"{bin_dir}:/usr/bin:/bin:/usr/sbin:/sbin",
    }
    done = proc.run(
        ["sh", "-c", f'exec sh {GUARD} 512 30 sh -c "printf hello" > {out}'], env=env, timeout=60
    )
    assert done.code == 0, done.stderr
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["bytes_out"] == 5, row


def test_bytes_out_is_null_when_the_stream_cannot_be_measured_and_never_zero(
    tmp_path: Path,
) -> None:
    """A piped child (`| tail`, a CI step) is unmeasurable here, and `0` would be a lie.

    The guard may not wrap the child's stdout to count it: a pipe changes what the child sees, and
    a guard that changes its child's buffering reports on a tree nobody has. So the row says null
    -- which the page counts as *not measured* -- rather than the zero a reader would read as
    "printed nothing".
    """
    receipt = tmp_path / "receipt.txt"
    rows = tmp_path / "runs" / "receipts.jsonl"
    rc, written = run(["512", "30", "sh", "-c", "printf hello"], receipt, rows=rows)
    assert rc == 0, written  # `run` captures stdout, i.e. a pipe: the unmeasurable shape
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["bytes_out"] is None, row


def test_a_caller_that_names_the_class_gets_it_and_the_gate_rung_answers_without_one(
    tmp_path: Path,
) -> None:
    """`class` is written, not derived twice: `MEMGUARD_CLASS` wins, else the measured gate rung."""
    receipt = tmp_path / "receipt.txt"
    rows = tmp_path / "runs" / "receipts.jsonl"
    rc, written = run(
        ["512", "30", "true"], receipt, rows=rows, timeout_env={"MEMGUARD_CLASS": "review"}
    )
    assert rc == 0, written
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["class"] == "review", row
