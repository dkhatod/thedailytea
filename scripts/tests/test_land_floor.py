"""Which base a landing floor compares against: the last landed floor, not `main` or a push before.

Owner rulings (18 Dec for PR runs, 21 Dec for push runs): PR #129 at `746ebe584` ran
`make land-check` with `github.event.pull_request.base.sha` = `db5085eb` (`main`) and failed on
`check_comments` with "8 389 unmarked comment(s) added since db5085eb" — comments across the 4 086
commits from `main` that predate the why-marker rule; the land-77 receipt `8b4a44baa` is the last
landed floor of the same tree and is green. Main push run 50850064662 used its before sha
`a66d9d7d5` and reported 7,973 unmarked comments added since it while the tree equalled green
`2765`. Every case builds a real git repository in `tmp_path` and asks the one owner,
`scripts/land_floor.py`.

The walls receipt is the trap this file pins: `chore(receipt): walls green at this tree` sits
between two land-suite receipts on this tree (`fc47ac0f1` above `8b4a44baa`), so a loose
`^chore(receipt)` match would take a post-receipt walls refresh as the floor.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
for _path in (str(REPO), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_floor  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402

# why: the exact subject the lander commits, read off 746ebe584 · docs/harness/LANDING.md
RECEIPT = "chore(receipt): land-suite green at this tree — 9065 passed, 0 failed, 602.2 s"
# why: fc47ac0f1 sits between two land-suite receipts here, so a loose match sees it · land_floor
WALLS = "chore(receipt): walls green at this tree — sabotage 69/69, parity 77"
PR_BASE = "main-tip"
BEFORE = "push-before-sha"


def _git(cwd: Path, *args: str) -> str:
    ran = proc.run(("git", *args), cwd=cwd, timeout=60)
    assert ran.code == 0, f"git {' '.join(args)}: {ran.stderr}"
    return str(ran.stdout).strip()


def _commit(tree: Path, message: str) -> str:
    _git(tree, "add", "-A")
    _git(tree, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", message)
    return _git(tree, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    tree = tmp_path / "repo"
    tree.mkdir()
    _git(tree, "init", "-q", "-b", "main", ".")
    _git(tree, "config", "user.email", "t@t")
    _git(tree, "config", "user.name", "t")
    (tree / "a.txt").write_text("one\n", encoding="utf-8")
    _commit(tree, "base")
    return tree


def _receipt(tree: Path, marker: str, subject: str = RECEIPT) -> str:
    """A commit whose subject is `subject`; `marker` is what moves the tree forward."""
    (tree / "receipt.txt").write_text(f"{marker}\n", encoding="utf-8")
    return _commit(tree, subject)


def _work(tree: Path, marker: str) -> str:
    (tree / "work.txt").write_text(f"{marker}\n", encoding="utf-8")
    return _commit(tree, f"feat(lane): {marker}")


def test_a_pr_head_that_is_a_receipt_compares_with_the_receipt_below_it(repo: Path) -> None:
    floor = _receipt(repo, "land-77")
    _work(repo, "land-78 work")
    _receipt(repo, "land-78")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == floor, "the PR run compares with the last landed floor, not the PR base"
    head = f"land-check base: {floor} (last landed floor; "
    assert line == head + f"PR base {PR_BASE} reserved for the seam gate)", line


def test_a_pr_head_above_the_receipt_compares_with_that_receipt(repo: Path) -> None:
    floor = _receipt(repo, "land-77")
    _work(repo, "the lane's own commit")
    base, _line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == floor, "a work commit's base is the floor it sits on, one commit further back"


def test_a_history_with_one_receipt_falls_back_to_the_pr_base(repo: Path) -> None:
    _receipt(repo, "the only receipt")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE, "with no receipt before HEAD the PR base is the only base left"
    assert "no land-suite receipt" in line, line


def test_a_walls_receipt_is_not_the_land_suite_floor(repo: Path) -> None:
    floor = _receipt(repo, "land-77")
    _receipt(repo, "walls", WALLS)
    base, _line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == floor, (
        "the walls receipt is not a land-suite floor: a land-78 head must still compare with the "
        f"land-suite receipt below it, not with {base}"
    )


def test_a_repository_with_no_receipt_at_all_falls_back_to_the_pr_base(repo: Path) -> None:
    _work(repo, "a lane branch off main with no receipt in its history")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE, line


def test_a_merge_commit_head_picks_the_receipt_ancestor(repo: Path) -> None:
    _receipt(repo, "land-77")
    _work(repo, "the lane's own commit")
    _git(repo, "checkout", "-qb", "side")
    (repo / "side.txt").write_text("side\n", encoding="utf-8")
    side = _commit(repo, RECEIPT)
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "side", "-m", "merge side")
    base, _line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == side, (
        "a merge head's second parent is a strict ancestor of the head: its receipt is the floor, "
        f"not the older receipt on the first-parent line ({base})"
    )


def test_a_shallow_clone_falls_back_to_the_pr_base(repo: Path, tmp_path: Path) -> None:
    _receipt(repo, "land-77")
    _work(repo, "the lane's own commit")
    clone = tmp_path / "shallow"
    ran = proc.run(
        ("git", "clone", "-q", "--depth", "1", repo.as_uri(), str(clone)),
        cwd=tmp_path,
        timeout=60,
    )
    assert ran.code == 0, ran.stderr
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=clone)
    assert base == PR_BASE, "depth-1 reaches no receipt; the PR base is the fallback"
    assert "no land-suite receipt" in line, line


def test_a_git_error_falls_back_to_the_pr_base_like_no_receipt(repo: Path) -> None:
    _receipt(repo, "land-77")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, head="no-such-ref", root=repo)
    assert base == PR_BASE, "a failed git log is no receipt, never a guessed base"
    assert "no land-suite receipt" in line, line


def test_a_push_run_compares_with_the_last_landed_receipt(repo: Path) -> None:
    _receipt(repo, "land-77")
    floor = _receipt(repo, "land-78")
    _work(repo, "the merged push head")
    base, line = land_floor.resolve(BEFORE, "", root=repo)
    assert base == floor, "a push run compares with the last landed floor, not its before sha"
    assert line == (
        f"land-check base: {floor} (last landed floor; "
        f"push before {BEFORE} reserved for the seam gate)"
    ), line


def test_a_push_run_without_a_receipt_falls_back_to_its_before_sha(repo: Path) -> None:
    _work(repo, "a push with no land-suite receipt")
    base, line = land_floor.resolve(BEFORE, "", root=repo)
    assert base == BEFORE, "with no receipt before HEAD the push before sha is the only base left"
    assert line == (
        f"land-check base: {BEFORE} (no land-suite receipt before HEAD, push before sha fallback)"
    ), line


def test_a_shallow_push_clone_falls_back_to_its_before_sha(repo: Path, tmp_path: Path) -> None:
    _receipt(repo, "land-77")
    _work(repo, "the merged push head")
    clone = tmp_path / "shallow"
    ran = proc.run(
        ("git", "clone", "-q", "--depth", "1", repo.as_uri(), str(clone)),
        cwd=tmp_path,
        timeout=60,
    )
    assert ran.code == 0, ran.stderr
    base, line = land_floor.resolve(BEFORE, "", root=clone)
    assert base == BEFORE, "depth-1 reaches no receipt; the push before sha is the fallback"
    assert "no land-suite receipt" in line and "push before sha fallback" in line, line


def test_a_git_error_on_a_push_falls_back_to_its_before_sha(repo: Path) -> None:
    _receipt(repo, "land-77")
    base, line = land_floor.resolve(BEFORE, "", head="no-such-ref", root=repo)
    assert base == BEFORE, "a failed git log is no receipt, never a guessed base"
    assert "no land-suite receipt" in line and "push before sha fallback" in line, line


def test_the_cli_prints_the_floor_to_stdout_and_the_line_to_stderr(repo: Path) -> None:
    floor = _receipt(repo, "land-77")
    _receipt(repo, "land-78")
    ran = proc.run(
        [
            sys.executable,
            str(SCRIPTS / "land_floor.py"),
            "--compare-base",
            PR_BASE,
            "--pr-base",
            PR_BASE,
        ],
        cwd=repo,
        timeout=60,
    )
    assert ran.code == 0, ran.stderr
    assert str(ran.stdout).strip() == floor, (ran.stdout, ran.stderr)
    assert f"land-check base: {floor} (last landed floor" in str(ran.stderr), ran.stderr
