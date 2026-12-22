"""Which base a landing floor uses: the PR base on pull requests, the last landed floor on pushes.

Owner ruling (21 Dec, fixing PR #142): a PR floor uses `github.event.pull_request.base.sha`
(`--pr-base`), not a landed receipt from its ancestry. PR #142 was based on `856180c` but CI
selected `8d4259bc`, so owner-tests selected history the PR did not change. A push still uses the
last landed land-suite receipt, falling back to its before sha when none exists. Every case builds
a real git repository in `tmp_path` and asks the one owner, `scripts/land_floor.py`.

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


def test_a_pr_head_that_is_a_receipt_compares_with_its_pr_base(repo: Path) -> None:
    _receipt(repo, "land-77")
    _work(repo, "land-78 work")
    _receipt(repo, "land-78")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE, "the PR run compares with the PR base, not a landed receipt"
    assert line == (
        f"land-check base: {PR_BASE} (PR base; last landed floor reserved for pushes)"
    ), line


def test_a_pr_head_above_the_receipt_compares_with_its_pr_base(repo: Path) -> None:
    _receipt(repo, "land-77")
    _work(repo, "the lane's own commit")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE, "a PR's base is the PR base, never a receipt in its ancestry"
    assert "(PR base;" in line, line


def test_a_stacked_revamp_pr_uses_its_base_not_an_older_landed_receipt(repo: Path) -> None:
    receipt = _receipt(repo, "land-79")
    base_commit = _work(repo, "PR base 856180c")
    _work(repo, "PR head 41c224cc1")
    base, line = land_floor.resolve(base_commit, base_commit, root=repo)
    assert base == base_commit and base != receipt, (
        f"a PR stacked on {base_commit[:9]} compared with {base[:9]} (receipt {receipt[:9]})"
    )
    assert "(PR base;" in line, line


def test_a_history_with_one_receipt_uses_the_pr_base(repo: Path) -> None:
    _receipt(repo, "the only receipt")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE, "the PR base is still the PR base"
    assert "(PR base;" in line, line


def test_a_walls_receipt_is_not_the_land_suite_floor(repo: Path) -> None:
    floor = _receipt(repo, "land-77")
    _receipt(repo, "walls", WALLS)
    base, _line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE and base != floor, (
        "the PR base wins over every receipt; a walls receipt is not a land-suite floor either"
    )


def test_a_repository_with_no_receipt_at_all_uses_the_pr_base(repo: Path) -> None:
    _work(repo, "a lane branch off main with no receipt in its history")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE, line


def test_a_merge_commit_pr_head_still_uses_the_pr_base(repo: Path) -> None:
    _receipt(repo, "land-77")
    _work(repo, "the lane's own commit")
    _git(repo, "checkout", "-qb", "side")
    (repo / "side.txt").write_text("side\n", encoding="utf-8")
    side = _commit(repo, RECEIPT)
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "side", "-m", "merge side")
    base, _line = land_floor.resolve(PR_BASE, PR_BASE, root=repo)
    assert base == PR_BASE and base != side, (
        f"a PR compare base is the PR base, not a receipt from a merged side branch ({base})"
    )


def test_a_shallow_clone_uses_the_pr_base(repo: Path, tmp_path: Path) -> None:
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
    assert base == PR_BASE, "depth-1 still uses the PR base"
    assert "(PR base;" in line, line


def test_a_git_error_still_uses_the_pr_base(repo: Path) -> None:
    _receipt(repo, "land-77")
    base, line = land_floor.resolve(PR_BASE, PR_BASE, head="no-such-ref", root=repo)
    assert base == PR_BASE, "a bad head does not make the PR base a guessed one"
    assert "(PR base;" in line, line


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
    assert str(ran.stdout).strip() == PR_BASE, (ran.stdout, ran.stderr)
    assert f"land-check base: {PR_BASE} (PR base;" in str(ran.stderr), ran.stderr
    assert floor
