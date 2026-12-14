"""The lane registry's own falsifiers (`scripts/lanes.py`).

The registry answers one question — *who is editing this path right now?* — in the
shared checkout where a copied file cost a lane its work. It earns its place only if
each of these is true, and each is a test with a scratch clone, real git, and a real
ledger directory:

- **measuring nothing is a legitimate green.** No ledger directory, and an empty one,
  both print `no claims` and exit 0. Absence is the normal state of a fresh clone.
- **it names the holder.** Two claims, and a check on the second lane's path names that
  lane *and* since when; with `--lane` set, your own claim says `you` and exits 0.
- **it forgets.** A claim older than the TTL, and a claim whose session is gone, both
  read `free` (with `stale` beside them); `--prune` removes them. An advisory ledger
  that never forgets is bureaucracy.
- **it stays narrow.** A directory, a glob and a sixth path are refused with exit 2 and
  nothing written: a claim is a promise about files, not a tree.
- **it never guesses whose claim it deletes.** `--release` with no name releases only the
  claims this session made; two foreign live claims are an exit-2 question, not a coin flip.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import lanes  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes_stale as stale  # noqa: E402  # pyrefly: ignore[missing-import]
import unclaimed  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

X = "scripts/x.py"
Y = "scripts/y.py"
SIX = ("a.py", "b.py", "c.py", "d.py", "e.py", "f.py")
#: A process that exists and is not this session: init/launchd, i.e. anyone else's lane.
FOREIGN = 1


def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git clone wired in as the tool's root, with a ledger git would ignore.

    `--git-common-dir` is asked for real, so the ledger lands in `<root>/.git/tea-lanes`
    exactly as it does in a lane's checkout: shared by every worktree, tracked by nothing.
    """
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "backend" / "tests").mkdir(parents=True)
    (root / X).write_text("")
    (root / Y).write_text("")
    git(root, "init", "-q")
    # Tracked, not merely present: `--check` now asks each worktree's git what it has changed,
    # and an untracked fixture file would read as an unclaimed change in every worktree.
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")
    monkeypatch.setattr(ledger, "ROOT", root)
    monkeypatch.delenv("TDT_LANES_DIR", raising=False)
    return root


def git(root: Path, *args: str) -> str:
    done = proc.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args),
        cwd=root,
    )
    assert done.code == 0, done.stderr
    return done.stdout


def ledger_dir(root: Path) -> Path:
    return root / ".git" / "tea-lanes"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    """One command as the shell sees it: exit code, stdout, stderr (argparse writes there)."""
    code = lanes.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def write_claim(
    root: Path,
    lane: str,
    paths: tuple[str, ...],
    *,
    minutes_ago: float = 0.0,
    pid: int | None = None,
    host: str | None = None,
    blobs: dict[str, str] | None = None,
) -> Path:
    """A claim as a lane would have left it, including one left behind by a dead session.

    `blobs=None` writes the row an older tool wrote — names only — because a claim file from
    before content was recorded is still a claim and must read as `content unrecorded`.
    """
    started = dt.datetime.now() - dt.timedelta(minutes=minutes_ago)
    record = {
        "lane": lane,
        "paths": list(paths),
        "started": started.isoformat(timespec="seconds"),
        "host": ledger.HOST if host is None else host,
        "pid": ledger.owner() if pid is None else pid,
        "branch": "lane/example",
    }
    if blobs is not None:
        record["blobs"] = blobs
    ledger_dir(root).mkdir(parents=True, exist_ok=True)
    path = ledger_dir(root) / f"{lane}.json"
    path.write_text(json.dumps(record))
    return path


# --- 1. measuring nothing ----------------------------------------------------


def test_a_fresh_clone_says_no_claims_and_exits_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    assert not ledger_dir(root).exists()

    code, out, _ = run(capsys)

    assert (code, out.strip()) == (0, "no claims")


def test_an_empty_ledger_is_the_same_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    ledger_dir(root).mkdir(parents=True)

    code, out, _ = run(capsys)

    assert (code, out.strip()) == (0, "no claims")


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


