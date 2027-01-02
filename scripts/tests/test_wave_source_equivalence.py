"""Wave source equivalence: base-merge tip acceptance, precheck timing and refusal cleanup."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive  # noqa: E402  # pyrefly: ignore[missing-import]
import test_wave_materialize as twm  # noqa: E402  # pyrefly: ignore[missing-import]
import wave_materialize as wm  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BASE = twm.BASE
_run = twm._run
_repo = twm._repo
_branch = twm._branch
_review = twm._review
_entry = twm._entry
_commit_paths = twm._commit_paths
_materialize = twm._materialize
_wave = twm._wave


def _dated_env(author: str, committer: str | None = None) -> dict[str, str]:
    return {
        **os.environ,
        "GIT_AUTHOR_DATE": author,
        "GIT_COMMITTER_DATE": committer or author,
    }


def _run_env(root: Path, *args: str, env: dict[str, str] | None = None) -> str:
    done = proc.run(("git", *args), cwd=root, timeout=60, env=env)
    assert done.code == 0, (args, done.stdout, done.stderr)
    return str(done.stdout).strip()


def _dated_repo(
    tmp_path: Path, base_date: str, extra_files: dict[str, str]
) -> tuple[Path, Path, str]:
    root, origin, _base = _repo(tmp_path)
    _run(root, "checkout", "-q", BASE)
    for rel, text in extra_files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _run(root, "add", "-A")
    _run_env(root, "commit", "--amend", "--no-edit", env=_dated_env(base_date))
    base = _run_env(root, "rev-parse", "HEAD")
    _run(root, "push", "-q", "--force", "origin", f"{BASE}:refs/heads/{BASE}")
    return root, origin, base


def _dated_branch(
    root: Path,
    name: str,
    files: dict[str, str],
    *,
    base: str,
    date: str,
    author_date: str | None = None,
) -> str:
    _run(root, "checkout", "-q", "-B", name, base)
    for rel, text in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _run(root, "add", "-A")
    _run_env(root, "commit", "-qm", name, env=_dated_env(author_date or date, date))
    sha = _run_env(root, "rev-parse", "HEAD")
    _run(root, "checkout", "-q", BASE)
    return sha


@pytest.fixture(scope="module")
def sweep() -> Any:
    spec = importlib.util.spec_from_file_location(
        "check_doc_freshness_wave_test", REPO / "scripts" / "check_doc_freshness.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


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


@pytest.mark.parametrize(
    ("delta", "refused"),
    [
        (
            {
                "reviewed_parent": "{head}",
                "delta_kind": "declared-sync",
                "delta_files": [],
                "delta_derived_files": [],
                "delta_semantic_blobs": {"pyproject.toml": "{blob}"},
                "delta_evidence": "reviewed head blob only",
            },
            "legacy_delta_declarations_refused",
        ),
        ({"delta_of": "{head}"}, "legacy_delta_declarations_refused"),
        (
            {"reviewed_parent": "{head}", "delta_files": ["pyproject.toml"]},
            "legacy_delta_declarations_refused",
        ),
        (
            {
                "reviewed_parent": "{head}",
                "delta_files": ["pyproject.toml"],
                "delta_receipt": {"schema": "delta-review/v1"},
            },
            "",
        ),
    ],
)
def test_delta_metadata_schema_strict_v1_and_base_merge_exact(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    delta: dict[str, object],
    refused: str,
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
    meta = json.loads(json.dumps(delta).replace("{head}", head).replace("{blob}", head_blob))
    review = _review(reviews, 211, head, delta=meta)
    prs: list[dict[str, Any]] = [{"pr": 211, "head": head}]
    entries = [_entry(211, head, review)]
    receipt = tmp_path / "receipt.json"
    code = _materialize(root, origin, new_base, prs, entries, reviews, receipt, tmp_path)
    if refused:
        assert code == 1
        assert refused in capsys.readouterr().err
        assert not receipt.exists()
        assert _run(root, "branch", "--list", "wave/test") == ""
        return
    assert code == 0, capsys.readouterr()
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


def test_wave_source_commit_dates_keep_pr_head_provenance_and_doc_freshness(
    tmp_path: Path, sweep: Any
) -> None:
    doc_one = (
        "---\ngoverns: backend/app/source1.py\nverified: 2026-12-20\n---\n\n"
        "# Source one\n\nContract.\n"
    )
    doc_two = (
        "---\ngoverns: backend/app/source2.py\nverified: 2026-12-19\n---\n\n"
        "# Source two\n\nContract.\n"
    )
    root, origin, base = _dated_repo(
        tmp_path,
        "2026-12-14T12:00:00+00:00",
        {"docs/source-one.md": doc_one, "docs/source-two.md": doc_two},
    )
    h1 = _dated_branch(
        root,
        "lane/one",
        {"backend/app/source1.py": "VALUE = 2\n"},
        base=base,
        date="2026-12-20T15:00:00+00:00",
    )
    h2 = _dated_branch(
        root,
        "lane/two",
        {"backend/app/source2.py": "VALUE = 3\n"},
        base=base,
        date="2026-12-19T09:30:00+00:00",
        author_date="2026-12-18T21:00:00+00:00",
    )
    assert not sweep.scan(root).drift
    reviews = tmp_path / "reviews"
    r1 = _review(reviews, 1, h1)
    r2 = _review(reviews, 2, h2)
    prs: list[dict[str, Any]] = [{"pr": 1, "head": h1}, {"pr": 2, "head": h2}]
    entries = [_entry(1, h1, r1), _entry(2, h2, r2)]
    receipt = tmp_path / "receipt.json"
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    assert data["source_equivalence"]["all_preserved"] is True
    steps = data["steps"]
    assert [step["head"] for step in steps] == [h1, h2]
    for step, head in zip(steps, (h1, h2), strict=True):
        head_stamp = _run(root, "show", "-s", "--format=%aI|%cI", head)
        wave_stamp = _run(root, "show", "-s", "--format=%aI|%cI", step["commit"])
        assert wave_stamp == head_stamp
    assert _run(root, "show", "-s", "--format=%aI|%cI", h2) == (
        "2026-12-18T21:00:00Z|2026-12-19T09:30:00Z"
    )
    assert _run(root, "rev-parse", f"{steps[0]['commit']}^") == base
    assert _run(root, "rev-parse", f"{steps[1]['commit']}^") == steps[0]["commit"]
    assert data["source_only_tip"] == steps[-1]["commit"]
    _run(root, "checkout", "-q", "wave/test")
    scope = sweep.scan(root)
    assert not scope.drift, "\n".join(sweep.format(scope))


def _derived_rederive_commands(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(derive_manifest, "_openapi_codegen", lambda root, write: 0)
    monkeypatch.setattr(derive_manifest, "_schema_doc", lambda root, write: 0)
    monkeypatch.setattr(rederive, "_docs", lambda root, say: 0)
    monkeypatch.setattr(rederive, "_script_count", lambda root: 0)
    monkeypatch.setattr(rederive, "_reachable", lambda root: 0)
    monkeypatch.setattr(rederive, "_report", lambda root, clean: 0)
    monkeypatch.setattr(rederive, "_stamps", lambda root, clean: 0)
    monkeypatch.setattr(rederive, "_clean", lambda root: True)

    def codegen(tree: Path) -> tuple[int, str]:
        (tree / "openapi.json").write_text('{"openapi":"3.1.0"}\n', encoding="utf-8")
        return 0, "fake codegen"

    def rederive_commit(tree: Path) -> tuple[int, str]:
        code = rederive.main(["--commit"], root=tree)
        return code, f"rederive --commit exit {code}"

    return wm.Commands(
        codegen=codegen,
        size_pins=lambda _tree, _why: (0, "fake size pins"),
        rederive_commit=rederive_commit,
        rederive_check=lambda tree: (0, "clean"),
        docs_drift=lambda tree: (0, "no drift"),
    )


def test_wave_tip_rederive_commit_preserves_source_head_dates_and_freshness(
    tmp_path: Path, sweep: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    fresh_doc = (
        "---\ngoverns: openapi.json\nverified: 2026-12-20\n---\n\n"
        "# Fresh derived page\n\nContract.\n"
    )
    stale_doc = (
        "---\ngoverns: openapi.json\nverified: 2026-12-19\n---\n\n"
        "# Stale derived page\n\nContract.\n"
    )
    root, origin, base = _dated_repo(
        tmp_path,
        "2026-12-14T12:00:00+00:00",
        {"docs/fresh-derived.md": fresh_doc, "docs/stale-derived.md": stale_doc},
    )
    h1 = _dated_branch(
        root,
        "lane/one",
        {"backend/app/source1.py": "VALUE = 2\n"},
        base=base,
        date="2026-12-20T15:00:00+00:00",
        author_date="2026-12-18T21:00:00+00:00",
    )
    reviews = tmp_path / "reviews"
    r1 = _review(reviews, 1, h1)
    prs: list[dict[str, Any]] = [{"pr": 1, "head": h1}]
    entries = [_entry(1, h1, r1)]
    receipt = tmp_path / "receipt.json"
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
            commands=_derived_rederive_commands(monkeypatch),
            branch="wave/derived-dates",
        )
        == 0
    )
    data = json.loads(receipt.read_text(encoding="utf-8"))
    assert data["source_equivalence"]["all_preserved"] is True
    assert "openapi.json" in data["derived_changed_paths"]
    source_stamp = _run(root, "show", "-s", "--format=%aI|%cI", data["source_only_tip"])
    assert source_stamp == "2026-12-18T21:00:00Z|2026-12-20T15:00:00Z"
    assert data["wave_tip"] != data["source_only_tip"]
    assert _run(root, "show", "-s", "--format=%aI|%cI", data["wave_tip"]) == source_stamp
    _run(root, "checkout", "-q", "wave/derived-dates")
    scope = sweep.scan(root)
    drift = {one.doc: one for one in scope.drift}
    assert "docs/fresh-derived.md" not in drift
    assert "docs/stale-derived.md" in drift
    assert drift["docs/stale-derived.md"].since == date(2026, 12, 20)
    assert drift["docs/stale-derived.md"].path == "openapi.json"


def test_wave_source_commit_dates_keep_genuine_staleness_and_wave_order(
    tmp_path: Path, sweep: Any
) -> None:
    stale_doc = "---\ngoverns: backend/app/source1.py\nverified: 2026-12-19\n---\n\n# One\n"
    fresh_doc = "---\ngoverns: backend/app/source2.py\nverified: 2026-12-18\n---\n\n# Two\n"
    root, origin, base = _dated_repo(
        tmp_path,
        "2026-12-14T12:00:00+00:00",
        {"docs/one.md": stale_doc, "docs/two.md": fresh_doc},
    )
    h1 = _dated_branch(
        root,
        "lane/one",
        {"backend/app/source1.py": "VALUE = 2\n"},
        base=base,
        date="2026-12-20T15:00:00+00:00",
    )
    h2 = _dated_branch(
        root,
        "lane/two",
        {"backend/app/source2.py": "VALUE = 3\n"},
        base=base,
        date="2026-12-18T09:30:00+00:00",
    )
    reviews = tmp_path / "reviews"
    r1 = _review(reviews, 1, h1)
    r2 = _review(reviews, 2, h2)
    prs: list[dict[str, Any]] = [{"pr": 1, "head": h1}, {"pr": 2, "head": h2}]
    entries = [_entry(1, h1, r1), _entry(2, h2, r2)]
    receipt = tmp_path / "receipt.json"
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    steps = data["steps"]
    assert [step["pr"] for step in steps] == [1, 2]
    assert _run(root, "show", "-s", "--format=%cI", steps[0]["commit"]) == ("2026-12-20T15:00:00Z")
    assert _run(root, "show", "-s", "--format=%cI", steps[1]["commit"]) == ("2026-12-18T09:30:00Z")
    _run(root, "checkout", "-q", "wave/test")
    scope = sweep.scan(root)
    drift = {one.doc: one for one in scope.drift}
    assert "docs/one.md" in drift
    assert drift["docs/one.md"].since == date(2026, 12, 20)
    assert "docs/two.md" not in drift
