"""The claim and its damage: what a claim records, and a ledger that cannot be read."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes_stale as stale  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    FOREIGN,
    X,
    Y,
    git,
    ledger_dir,
    repo,
    run,
    write_claim,
)

# --- 1. measuring nothing ----------------------------------------------------


def test_a_fresh_clone_says_no_claims_and_exits_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    assert not ledger_dir(root).exists()

    code, out, _ = run(capsys)

    assert code == 0
    assert out.strip().splitlines()[-1] == "no claims"


def test_a_worktree_says_which_checkout_it_is_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`git coworktree add` leaves a copy of `harness-local/`, so which one is not obvious."""
    repo(tmp_path, monkeypatch)
    clone = tmp_path / "clone"
    (clone / ".git" / "worktrees" / "lane").mkdir(parents=True)
    linked = tmp_path / "wt-linked"
    linked.mkdir()
    (linked / ".git").write_text(f"gitdir: {clone / '.git' / 'worktrees' / 'lane'}\n")
    monkeypatch.setattr(ledger, "ROOT", linked)

    code, out, _ = run(capsys)

    assert code == 0
    assert f"shared  this worktree reads and writes {clone}" in out
    assert f"shared  evidence: {clone}/harness-local/agent-workflow/scratch" in out


def test_the_listing_names_the_evidence_and_runs_dirs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both frictions were silent: a worktree's runs and its RESULT.md went where nobody reads.

    The line is printed before any claim, so a lane sees the paths before it spends ten minutes
    writing to the wrong copy of `harness-local/`.
    """
    root = repo(tmp_path, monkeypatch)

    code, out, _ = run(capsys)

    assert code == 0
    assert f"shared  evidence: {root}/harness-local/agent-workflow/scratch" in out
    assert f"shared  runs:     {root}/.cache/tdt-visibility/runs" in out
    assert "this worktree reads and writes" not in out, "a main checkout is not a worktree"


def test_the_listing_survives_a_poisoned_evidence_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`import evidence` must name the sibling script, not the repo's `evidence/` namespace.

    Loading `evidence/projection/census.py` with `scripts/` off sys.path caches the repo's
    `evidence/` namespace package in sys.modules; a later bare `import evidence` in
    `lanes_claims.shared_dirs()` then finds that namespace (no `shared_checkout`) and the
    listing prints `NOT MEASURED` instead of the shared dirs (PR #129's two CI reds).
    """
    root = repo(tmp_path, monkeypatch)
    spec = importlib.util.spec_from_loader("evidence", loader=None, is_package=True)
    assert spec is not None
    namespace = importlib.util.module_from_spec(spec)
    namespace.__path__ = [str(SCRIPTS.parent / "evidence")]
    monkeypatch.setitem(sys.modules, "evidence", namespace)
    monkeypatch.delitem(sys.modules, "scripts.evidence", raising=False)

    code, out, _ = run(capsys)

    assert code == 0
    assert f"shared  evidence: {root}/harness-local/agent-workflow/scratch" in out


def test_an_empty_ledger_is_the_same_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    ledger_dir(root).mkdir(parents=True)

    code, out, _ = run(capsys)

    assert code == 0
    assert out.strip().splitlines()[-1] == "no claims"


# --- 2. a claim says what it means ------------------------------------------


def test_a_claim_records_the_lane_the_paths_and_the_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, out, _ = run(capsys, "--claim", f"{X} {Y}", "--lane", "lane-a")

    assert code == 0
    assert "claimed 2 path(s) as lane-a" in out
    assert "make lanes ARGS='--release --lane <this lane>'" in out, (
        "the hint must name the form that works in a multi-lane session: a bare --release refuses"
    )
    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert set(record) == {
        "lane",
        "paths",
        "started",
        "host",
        "pid",
        "branch",
        "sha",
        "cwd",
        "blobs",
        # The verbs this claim routed the lane to, stored at the moment of the claim: the
        # routing is the trial's intervention, and a record that forgot it left "did the lane
        # use what it was handed" as an attestation (test_lanes_claim_verbs.py scores it).
        "routed",
    }
    assert record["lane"] == "lane-a"
    assert record["paths"] == [X, Y]
    assert record["host"] == ledger.HOST
    assert record["pid"] == ledger.owner()
    assert record["branch"] == git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    dt.datetime.fromisoformat(record["started"])  # a stranger can read when it started