def test_a_claim_outlives_the_process_that_made_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: a claim whose pid is the command reads `stale` at once.

    A lane makes its claim in one `make lanes` and asks in the next, so the recorded pid has to
    name the lane — the agent or terminal above the command — not the `python` that ran it. The
    claim here is made by a *separate process*, which is how every real claim is made.
    """
    root = repo(tmp_path, monkeypatch)
    neighbour = dict(os.environ, TDT_LANES_DIR=str(ledger_dir(root)))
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
    monkeypatch.setenv("TDT_LANES_DIR", str(elsewhere))

    code, _, _ = run(capsys, "--claim", X, "--lane", "lane-a")

    assert code == 0
    assert (elsewhere / "lane-a.json").exists()
    assert not ledger_dir(root).exists()


# --- 3. check names the holder ----------------------------------------------


def test_a_check_names_the_holder_and_since_when(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=FOREIGN)
    write_claim(root, "lane-b", (Y,), minutes_ago=7, pid=FOREIGN)

    code, out, _ = run(capsys, "--check", Y)

    assert code == 1, "claimed by someone else"
    assert "claimed by lane-b" in out and "since" in out
    assert "7m ago" in out, "how long they have held it, not only that they hold it"


def test_your_own_claim_is_you_and_exits_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo(tmp_path, monkeypatch)
    run(capsys, "--claim", X, "--lane", "lane-a")  # through the CLI, so the recorded pid is real

    by_name, out_name, _ = run(capsys, "--check", X, "--lane", "lane-a")
    by_session, out_session, _ = run(capsys, "--check", X)

    assert (by_name, by_session) == (0, 0)
    assert "claimed by you (lane-a)" in out_name
    assert "claimed by you (lane-a)" in out_session, "the claiming session is you too"


def test_a_check_says_when_the_claim_it_names_is_about_to_lapse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: a claim lapsed mid-change while the holder believed it
    held the path, because `--check` printed `since 03:12 (78m ago)` and never the other end of
    the interval. Within ten minutes of the TTL the live answer must name the end."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN - 4, pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X)

    assert code == 1, "a claim about to lapse still holds the path: the warning is not a veto"
    assert "lapses in 4 min (expires " in out, f"the other end must be named: {out!r}"
    assert "re-claim" in out, "a warning with no action leaves the lane to guess"

    write_claim(root, "lane-c", (Y,), minutes_ago=40, pid=FOREIGN)
    quiet, quiet_out, _ = run(capsys, "--check", Y)

    assert quiet == 1
    assert "lapses in" not in quiet_out, f"an ordinary claim must stay quiet: {quiet_out!r}"


def test_a_path_nobody_claimed_is_free(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,))

    code, out, _ = run(capsys, "--check", Y)

    assert (code, out.strip()) == (0, f"free: {Y}")


def test_a_free_check_names_the_worktree_that_has_the_file_modified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: `--check` said `free:` while a six-hour-idle worktree held
    a rewrite of the file, twice. The ledger sees claims, and a worktree's uncommitted change is a
    claim nobody wrote -- so `free` has to say which checkout has it changed."""
    root = repo(tmp_path, monkeypatch)
    idle = tmp_path / "idle"
    git(root, "worktree", "add", "-q", str(idle), "-b", "lane/idle")
    (idle / X).write_text("# a rewrite nobody claimed\n")
    six_hours = time.time() - 6 * 3600  # a worktree nobody has touched since
    os.utime(idle / X, (six_hours, six_hours))

    code, out, _ = run(capsys, "--check", X)

    assert code == 0, "no claim in the ledger: the exit code is unchanged"
    assert f"free: {X}" in out
    assert f"modified in {idle} (unclaimed, 6h ago)" in out, (
        f"the worktree that holds it, and how long it has sat there, must be named: {out!r}"
    )


def test_a_free_check_names_this_checkout_when_the_change_is_here(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A change in the lane's own checkout is not another lane's, and the line must say so."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# mine\n")

    code, out, _ = run(capsys, "--check", X)

    assert code == 0
    assert "modified in this checkout (unclaimed, just now)" in out, out


# --- 4. it forgets ----------------------------------------------------------


