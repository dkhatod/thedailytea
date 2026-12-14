"""Where a run's shared directories are, when the lane is in a worktree (`common.home`).

`git coworktree add` carries `.worktreeinclude` and not `.cache`, so a linked worktree starts
with an empty lake and a COPY of `harness-local/`. These are the falsifiers of the resolution
that fixes it: the clone is named, the checkout that has the lake registers itself once, and a
checkout with neither answer terminates at the clone rather than searching for one.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tdt_test_visibility import home  # noqa: E402


def linked_worktree(tmp_path: Path) -> tuple[Path, Path]:
    """A clone with one linked worktree, as `git coworktree add` leaves them."""
    clone = tmp_path / "clone"
    (clone / ".git" / "worktrees" / "lane").mkdir(parents=True)
    linked = tmp_path / "wt-lane"
    linked.mkdir()
    (linked / ".git").write_text(f"gitdir: {clone / '.git' / 'worktrees' / 'lane'}\n")
    return clone, linked


def test_a_linked_worktree_reads_the_clone_it_came_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`git coworktree add` does not carry `.cache`, so a worktree started with an empty lake.

    Six `NOT MEASURED` rows in one lane's page were a lake that existed a directory away. The
    `.git` pointer file is the whole evidence that a directory is a linked worktree.
    """
    monkeypatch.delenv("TDT_VISIBILITY_HOME", raising=False)
    clone, linked = linked_worktree(tmp_path)

    assert home.clone_root(linked) == clone
    assert home.clone_root(clone) == clone, "the main checkout is its own clone"


def test_the_checkout_with_the_lake_registers_itself_for_every_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """First writer wins, and only a checkout that has a LAKE may write.

    The main checkout is not the answer on a machine with 120 worktrees: the lakes are wherever
    the lanes work, so the fact is recorded once in the shared git dir, beside `tea-lanes`.
    """
    monkeypatch.delenv("TDT_VISIBILITY_HOME", raising=False)
    clone, worker = linked_worktree(tmp_path)
    (worker / ".cache" / "tdt-visibility").mkdir(parents=True)
    (worker / ".cache" / "tdt-visibility" / "visibility.duckdb").write_text("")

    assert home.shared_checkout(worker) == worker
    assert (clone / ".git" / home.POINTER).read_text().strip() == str(worker)
    assert home._recorded(worker) == worker, "a worktree with no lake of its own inherits it"


def test_a_worktree_with_no_lake_and_no_record_falls_back_to_the_clone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fallback is honest and terminates: no lake, no record, so the clone's own path."""
    monkeypatch.delenv("TDT_VISIBILITY_HOME", raising=False)
    clone, linked = linked_worktree(tmp_path)

    assert home.shared_checkout(linked) == clone
    assert not (clone / ".git" / home.POINTER).exists(), "an empty checkout registers nothing"
