"""Wave source equivalence: base-merge tip acceptance, precheck timing and refusal cleanup."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import test_wave_materialize as twm  # noqa: E402  # pyrefly: ignore[missing-import]
import wave_materialize as wm  # noqa: E402  # pyrefly: ignore[missing-import]

BASE = twm.BASE
_run = twm._run
_repo = twm._repo
_branch = twm._branch
_review = twm._review
_entry = twm._entry
_commit_paths = twm._commit_paths
_materialize = twm._materialize
_wave = twm._wave


def _advance_base(root: Path, origin: Path, files: dict[str, str]) -> str:
    _run(root, "checkout", "-q", BASE)
    for rel, text in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _run(root, "add", "-A")
    _run(root, "commit", "-qm", "base advance")
    new_base = _run(root, "rev-parse", "HEAD")
    _run(root, "push", "-q", "origin", f"{BASE}:refs/heads/{BASE}")
    return new_base


def test_base_only_source_addition_is_preserved_as_base_merge_exact(tmp_path: Path) -> None:
    root, origin, base = _repo(tmp_path)
    head = _branch(
        root,
        "lane/pr207",
        {
            "harness/scripts.toml": (
                'header = 1\ncompose_ext_names = { role = "library" }\n'
                "body1 = 1\nbody2 = 1\nbody3 = 1\nfooter = 1\n"
            )
        },
        base=base,
    )
    new_base = _advance_base(
        root,
        origin,
        {
            "harness/scripts.toml": (
                'header = 1\nbody1 = 1\nbody2 = 1\nbody3 = 1\nfooter = 1\next = { role = "gate" }\n'
            )
        },
    )
    reviews = tmp_path / "reviews"
    review = _review(reviews, 207, head)
    prs: list[dict[str, Any]] = [{"pr": 207, "head": head}]
    entries = [_entry(207, head, review)]
    receipt = tmp_path / "receipt.json"
    assert _materialize(root, origin, new_base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    row = data["source_equivalence"]["prs"]["207"]["source_files"]["harness/scripts.toml"]
    assert row["status"] == "base_merge_exact"
    tip = _run(root, "show", f"{data['wave_tip']}:harness/scripts.toml")
    assert 'ext = { role = "gate" }' in tip and "compose_ext_names" in tip


def test_stale_head_only_declared_delta_passes_when_base_merge_preserves_pr_hunks(
    tmp_path: Path,
) -> None:
    root, origin, base = _repo(tmp_path)
    head = _branch(
        root,
        "lane/pr211",
        {
            "pyproject.toml": (
                'header = 1\nrow211 = "derived-check"\n'
                "body1 = 1\nbody2 = 1\nbody3 = 1\nfooter = 1\n"
            )
        },
        base=base,
    )
    head_blob = _run(root, "rev-parse", f"{head}:pyproject.toml")
    new_base = _advance_base(
        root,
        origin,
        {
            "pyproject.toml": (
                'header = 1\nbody1 = 1\nbody2 = 1\nbody3 = 1\nfooter = 1\nbase206 = "edit"\n'
            )
        },
    )
    reviews = tmp_path / "reviews"
    review = _review(
        reviews,
        211,
        head,
        delta={
            "reviewed_parent": base,
            "delta_kind": "declared-sync",
            "delta_files": [],
            "delta_derived_files": [],
            "delta_semantic_blobs": {"pyproject.toml": head_blob},
            "delta_evidence": "reviewed head blob only",
        },
    )
    prs: list[dict[str, Any]] = [{"pr": 211, "head": head}]
    entries = [_entry(211, head, review)]
    receipt = tmp_path / "receipt.json"
    assert _materialize(root, origin, new_base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    row = data["source_equivalence"]["prs"]["211"]["source_files"]["pyproject.toml"]
    assert row["status"] == "base_merge_exact"
    tip = _run(root, "show", f"{data['wave_tip']}:pyproject.toml")
    assert 'base206 = "edit"' in tip and 'row211 = "derived-check"' in tip


def test_precheck_refuses_before_worktree_codegen_rederive_and_leaves_no_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {"shared.py": "A = 2\nX1 = 1\nX2 = 1\nX3 = 1\nX4 = 1\nZ = 1\n"},
        {"shared.py": "A = 1\nX1 = 1\nX2 = 1\nX3 = 1\nX4 = 1\nZ = 2\n"},
    )
    called: list[str] = []
    commands = wm.Commands(
        codegen=lambda tree: (called.append("codegen") or 0, "never"),
        size_pins=lambda _tree, _why: (called.append("size_pins") or 0, "never"),
        rederive_commit=lambda tree: (called.append("rederive") or 0, "never"),
        rederive_check=lambda tree: (called.append("check") or 0, "never"),
        docs_drift=lambda tree: (called.append("drift") or 0, "never"),
    )
    assert (
        _materialize(
            root,
            origin,
            base,
            prs,
            entries,
            reviews,
            receipt,
            tmp_path,
            commands=commands,
            branch="wave/precheck-mismatch",
        )
        == 1
    )
    assert "source-equivalence mismatch" in capsys.readouterr().err
    assert called == []
    assert not receipt.exists()
    assert _run(root, "branch", "--list", "wave/precheck-mismatch") == ""
    assert _run(root, "ls-remote", "origin", "refs/heads/wave/precheck-mismatch") == ""
    assert _run(root, "worktree", "list").count("wave-materialize-") == 0
    assert list(tmp_path.glob("wave-materialize-*")) == []


def test_refusal_after_branch_and_worktree_creation_cleans_branch_worktree_receipt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {"backend/app/source1.py": "VALUE = 2\n"},
        {"backend/app/source2.py": "VALUE = 3\n"},
    )
    called: list[str] = []

    def codegen(tree: Path) -> tuple[int, str]:
        called.append("codegen")
        return 0, "fake codegen"

    def rederive_commit(tree: Path) -> tuple[int, str]:
        called.append("rederive")
        (tree / "backend/app/source1.py").write_text("TAMPERED = 9\n", encoding="utf-8")
        _commit_paths(tree, ["backend/app/source1.py"], "tampered rederive")
        return 0, "fake rederive"

    commands = wm.Commands(
        codegen=codegen,
        size_pins=lambda _tree, _why: (called.append("size_pins") or 0, "never"),
        rederive_commit=rederive_commit,
        rederive_check=lambda tree: (0, "clean"),
        docs_drift=lambda tree: (0, "no drift"),
    )
    assert (
        _materialize(
            root,
            origin,
            base,
            prs,
            entries,
            reviews,
            receipt,
            tmp_path,
            commands=commands,
            branch="wave/post-refusal",
        )
        == 1
    )
    assert "source-equivalence mismatch" in capsys.readouterr().err
    assert called == ["codegen", "size_pins", "rederive"]
    assert not receipt.exists()
    assert _run(root, "branch", "--list", "wave/post-refusal") == ""
    assert _run(root, "ls-remote", "origin", "refs/heads/wave/post-refusal") == ""
    assert _run(root, "worktree", "list").count("wave-materialize-") == 0
    assert list(tmp_path.glob("wave-materialize-*")) == []
