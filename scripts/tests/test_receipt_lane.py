"""A lane leaves a row that names it, and says whether the name was given or inferred.

The blind trial's denominator died on this: the first blind lane used the capacity guard and ran
real commands, and `make trial-report LANES=blind-01` printed `0 of 0 measured` over 671 rows. The
row's `lane` was filled only when the guard was handed `MEMGUARD_LANE`, and no brief mentions it --
so the arm could never fill, and an honest `0 of 0` was indistinguishable from a broken instrument.
The branch is the one thing a lane always has, so it is the second source, and `lane_source` says
which one named the row (`env`, `branch`, `detached`): an explicit id and an inferred one are
different facts.

The second field this file pins is `wait_s`, the seconds the capacity queue held the run. `C3` was
unscorable without it: `scripts/memguard.sh` starts its `seconds` clock *after* the queue, so the
wait belonged to no field at all. The shell times it between the helper's `capacity=pending` plan
and the decided one, in whole seconds; a run that never queued (`off`, `inert`, `bypass`) records a
measured `0`, and a row written with no helper at all records no field.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from memguard_support import git, git_repo, row_of, run


def test_a_lane_branch_is_the_lane_and_the_row_says_where_it_came_from(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.txt"
    repo = git_repo(tmp_path, "lane/probe-id")
    rc, written = run(["256", "30", "true"], receipt, cwd=repo)
    assert rc == 0, written
    row = row_of(receipt)
    assert (row["lane"], row["lane_source"]) == ("probe-id", "branch"), row


def test_the_env_wins_and_the_row_says_so(tmp_path: Path) -> None:
    """`MEMGUARD_LANE` is the explicit spelling; a reader must be able to tell it from a guess."""
    receipt = tmp_path / "receipt.txt"
    repo = git_repo(tmp_path, "lane/probe-id")
    rc, written = run(["256", "30", "true"], receipt, {"MEMGUARD_LANE": "named-by-hand"}, cwd=repo)
    assert rc == 0, written
    row = row_of(receipt)
    assert (row["lane"], row["lane_source"]) == ("named-by-hand", "env"), row


def test_a_branch_that_is_not_lane_prefixed_is_its_own_id(tmp_path: Path) -> None:
    """Work on `feat/x` is work by `feat/x`: 84 lake rows sat under one and named nobody."""
    receipt = tmp_path / "receipt.txt"
    repo = git_repo(tmp_path, "feat/probe-branch")
    rc, written = run(["256", "30", "true"], receipt, cwd=repo)
    assert rc == 0, written
    row = row_of(receipt)
    assert (row["lane"], row["lane_source"]) == ("feat/probe-branch", "branch"), row


def test_a_detached_head_names_the_commit_rather_than_inventing_a_lane(tmp_path: Path) -> None:
    """`HEAD` is not a lane: 57 rows in tonight's lake say `branch:HEAD` and name no commit."""
    receipt = tmp_path / "receipt.txt"
    repo = git_repo(tmp_path, "lane/probe-id")
    git(["checkout", "-q", "--detach"], repo)
    sha = git(["rev-parse", "HEAD"], repo)
    rc, written = run(["256", "30", "true"], receipt, cwd=repo)
    assert rc == 0, written
    row = row_of(receipt)
    assert (row["lane"], row["lane_source"]) == (f"detached:{sha[:7]}", "detached"), row["lane"]


def test_a_run_that_never_queued_records_a_measured_zero(tmp_path: Path) -> None:
    """`MEMGUARD_CAPACITY=0` never queues, so the honest number is `0.0`, not an absent field."""
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "30", "sh", "-c", "sleep 0.2"], receipt, {"MEMGUARD_CAPACITY": "0"})
    assert rc == 0, written
    row = row_of(receipt)
    assert row["capacity"] == "off", row
    assert row["wait_s"] == 0, row