def test_a_claim_records_the_sha_it_was_made_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`git merge-base HEAD origin/main` is `origin/main` on a stacked branch, so a lane's base is
    not derivable: it is the commit HEAD pointed at when the lane claimed its paths.

    The same record says *where* it was made (`cwd`), because ten live claims shared one process
    pid on 14 Dec and host, pid and branch then match for every lane in the session.
    """
    root = repo(tmp_path, monkeypatch)
    at = git(root, "rev-parse", "HEAD").strip()

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-a")

    assert code == 0
    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert record["sha"] == at, "the base a verdict diffs against is the claim's own sha"
    assert record["cwd"] == str(root.resolve()), "and the checkout that made it"
    assert f"at {at[:8]}" in out, f"the claim says the base it recorded: {out!r}"


def test_a_widened_claim_keeps_the_sha_it_started_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The sha is a fact about a moment: re-claiming must not move the base of a verdict already
    running, because every count it printed was counted against that commit."""
    root = repo(tmp_path, monkeypatch)
    assert run(capsys, "--claim", X, "--lane", "lane-a")[0] == 0
    started_at = json.loads((ledger_dir(root) / "lane-a.json").read_text())["sha"]
    (root / "moved.txt").write_text("work the verdict was already counting\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "work")

    assert run(capsys, "--claim", Y, "--lane", "lane-a")[0] == 0

    assert json.loads((ledger_dir(root) / "lane-a.json").read_text())["sha"] == started_at, (
        "the widen keeps the first sha, or a running verdict changes its ground underneath"
    )


def test_a_claim_says_when_it_expires(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A claim that expired mid-work protected nothing, twice in one night, because the lane read
    `since 03:33` and never the other end of the interval. The row must say when it stops
    holding, in the clock a lane reads, and name the TTL it is counting from."""
    root = repo(tmp_path, monkeypatch)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-a", "--ttl", "30")

    assert code == 0
    assert "30 min TTL" in out, f"the TTL is a choice a lane makes, and must be echoed: {out!r}"
    assert "expires " in out, f"the claim must say when it stops holding: {out!r}"
    started = json.loads((ledger_dir(root) / "lane-a.json").read_text())["started"]
    expiry = dt.datetime.fromisoformat(started) + dt.timedelta(minutes=30)
    assert stale.clock(expiry.isoformat()) in out, "the expiry is the start plus the TTL"
    default = run(capsys, "--claim", Y, "--lane", "lane-b")
    assert "90 min TTL" in default[1], (
        "with no --ttl the printed number is the default, not a guess"
    )


def test_a_widened_claim_says_when_it_is_about_to_lapse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The five-minute case: a lane that widens a claim is alive and believes it holds the first
    paths, while the clock still counts from the first claim. The widen must say the interval is
    nearly over, because re-claiming is the lane's chance to see it."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN - 3, pid=ledger.owner())

    code, out, _ = run(capsys, "--claim", Y, "--lane", "lane-a")

    assert code == 0, "advisory: a claim about to lapse is still written"
    assert "widened to 2 path(s)" in out
    assert "lapses in 3 min" in out, f"the widened claim must say the clock is nearly out: {out!r}"


def test_a_second_claim_in_the_same_lane_widens_it_instead_of_replacing_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: a manager claiming three files in sequence held only the
    last one. The ledger's whole job is to prevent a silent loss, so a silent overwrite of an
    earlier path in the same lane is the same failure it was built against."""
    root = repo(tmp_path, monkeypatch)

    assert run(capsys, "--claim", X, "--lane", "lane-a")[0] == 0
    code, out, _ = run(capsys, "--claim", Y, "--lane", "lane-a")

    assert code == 0
    assert "widened to 2 path(s) as lane-a" in out
    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert record["paths"] == [X, Y], "the first path survived the second claim"
    # Re-claiming a path already held is not an error and does not duplicate it.
    assert run(capsys, "--claim", X, "--lane", "lane-a")[0] == 0
    assert json.loads((ledger_dir(root) / "lane-a.json").read_text())["paths"] == [X, Y]


def test_a_bare_release_refuses_when_the_session_owns_several_lanes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: every subagent shares the session's pid, so a bare
    `--release` deleted three running lanes' claims in one night. Ambiguity is refused."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=ledger.owner())
    write_claim(root, "lane-b", (Y,), pid=ledger.owner())

    code, out, err = run(capsys, "--release")

    assert code == 2, "a refusal is a usage error (2), not a failed release"
    said = out + err  # a refusal is an error: it prints to stderr
    assert "2 claims belong to this process tree" in said and "lane-a, lane-b" in said
    assert (ledger_dir(root) / "lane-a.json").is_file(), "nothing was released"
    assert (ledger_dir(root) / "lane-b.json").is_file()

    code, out, _ = run(capsys, "--release", "--lane", "lane-a")
    assert code == 0 and "released lane-a" in out
    assert not (ledger_dir(root) / "lane-a.json").exists()
    assert (ledger_dir(root) / "lane-b.json").is_file(), "the named release touched only its own"


def test_the_ledger_follows_the_common_dir_so_every_worktree_shares_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=FOREIGN)
    worktree = tmp_path / "linked"
    git(root, "worktree", "add", "-q", str(worktree), "-b", "lane/other")

    monkeypatch.setattr(ledger, "ROOT", worktree)
    code, out, _ = run(capsys, "--check", X)

    assert code == 1, "a claim made in the clone is visible from its linked worktree"
    assert "claimed by lane-a" in out


def test_owner_never_records_its_own_transient_pid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The fallback must name an ancestor, not the command that is about to exit.

    A detached shell puts every ancestor of the claim in WRAPPERS and ends the chain at init:
    the old loop fell through to `os.getpid()` and recorded the one pid that is dead before
    `--check` runs. A process table that cannot be read did the same.
    """
    me = os.getpid()
    wrapper_pid, outermost = 900001, 900003
    chain = {me: (wrapper_pid, "python"), wrapper_pid: (outermost, "sh"), outermost: (1, "zsh")}
    monkeypatch.setattr(ledger, "process_table", lambda: chain)
    assert ledger.owner() == outermost, "all wrappers to init: the outermost ancestor outlives us"

    shared = os.getsid(0) if hasattr(os, "getsid") else os.getppid()
    monkeypatch.setattr(ledger, "process_table", lambda: {})
    assert ledger.owner() == shared, "no process table: the session, never the command"
    assert ledger.owner() != me
    monkeypatch.setattr(ledger, "process_table", lambda: {1: (0, "launchd")})
    assert ledger.owner() == os.getppid(), "a table missing us says nothing about the command"

    monkeypatch.setattr(
        ledger,
        "process_table",
        lambda: {
            me: (wrapper_pid, "python"),
            wrapper_pid: (outermost, "sh"),
            outermost: (0, "harness"),
        },
    )
    assert ledger.owner() == outermost, "the nearest non-wrapper ancestor still wins"


def test_a_claim_outlives_the_process_that_made_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: a claim whose pid is the command reads `stale` at once.

    A lane makes its claim in one `make lanes` and asks in the next, so the recorded pid has to
    name the lane — the agent or terminal above the command — not the `python` that ran it. The
    claim here is made by a *separate process*, which is how every real claim is made.
    """
    root = repo(tmp_path, monkeypatch)
    neighbour = dict(os.environ, TDTOBS_LANES_DIR=str(ledger_dir(root)))
    made = proc.run(
        (sys.executable, str(SCRIPTS / "lanes.py"), "--claim", X, "--lane", "lane-a"),
        cwd=root,
        env=neighbour,
    )
    assert made.code == 0, made.stderr

    code, out, _ = run(capsys, "--check", X)

    assert code == 0, "the lane that claimed one command ago still holds it"
    assert "claimed by you (lane-a)" in out


def test_the_escape_hatch_puts_the_ledger_somewhere_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    elsewhere = tmp_path / "elsewhere"
    monkeypatch.setenv("TDTOBS_LANES_DIR", str(elsewhere))

    code, _, _ = run(capsys, "--claim", X, "--lane", "lane-a")

    assert code == 0
    assert (elsewhere / "lane-a.json").exists()
    assert not ledger_dir(root).exists()


# --- 7. the ledger cannot be corrupted into silence -------------------------


def test_a_corrupt_claim_is_named_not_crashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    ledger_dir(root).mkdir(parents=True)
    (ledger_dir(root) / "bad.json").write_text("{not json")

    listed, out, _ = run(capsys)
    checked, check_out, _ = run(capsys, "--check", X)

    assert listed == 0 and "unreadable claim bad.json" in out
    assert checked == 0 and f"free: {X}" in check_out


def test_claiming_without_a_lane_name_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", X)

    assert code == 2 and "needs --lane" in err
    assert not ledger_dir(root).exists()


def test_checking_without_a_path_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--check")

    assert code == 2 and "--check" in err


def test_a_comma_separated_claim_claims_each_path_not_one_path_named_with_commas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`CLAIM="a,b,c"` used to claim **one** path literally named `a,b,c`, at exit 0.

    A pipeline writes a list both ways, so the ledger recorded a promise about a file no editor
    can create and `--check a` said the path was free while this lane was editing it. The split is
    on whitespace *and* comma, and the row a reader sees is the same either way.
    """
    root = repo(tmp_path, monkeypatch)

    code, out, _ = run(capsys, "--claim", f"{X},{Y}", "--lane", "lane-a")

    assert code == 0
    assert "claimed 2 path(s) as lane-a" in out
    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert record["paths"] == [X, Y], "a comma was claimed as one path, not as a separator"