def test_an_expired_claim_frees_the_path_and_prune_removes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN + 10)

    code, out, _ = run(capsys, "--check", X)
    pruned, prune_out, _ = run(capsys, "--prune")
    listed, list_out, _ = run(capsys)

    assert code == 0, "an expired claim does not hold the path"
    assert "free:" in out and "stale claim by lane-b" in out
    assert "make lanes ARGS=--prune" in out, "the free answer says how to tidy it"
    assert pruned == 0 and "pruned lane-b: 1 path(s) (age 1h 40m ago)" in prune_out
    assert "pruned 1 stale claim(s)" in prune_out
    assert not (ledger_dir(root) / "lane-b.json").exists()
    assert (listed, list_out.strip()) == (0, "no claims")


def test_a_claim_whose_session_is_gone_reads_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), pid=9_999_999)  # no such process
    write_claim(root, "lane-c", (Y,), pid=9_999_999, host="another-machine")

    dead, dead_out, _ = run(capsys, "--check", X)
    foreign, foreign_out, _ = run(capsys, "--check", Y)

    assert dead == 0 and "stale claim by lane-b" in dead_out
    assert "pid 9999999 gone" in dead_out, "the reason a claim is stale, not only that it is"
    assert foreign == 1, "another machine's claim cannot be judged from this one"
    assert "lane-c" in foreign_out


def test_a_claim_just_under_the_ttl_still_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN - 5, pid=FOREIGN)
    write_claim(root, "lane-c", (Y,), pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X)

    assert code == 1 and "claimed by lane-b" in out


def test_the_ttl_is_a_choice_not_a_constant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=10, pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X, "--ttl", "5")

    assert code == 0 and "stale claim by lane-b" in out


# --- 5. it stays narrow -----------------------------------------------------


def test_a_directory_claim_is_refused_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    trailing, _, err_trailing = run(capsys, "--claim", "backend/tests/", "--lane", "lane-a")
    existing, _, err_existing = run(capsys, "--claim", "backend", "--lane", "lane-a")
    glob, _, err_glob = run(capsys, "--claim", "backend/**", "--lane", "lane-a")

    assert (trailing, existing, glob) == (2, 2, 2)
    assert "is a directory" in err_trailing
    assert "is a directory" in err_existing, "a directory is a directory with or without the slash"
    assert "not a pattern" in err_glob
    assert not ledger_dir(root).exists()


def test_a_directory_that_does_not_exist_yet_is_still_a_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", "backend/not-yet/", "--lane", "lane-a")

    assert code == 2, "the trailing slash is the only evidence a path is a tree before it exists"
    assert "is a directory" in err
    assert not ledger_dir(root).exists()


def test_more_than_five_paths_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", " ".join(SIX), "--lane", "lane-a")

    assert code == 2
    assert "at most 5 paths" in err
    assert not ledger_dir(root).exists()


def test_a_path_outside_the_checkout_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", "/etc/passwd", "--lane", "lane-a")

    assert code == 2 and "outside this checkout" in err
    assert not ledger_dir(root).exists()


def test_a_second_claim_warns_with_the_holder_and_its_age(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), minutes_ago=40, pid=FOREIGN)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-b")

    assert code == 0, "advisory: the second claim is written, the holder is named"
    assert "lane-a claims" in out and "40m ago" in out
    assert (ledger_dir(root) / "lane-b.json").exists()


# --- 6. release never guesses -----------------------------------------------


def test_release_removes_this_sessions_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    run(capsys, "--claim", X, "--lane", "lane-a")

    code, out, _ = run(capsys, "--release")

    assert code == 0 and "released lane-a" in out
    assert not (ledger_dir(root) / "lane-a.json").exists()


def test_release_names_the_paths_it_dropped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lane released by name from another session is the case that needs this: `released lane-a
    (5 path(s))` does not say which five, and the paths are the only thing the row protected."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X, Y), pid=FOREIGN)

    code, out, _ = run(capsys, "--release", "lane-a")

    assert code == 0
    assert X in out and Y in out, f"the dropped paths must be named: {out!r}"


def test_release_by_name_works_from_another_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=9_999_999)

    code, out, _ = run(capsys, "--release", "lane-a")

    assert code == 0 and "released lane-a" in out


