"""Readiness truth for fresh worktrees: setup --check, the worker footer and symlink entries.

The probes are tested for their failure direction too: a partial node_modules tree or a missing
interpreter must be reported missing with the exact command, never as a green directory check.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import worktree_provision  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts.probes import setup_readiness as readiness  # noqa: E402


def _load_setup():
    spec = importlib.util.spec_from_file_location("tdt_setup_check", REPO / "scripts" / "setup.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


setup = _load_setup()


def test_frontend_ready_needs_the_binaries_not_just_the_directory(tmp_path: Path) -> None:
    modules = tmp_path / "node_modules"
    (modules / ".bin").mkdir(parents=True)
    assert not readiness.frontend_ready(tmp_path)
    (modules / ".bin" / "svelte-kit").write_text("")
    assert not readiness.frontend_ready(tmp_path)
    for name in readiness.FRONTEND_BINS:
        (modules / ".bin" / name).write_text("")
    assert readiness.frontend_ready(tmp_path)


def test_frontend_ready_rejects_a_symlinked_node_modules(tmp_path: Path) -> None:
    shared = tmp_path / "shared"
    bins = shared / ".bin"
    bins.mkdir(parents=True)
    for name in readiness.FRONTEND_BINS:
        (bins / name).write_text("")
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (worktree / "node_modules").symlink_to(shared)
    assert not readiness.frontend_ready(worktree)


def test_imports_work_rejects_a_missing_interpreter_and_imports_the_worker(tmp_path: Path) -> None:
    assert not readiness.imports_work(tmp_path / "missing-python", tmp_path)
    assert readiness.imports_work(Path(sys.executable), REPO)
    assert "app.worker" in readiness.IMPORTS


def test_findings_name_the_exact_remedies(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(readiness, "imports_work", lambda python, root: False)
    (tmp_path / ".env").write_text("")
    by_label = {finding.label: finding for finding in readiness.findings(tmp_path)}
    assert by_label["Python dependencies"].message == (
        "Python dependencies missing; run: uv sync --all-groups"
    )
    assert by_label["Frontend dependencies"].message == (
        "Frontend dependencies missing; run: rm -f frontend/node_modules && cd frontend && npm ci"
    )
    assert by_label[".env"].message == ".env present"


def test_setup_check_fails_on_missing_deps_and_passes_with_the_worker_footer(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(setup, "ROOT", tmp_path)
    monkeypatch.setattr(setup, "check_prerequisites", lambda report, *, choices: True)
    (tmp_path / ".env.example").write_text("")
    args = ["--check", "--db", "none", "--test-db", "skip"]
    assert setup.main(args) == 1
    err = capsys.readouterr().err
    assert (
        "Frontend dependencies missing; run: rm -f frontend/node_modules && cd frontend && npm ci"
        in err
    )

    (tmp_path / ".env").write_text("")
    python = tmp_path / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/sh\nexit 0\n")
    python.chmod(0o755)
    bins = tmp_path / "frontend" / "node_modules" / ".bin"
    bins.mkdir(parents=True)
    for name in readiness.FRONTEND_BINS:
        (bins / name).write_text("")
    assert setup.main(args) == 0
    out = capsys.readouterr().out
    assert "Start the three development servers" in out
    assert "make dev-worker" in out


def test_place_entry_keeps_a_symlink_to_a_shared_tree(tmp_path: Path) -> None:
    target = tmp_path / "shared" / "node_modules"
    target.mkdir(parents=True)
    (target / "marker").write_text("x")
    link = tmp_path / "source" / "frontend" / "node_modules"
    link.parent.mkdir(parents=True)
    link.symlink_to(target)
    dst = tmp_path / "tree" / "frontend" / "node_modules"
    dst.parent.mkdir(parents=True)
    readiness.place_entry(link, dst)
    assert dst.is_symlink()
    assert os.readlink(dst) == str(target)


def test_place_entry_clones_a_directory_on_darwin_through_proc(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple[str, ...]] = []

    class Done:
        code = 0

    monkeypatch.setattr(readiness.sys, "platform", "darwin")
    monkeypatch.setattr(
        readiness.proc, "run", lambda argv, **kw: calls.append(tuple(argv)) or Done()
    )
    src = tmp_path / "src"
    src.mkdir()
    readiness.place_entry(src, tmp_path / "dst")
    assert calls and calls[0][:2] == ("cp", "-cR")
    assert not (tmp_path / "dst").exists()


def test_worktree_provision_carries_a_symlink_entry_without_copying_its_target(
    tmp_path: Path,
) -> None:
    source, tree, target = tmp_path / "source", tmp_path / "tree", tmp_path / "shared"
    (source / "frontend").mkdir(parents=True)
    tree.mkdir()
    target.mkdir()
    (target / "marker").write_text("x")
    (source / ".env").write_text("A=1")
    (source / "frontend" / "node_modules").symlink_to(target)
    (source / ".worktreeinclude").write_text(".env\nfrontend/node_modules\n")
    assert worktree_provision.copy_entries(tree, source) == (".env", "frontend/node_modules")
    assert (tree / "frontend" / "node_modules").is_symlink()
