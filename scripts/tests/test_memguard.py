"""A guard that kills silently teaches people to distrust exit codes.

Three separate lanes saw exit 137 or 124 with an empty log and had to guess whether the memory cap,
the timeout, the shell or their own mangled command killed them: one of them wrote a paragraph of
speculation into its transcript, which is exactly the cost this file prevents. So the guard proves:

- every run leaves one line carrying the verdict, the peak, the cap and the exit code;
- that line goes to `MEMGUARD_RECEIPT` as well as stderr, because a redirected child log is the
  only thing a lane greps afterwards;
- a memory kill says "KILLED FOR MEMORY" and exits 137; a timeout says "KILLED FOR TIMEOUT" and
  exits 124 -- two different accidents that were both reported as "exit 137, nothing printed";
- the child's own exit code passes through unchanged (a red test is still red, not 137).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / "scripts" / "memguard.sh"
sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402 - after REPO  # pyrefly: ignore[missing-import]


def run(
    guard_args: list[str],
    receipt: Path,
    timeout_env: dict[str, str] | None = None,
    rows: Path | None = None,
    cwd: Path | None = None,
) -> tuple[int, str]:
    env = {
        "MEMGUARD_RECEIPT": str(receipt),
        # The JSON run row is on by default, and a test run is not a lane's suite run: point it at
        # the test's own tmp dir so the shared lake never gains a `true` at 0 MB.
        "MEMGUARD_RECEIPTS": str(rows or receipt.with_suffix(".jsonl")),
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    if timeout_env:
        env.update(timeout_env)
    done = proc.run(
        ["sh", str(GUARD), *guard_args],
        env=env,
        cwd=cwd,
        timeout=60,
    )
    written = receipt.read_text() if receipt.exists() else ""
    return done.code, written


def test_a_green_run_leaves_a_receipt_with_its_peak_and_exit(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "30", "true"], receipt)
    assert rc == 0, written
    assert "exit 0" in written and "peak" in written and "cap 256 MB" in written
    # A pointer on every receipt is a banner nobody reads: only a cap kill names the next command.
    assert "next:" not in written


def test_the_child_exit_code_passes_through_so_a_red_test_stays_red(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "30", "sh", "-c", "exit 3"], receipt)
    assert rc == 3, written
    assert "exit 3" in written


def test_a_memory_kill_names_memory_not_a_generic_137(tmp_path: Path) -> None:
    """The finding, 13 Dec: exit 137 with an empty log, and a lane guessing in its transcript."""
    receipt = tmp_path / "receipt.txt"
    hog = (
        "import time; blob = []; "
        "[blob.append(bytearray(40 * 1024 * 1024)) or time.sleep(0.05) for _ in range(40)]"
    )
    rc, written = run(["64", "60", "python3", "-c", hog], receipt)
    assert rc == 137, (rc, written)
    assert "KILLED FOR MEMORY" in written
    assert "cap 64 MB" in written
    assert "137" in written
    # The kill said what happened; a lane also needs what to type now (hints.md, section 2).
    assert "next: make cost" in written


def test_a_timeout_names_timeout_and_exits_124(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "1", "sleep", "30"], receipt)
    assert rc == 124, (rc, written)
    assert "KILLED FOR TIMEOUT" in written
    assert "124" in written
    # A timeout is not a cap: its own message says what to do, and the cost line would mislead.
    assert "next: make cost" not in written


def test_bad_usage_is_rejected_rather_than_guessing(tmp_path: Path) -> None:
    done = proc.run(
        ["sh", str(GUARD), "--abort-on-timeout=abc", "256", "10", "true"],
        timeout=60,
    )
    assert done.code == 2
    assert "bad grace" in done.stderr


@pytest.mark.parametrize("guard", [GUARD])
def test_the_guard_is_tracked_because_a_fresh_clone_must_have_it(guard: Path) -> None:
    """It lived under gitignored `harness-local/`, so every new agent re-invented `timeout`."""
    tracked = proc.run(
        ["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(guard.relative_to(REPO))],
    )
    assert tracked.code == 0, tracked.stderr


def test_every_run_leaves_one_json_row_with_peak_seconds_exit_and_sha(tmp_path: Path) -> None:
    """A suite run nobody can see is a run `make verdict` answers UNKNOWN about (14 Dec).

    The text line explains a *kill*; this row is the run's record, and it is on with no env set:
    the receipt that needed `MEMGUARD_RECEIPT` had zero files in the places that mattered.
    """
    receipt = tmp_path / "receipt.txt"
    rows = tmp_path / "runs" / "receipts.jsonl"
    rc, written = run(["512", "30", "sh", "-c", "exit 3"], receipt, rows=rows)
    assert rc == 3, written
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["exit"] == 3, row
    assert row["cap_mb"] == 512 and row["timeout_s"] == 30
    assert isinstance(row["seconds"], int) and isinstance(row["peak_mb"], int)
    assert row["cmd"].startswith("sh -c exit 3"), row
    # The sha identifies the tree the run measured; a receipt without it joins to nothing.
    assert len(row["sha"]) >= 7, row
    assert row["dirty"] in (True, False), row


def test_the_json_row_goes_to_the_runs_root_the_observer_reads(tmp_path: Path) -> None:
    """One destination: `common.run_root()`. Two guesses about it is how a receipt is lost."""
    runs = tmp_path / "runs"
    env = {
        "VISIBILITY_HOME": str(runs),
        "MEMGUARD_QUIET": "1",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    done = proc.run(["sh", str(GUARD), "512", "30", "true"], env=env, timeout=60)
    assert done.code == 0, done.stderr
    rows = runs / "receipts.jsonl"
    assert rows.is_file(), sorted(p.name for p in runs.iterdir())
    row = json.loads(rows.read_text().splitlines()[-1])
    assert row["exit"] == 0 and row["seconds"] >= 0, row


def test_a_kill_records_the_exit_that_killed_it(tmp_path: Path) -> None:
    """A quiet guard still leaves the row: `MEMGUARD_QUIET` silences stderr, never the record."""
    receipt = tmp_path / "receipt.txt"
    rows = tmp_path / "receipts.jsonl"
    hog = (
        "import time; b=[]; "
        "[b.append(bytearray(40*1024*1024)) or time.sleep(0.05) for _ in range(40)]"
    )
    rc, written = run(["64", "60", "python3", "-c", hog], receipt, rows=rows)
    assert rc == 137, (rc, written)
    assert json.loads(rows.read_text().splitlines()[-1])["exit"] == 137


def git_repo(tmp_path: Path, branch: str) -> Path:
    """A throwaway repository on `branch`: the guard reads the lane from its own tree."""
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "GIT_AUTHOR_NAME": "probe",
        "GIT_AUTHOR_EMAIL": "probe@example.invalid",
        "GIT_COMMITTER_NAME": "probe",
        "GIT_COMMITTER_EMAIL": "probe@example.invalid",
    }
    (repo / "one.txt").write_text("one\n", encoding="utf-8")
    for argv in (["init", "-q", "-b", branch], ["add", "one.txt"], ["commit", "-qm", "one"]):
        done = proc.run(["git", *argv], cwd=repo, env=env, timeout=60)
        assert done.code == 0, (argv, done.stderr)
    return repo


def row_of(receipt: Path) -> dict:
    rows = receipt.with_suffix(".jsonl").read_text(encoding="utf-8").splitlines()
    assert rows, "the guard wrote no run row"
    return json.loads(rows[-1])


def test_a_lane_branch_is_the_lane_and_the_row_says_where_it_came_from(tmp_path: Path) -> None:
    """The trial's denominator died because a lane had to *remember* to name itself.

    `make trial-report LANES=blind-01` printed `0 of 0 measured` over 671 rows the night the first
    blind lane did real work: the row's `lane` is filled from `TDT_LANE`, and no brief mentioned it.
    The branch is the one thing a lane always has, so it is the second source -- and the row must
    say *which* source named it, or a reader cannot tell an explicit id from an inferred one.
    """
    receipt = tmp_path / "receipt.txt"
    repo = git_repo(tmp_path, "lane/probe-id")
    rc, written = run(["256", "30", "true"], receipt, cwd=repo)
    assert rc == 0, written
    row = row_of(receipt)
    assert (row["lane"], row["lane_source"]) == ("probe-id", "branch"), row


def test_the_env_wins_and_the_row_says_so(tmp_path: Path) -> None:
    """`TDT_LANE` is the explicit spelling; a reader must be able to tell it from a guess."""
    receipt = tmp_path / "receipt.txt"
    repo = git_repo(tmp_path, "lane/probe-id")
    rc, written = run(["256", "30", "true"], receipt, {"TDT_LANE": "named-by-hand"}, cwd=repo)
    assert rc == 0, written
    row = row_of(receipt)
    assert (row["lane"], row["lane_source"]) == ("named-by-hand", "env"), row


def test_a_detached_head_names_the_commit_rather_than_inventing_a_lane(tmp_path: Path) -> None:
    """`HEAD` is not a lane. 57 rows in tonight's lake say `branch:HEAD` and none says which commit."""
    receipt = tmp_path / "receipt.txt"
    repo = git_repo(tmp_path, "lane/probe-id")
    done = proc.run(
        ["git", "checkout", "-q", "--detach"],
        cwd=repo,
        env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        timeout=60,
    )
    assert done.code == 0, done.stderr
    sha = proc.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        timeout=60,
    ).stdout.strip()
    rc, written = run(["256", "30", "true"], receipt, cwd=repo)
    assert rc == 0, written
    row = row_of(receipt)
    assert row["lane"] == f"detached:{sha[:7]}", (row["lane"], sha)
    assert row["lane_source"] == "detached", row


