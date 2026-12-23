"""Where a run's shared directories are, when the lane is in a worktree (`common.home`).

`git coworktree add` carries `.worktreeinclude` and not `.cache`, so a linked worktree starts
with an empty lake and a COPY of `harness-local/`. These are the falsifiers of the resolution
that fixes it: the clone is named, the checkout that has the lake registers itself once, and a
checkout with neither answer terminates at the clone rather than searching for one.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.test_visibility import home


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
    monkeypatch.delenv("VISIBILITY_HOME", raising=False)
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
    monkeypatch.delenv("VISIBILITY_HOME", raising=False)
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
    monkeypatch.delenv("VISIBILITY_HOME", raising=False)
    clone, linked = linked_worktree(tmp_path)

    assert home.shared_checkout(linked) == clone
    assert not (clone / ".git" / home.POINTER).exists(), "an empty checkout registers nothing"


def test_the_runs_home_is_a_name_the_app_accepts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`Settings` dies on any unknown `TDT_*` name, so the parameter lives outside that namespace.

    The falsifier is the old name: with `TDT_VISIBILITY_HOME` exported, every process that then
    imported the app raised `unknown environment variable(s)` (`backend/app/config.py`), and
    `make test-visible` could not collect `harness/tests`. `VISIBILITY_HOME` is accepted and
    binds to no settings field.
    """
    backend = Path(__file__).resolve().parents[3] / "backend"
    if str(backend) not in sys.path:
        sys.path.append(str(backend))  # a checkout without the editable install
    from app.config import Settings

    # The subject is the parameter's namespace, not the calling shell: every other unknown `TDT_`
    # name is hidden first, so a caller's own tool parameters cannot answer for this one.
    known = {f"TDT_{name.upper()}" for name in Settings.model_fields}
    for name in sorted(os.environ):
        if name.startswith("TDT_") and name not in known and name != "TDT_VISIBILITY_HOME":
            monkeypatch.delenv(name)

    app_settings = {
        "database_url": "postgresql://user:pass@dead.invalid/db",
        "database_direct_url": "postgresql://user:pass@dead.invalid/db",
        "secrets_key": "k" * 32,
    }
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path))
    with pytest.raises(ValueError, match=r"unknown environment variable\(s\): TDT_VISIBILITY_HOME"):
        Settings(telemetry_dir="", **app_settings)

    monkeypatch.delenv("TDT_VISIBILITY_HOME")
    monkeypatch.setenv(home.HOME_ENV, str(tmp_path))
    assert not hasattr(Settings(telemetry_dir="", **app_settings), "visibility_home")
