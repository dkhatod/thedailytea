"""Where an evidence run writes: the tree the owner reads, never a worktree's private copy.

A linked worktree gets its own gitignored `harness-local/`, so a compose started from one wrote a
fresh index and fifteen megabytes of sheets into a directory nobody opens. These tests prove the
default names a tree that already holds the instrument's evidence (or the primary checkout when
none does), and that `--out` is still the override. They live beside the instrument's other tests
rather than inside them because the rule is about the evidence home, not about the comparison.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(SCRIPTS / "edition_reel"))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))
sys.path.insert(0, str(SCRIPTS.parent))

import engine_ab  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]


def _git(argv: list[str], env: dict[str, str] | None = None) -> None:
    """One fixture command against a scratch repository; a nonzero code fails the test here."""
    ran = proc.run(["git", *argv], env=env)
    assert ran.code == 0, ran.output


#: A scratch repo's commits must not depend on the machine having a git identity configured.
_IDENTITY = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@t",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@t",
}


def _repo(tmp_path: Path) -> Path:
    """A real repository with one commit: `git worktree add` refuses an unborn HEAD."""
    root = tmp_path / "main"
    root.mkdir()
    _git(["init", "-q", str(root)])
    _git(["-C", str(root), "commit", "-q", "--allow-empty", "-m", "x"], env=_IDENTITY)
    return root


def test_the_evidence_dir_defaults_to_the_checkout_the_owner_reads(tmp_path: Path) -> None:
    """A worktree's own `harness-local/` is a private copy; the owner reads the main checkout.

    Composing from a worktree with the old default wrote a fresh index and fifteen megabytes of
    sheets into the worktree's private copy of `harness-local/evidence/engine-ab`, where nobody
    looks, and the rule for evidence is that it lands beside the ruling. `--out` still overrides.
    """
    main = _repo(tmp_path)
    linked = tmp_path / "wt"
    _git(["-C", str(main), "worktree", "add", "-q", "-b", "lane", str(linked)])
    found = engine_ab.shared_root(linked)
    assert found.resolve() == main.resolve(), "a worktree with no evidence of its own borrows it"
    assert engine_ab.shared_root(main).resolve() == main.resolve(), "a checkout names itself"
    assert Path("harness-local") / "evidence" / "engine-ab" == engine_ab.EVIDENCE
    assert (engine_ab.shared_root(main) / engine_ab.EVIDENCE) == main / engine_ab.EVIDENCE
    assert engine_ab.shared_root(tmp_path / "nowhere").resolve() == (tmp_path / "nowhere").resolve()


def test_the_evidence_dir_stays_where_it_already_is(tmp_path: Path) -> None:
    """Once a tree holds the evidence, a run in another worktree must not start a second copy."""
    main = _repo(tmp_path)
    linked = tmp_path / "wt"
    _git(["-C", str(main), "worktree", "add", "-q", "-b", "lane", str(linked)])
    (linked / engine_ab.EVIDENCE).mkdir(parents=True)
    assert engine_ab.shared_root(linked).resolve() == linked.resolve(), "the running worktree wins"
    assert engine_ab.shared_root(main).resolve() == linked.resolve(), (
        "the primary checkout follows the evidence rather than opening a second copy"
    )