def test_release_refuses_to_guess_between_two_foreign_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=FOREIGN)
    write_claim(root, "lane-b", (Y,), pid=FOREIGN)

    code, _, err = run(capsys, "--release")

    assert code == 2
    assert "lane-a" in err and "lane-b" in err
    assert (ledger_dir(root) / "lane-a.json").exists() and (
        ledger_dir(root) / "lane-b.json"
    ).exists()


def test_nothing_to_release_is_not_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo(tmp_path, monkeypatch)

    code, out, _ = run(capsys, "--release")

    assert (code, out.strip()) == (0, "no claim by this lane")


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


# --- 8. content, not only names ---------------------------------------------


def rewrite(path: Path, text: str, *, minutes_ago: float = 3.0) -> dt.datetime:
    """The bytes another lane leaves behind, stamped when it left them.

    A revert-and-rewrite is `git checkout` plus a write and both set mtime, so the mtime is the
    only time a moved file carries: it is what `content changed 11:06` prints.
    """
    path.write_text(text)
    when = (dt.datetime.now() - dt.timedelta(minutes=minutes_ago)).replace(microsecond=0)
    os.utime(path, (when.timestamp(), when.timestamp()))
    return when


def test_a_claim_records_the_content_of_the_paths_it_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this section exists for: a claim stores `{lane, paths, started, pid}` — names —
    so another lane reverted and rewrote a held file and the ledger said `free` the whole time.
    The row must hold the bytes, and hold the *working tree's* bytes: an uncommitted edit is the
    thing a neighbour's revert destroys, and `HEAD:<path>` names the committed version instead."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# work not committed yet\n")

    code, _, _ = run(capsys, "--claim", X, "--lane", "lane-a")

    assert code == 0
    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert record["blobs"] == {X: unclaimed.blob_oid(root / X)}, (
        "the claim records the content on disk, not a name"
    )
    assert record["blobs"][X] != git(root, "rev-parse", f"HEAD:{X}").strip(), (
        "the id recorded is the working tree's: the committed blob is the version a revert restores"
    )


def test_a_check_says_the_content_moved_under_a_live_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A name cannot notice a rewrite. When the bytes under a live claim are not the bytes the
    holder recorded, `--check` must say so beside the holder — with both times, so a lane can see
    who moved first — and it must stay advisory: the claim still holds the path."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# the version lane-b claimed\n")
    held = unclaimed.blob_oid(root / X)
    write_claim(root, "lane-b", (X,), minutes_ago=12, pid=FOREIGN, blobs={X: held})
    when = rewrite(root / X, "# reverted and rewritten by a neighbour\n")

    code, out, _ = run(capsys, "--check", X)

    assert code == 1, "a moved blob is a warning, never a veto: the claim still stands"
    assert "claimed by lane-b" in out
    assert f"content changed {stale.clock(when.isoformat())}" in out, (
        f"when the content moved, and it is not when the claim started: {out!r}"
    )
    after = unclaimed.blob_oid(root / X)
    assert f"blob {after[:4]} ≠ {held[:4]}" in out, (
        f"both ids, so a lane can tell them apart: {out!r}"
    )
    assert (
        stale.clock(json.loads((ledger_dir(root) / "lane-b.json").read_text())["started"]) in out
    ), "the claim's own time is still named, or the two times cannot be compared"