def test_the_row_carries_the_queue_seconds_or_says_there_were_none(tmp_path: Path) -> None:
    """`wait_s`: the second field the trial named. C3 is unscorable while no row carries one."""
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "30", "sh", "-c", "sleep 0.2"], receipt, {"TDT_CAPACITY": "0"})
    assert rc == 0, written
    row = row_of(receipt)
    assert "wait_s" in row, row
    # `TDT_CAPACITY=0` never queues, so the honest number is a measured zero, not absent.
    assert row["wait_s"] == 0.0, row


def test_no_command_is_usage_not_ok(tmp_path: Path) -> None:
    """A guard that prints `ok` for a command it never started is the failure it exists to end.

    A blind reviewer found `memguard.sh 900 600 $CMD` with CMD unset printing
    "ok: peak 0 MB ... command:  " and exiting 0 -- the realistic accident, in the idiom both
    AGENTS.md and harness/README.md hand a lane (14 Dec).
    """
    for argv in ([], ["900"], ["900", "600"]):
        done = proc.run(
            ["sh", str(GUARD), *argv],
            timeout=60,
        )
        assert done.code == 2, (argv, done.stdout, done.stderr)
        assert "usage: memguard.sh" in done.stderr
        assert "ok:" not in done.stdout + done.stderr