def test_a_queued_run_records_the_seconds_the_queue_held_it(tmp_path: Path) -> None:
    """The whole chain in one row: pending plan -> wait -> decided plan -> row.

    One core budget held by this test itself, so the guarded `true` must wait for the release and
    `wait_s` cannot be a zero that only looks measured. The holder is the real `reserve()` of the
    tree under test, not a lock file written by hand.
    """
    import subprocess
    import sys
    import time

    from memguard_support import REPO

    holder = subprocess.Popen(  # noqa: S603 - argv, never a shell
        [
            sys.executable,
            "-c",
            (
                "import sys, time\n"
                f"sys.path.insert(0, {str(REPO)!r})\n"
                "from pathlib import Path\n"
                "from harness.core.capacity import Policy, reserve\n"
                f"policy = Policy(cpu_budget=1, wait_s=60, wait_refresh_s=0.1, load_ceiling=1e9)\n"
                f"with reserve(1, 'holder', policy=policy, root=Path({str(tmp_path)!r}),"
                " load1=lambda: 0.0):\n"
                "    print('held', flush=True)\n"
                "    time.sleep(2.5)\n"
            ),
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 20
        assert holder.stdout is not None  # `PIPE` above makes the stream readable
        while time.monotonic() < deadline and not holder.stdout.readline().startswith("held"):
            pass
        receipt = tmp_path / "receipt.txt"
        env = {
            "MEMGUARD_CAPACITY_POLICY": str(tmp_path / "policy.toml"),
            "MEMGUARD_WEIGHT": "1",
            "MEMGUARD_LABEL": "queued-probe",
        }
        (tmp_path / "policy.toml").write_text(
            "[capacity]\ncpu_budget = 1\nwait_s = 60\nmax_njobs = 1\n", encoding="utf-8"
        )
        rc, written = run(["512", "60", "true"], receipt, env)
        assert rc == 0, written
        row = row_of(receipt)
        assert row["capacity"] in ("held", "gate"), row
        assert row["wait_s"] >= 2, row  # whole seconds: a 2.5 s queue reads as 2
    finally:
        holder.kill()
        holder.wait(timeout=20)


def test_a_refused_run_records_the_wait_it_spent_before_refusing(tmp_path: Path) -> None:
    """A refusal is a row too: `capacity=refused`, and the seconds it waited before giving up.

    Nothing ran, so the row may not look like a run (`tool_ok` readers see exit 75), but the wait
    is the whole reason it exists: a refusal nobody can price against `wait_s` is a refusal nobody
    can tune.
    """
    import subprocess

    from memguard_support import REPO

    holder = subprocess.Popen(  # noqa: S603 - argv, never a shell
        [
            sys.executable,
            "-c",
            (
                "import sys, time\n"
                f"sys.path.insert(0, {str(REPO)!r})\n"
                "from pathlib import Path\n"
                "from harness.core.capacity import Policy, reserve\n"
                f"policy = Policy(cpu_budget=1, wait_s=60, wait_refresh_s=0.1, load_ceiling=1e9)\n"
                f"with reserve(1, 'holder', policy=policy, root=Path({str(tmp_path)!r}),"
                " load1=lambda: 0.0):\n"
                "    print('held', flush=True)\n"
                "    time.sleep(6)\n"
            ),
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        holder.stdout.readline() if holder.stdout else ""
        # wait_s 2, not 1: the shell times the queue in whole seconds and a loaded machine can
        # read a 1 s wait as 0; the row still names a wait >= 1 s that it actually watched.
        (tmp_path / "policy.toml").write_text(
            "[capacity]\ncpu_budget = 1\nwait_s = 2\nmax_njobs = 1\n", encoding="utf-8"
        )
        receipt = tmp_path / "receipt.txt"
        rc, written = run(
            ["512", "60", "true"],
            receipt,
            {"MEMGUARD_CAPACITY_POLICY": str(tmp_path / "policy.toml"), "MEMGUARD_WEIGHT": "1"},
        )
        assert rc == 75, written
        row = row_of(receipt)
        assert row["capacity"] == "refused", row
        assert row["wait_s"] >= 1, row
    finally:
        holder.kill()
        holder.wait(timeout=20)