def test_the_listing_says_the_content_moved_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A path whose content moved under a live claim is the most useful line the ledger has, and
    a lane that types `make lanes` must not have to run `--check` to find it."""
    root = repo(tmp_path, monkeypatch)
    held = unclaimed.blob_oid(root / X)
    write_claim(
        root, "lane-b", (X, Y), pid=FOREIGN, blobs={X: held, Y: unclaimed.blob_oid(root / Y)}
    )
    when = rewrite(root / X, "# rewritten\n")

    code, out, _ = run(capsys)

    assert code == 0
    assert f"  {X}: content changed {stale.clock(when.isoformat())} (blob " in out, (
        f"the listing names the path that moved and when: {out!r}"
    )
    assert f"{Y}: content" not in out, "the path nobody touched stays quiet"


def test_a_claim_with_no_blobs_reads_as_content_unrecorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An old claim file is not an error and not a lie: it holds names only, and the answer says
    so instead of claiming the content is unchanged."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X, Y), minutes_ago=12, pid=FOREIGN)  # the row an older tool wrote

    code, out, _ = run(capsys, "--check", X)
    _, list_out, _ = run(capsys)

    assert code == 1, "an unrecorded claim still holds its path"
    assert "content unrecorded" in out and "content changed" not in out, out
    assert list_out.count("content unrecorded") == 1, (
        "once per claim, not once per path: 9 such claims turned the listing into 29 lines of it"
    )


def test_an_untouched_claimed_path_says_nothing_about_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The line earns its place by being rare: a claim whose bytes are still the claimed bytes
    prints nothing extra, on either surface."""
    # Bare call: `repo` builds the scratch clone as its side effect and points `lanes_ledger` at
    # it, so the handle is not an unused variable — throwing it away is the fixture's contract.
    repo(tmp_path, monkeypatch)

    assert run(capsys, "--claim", X, "--lane", "lane-a")[0] == 0
    checked, check_out, _ = run(capsys, "--check", X)
    _, list_out, _ = run(capsys)

    assert checked == 0
    assert "content" not in check_out, f"no bytes moved, so no content line: {check_out!r}"
    assert f"  {X}: content" not in list_out, list_out


def test_a_second_claim_warns_that_the_held_content_moved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Claiming a path someone else holds is already a warning; claiming one whose content has
    moved since they claimed it is a different and worse fact, and the note must carry it."""
    root = repo(tmp_path, monkeypatch)
    held = unclaimed.blob_oid(root / X)
    write_claim(root, "lane-a", (X,), minutes_ago=40, pid=FOREIGN, blobs={X: held})
    when = rewrite(root / X, "# moved under lane-a\n")

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-b")

    assert code == 0, "advisory: the claim is written"
    assert "lane-a claims" in out and "40m ago" in out, "the holder and its age survive"
    assert f"content changed {stale.clock(when.isoformat())}" in out, out


def test_a_widened_claim_keeps_the_content_it_first_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The lane's own edit is not a neighbour's: a baseline that was resampled on every widen
    would report nothing after the lane's first write, which is exactly when a neighbour strikes."""
    root = repo(tmp_path, monkeypatch)
    first = unclaimed.blob_oid(root / X)
    assert run(capsys, "--claim", X, "--lane", "lane-a")[0] == 0
    rewrite(root / X, "# my own work\n", minutes_ago=1)

    assert run(capsys, "--claim", Y, "--lane", "lane-a")[0] == 0

    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert record["blobs"][X] == first, "the first claim's baseline is a fact about that moment"
    assert record["blobs"][Y] == unclaimed.blob_oid(root / Y), "a new path records its own content"


def test_a_path_deleted_under_a_claim_reads_as_content_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A deleted file has no mtime to name, and it is the loudest case there is: the bytes are not
    merely different, they are absent."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# here when claimed\n")
    held = unclaimed.blob_oid(root / X)
    write_claim(root, "lane-b", (X,), pid=FOREIGN, blobs={X: held})
    (root / X).unlink()

    code, out, _ = run(capsys, "--check", X)

    assert code == 1
    assert f"content gone (recorded blob {held[:4]})" in out, out


def test_a_path_that_appears_after_its_claim_reads_as_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A claimed path with no bytes at claim time records nothing — and the file arriving is a
    change, not silence. `blobs` present with the path absent is a fact, not a gap."""
    root = repo(tmp_path, monkeypatch)
    missing = "scripts/not-yet.py"
    assert run(capsys, "--claim", missing, "--lane", "lane-a")[0] == 0
    assert json.loads((ledger_dir(root) / "lane-a.json").read_text())["blobs"] == {}, (
        "nothing to record, and nothing invented"
    )
    when = rewrite(root / missing, "# arrived\n", minutes_ago=2)

    code, out, _ = run(capsys, "--check", missing, "--lane", "lane-a")

    assert code == 0, "my own claim"
    assert f"content changed {stale.clock(when.isoformat())} (blob " in out, out
