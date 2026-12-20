"""The probes digest invalidates the reel's bundle identity on the station code it reads."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))

import compose_days  # noqa: E402
import stages  # noqa: E402

PROBES = REPO / "backend" / "app" / "curated" / "probes"


def _repo_copy(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    probes = root / "backend" / "app" / "curated" / "probes"
    shutil.copytree(PROBES, probes, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
    return root, probes


def _order_copy(root: Path, names: tuple[str, ...]) -> None:
    probes = root / "backend" / "app" / "curated" / "probes"
    probes.mkdir(parents=True)
    for name in names:
        (probes / name).write_text(f"value = {name!r}\n")


def test_probes_digest_hashes_python_baseline_and_file_set(tmp_path: Path) -> None:
    root, probes = _repo_copy(tmp_path)
    names = [path.relative_to(root).as_posix() for path in stages.probes_files(root)]
    assert "backend/app/curated/probes/pagelint_baseline.json" in names
    base = stages.probes_key(root)

    review = probes / "review.py"
    original = review.read_text()
    review.write_text(original + "\n_extra = 1\n")
    after_python = stages.probes_key(root)
    assert after_python != base

    baseline = probes / "pagelint_baseline.json"
    baseline.write_text(baseline.read_text() + "\n")
    after_baseline = stages.probes_key(root)
    assert after_baseline != after_python

    added = probes / "new_probe.py"
    added.write_text("x = 1\n")
    after_add = stages.probes_key(root)
    assert after_add != after_baseline

    renamed = probes / "renamed_probe.py"
    added.rename(renamed)
    after_rename = stages.probes_key(root)
    assert after_rename != after_add

    renamed.unlink()
    after_delete = stages.probes_key(root)
    assert after_delete != after_rename


def test_probes_digest_ignores_order_and_bytecode(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    _order_copy(first, ("a.py", "b.py"))
    _order_copy(second, ("b.py", "a.py"))
    assert stages.probes_key(first) == stages.probes_key(second)
    before = stages.probes_key(first)
    probes = first / "backend" / "app" / "curated" / "probes"
    cache = probes / "__pycache__"
    cache.mkdir()
    (cache / "a.cpython-313.pyc").write_bytes(b"bytecode")
    (probes / "a.pyc").write_bytes(b"bytecode")
    (probes / "b.pyo").write_bytes(b"bytecode")
    assert stages.probes_key(first) == before


def test_probes_digest_refuses_a_symlink_escape(tmp_path: Path) -> None:
    root, probes = _repo_copy(tmp_path)
    outside = tmp_path / "outside.py"
    outside.write_text("secret = 1\n")
    (probes / "escape.py").symlink_to(outside)
    with pytest.raises(ValueError, match="escape"):
        stages.probes_key(root)


def test_engine_key_carries_the_separate_probes_digest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert compose_days.engine_key() == (
        f"{stages.bundle_key()}:{stages.probes_key()}:{compose_days.composer_key()}"
    )
    monkeypatch.setattr(stages, "probes_key", lambda *args, **kwargs: "probe-digest")
    assert compose_days.engine_key() == (
        f"{stages.bundle_key()}:probe-digest:{compose_days.composer_key()}"
    )


def test_the_composer_fingerprint_covers_the_new_cache_modules() -> None:
    names = {path.name for path in compose_days.COMPOSER_FILES}
    assert {"day_input.py", "cached_bundle.py", "probes_digest.py"} <= names


def test_probes_are_not_a_stage_data_directory() -> None:
    assert "styles" in stages._NOT_DATA
    assert "probes" in stages._NOT_DATA
    assert "dev" not in stages._NOT_DATA


def test_the_composer_s_own_source_moves_the_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert str(compose_days.__file__) in {str(one) for one in compose_days.COMPOSER_FILES}
    same_dir = tmp_path / "same"
    same_dir.mkdir()
    same = same_dir / "compose_days.py"
    same.write_text(Path(str(compose_days.__file__)).read_text())
    monkeypatch.setattr(compose_days, "COMPOSER_FILES", (same,))
    before = compose_days.engine_key()
    assert compose_days.engine_key() == before

    changed = tmp_path / "changed"
    changed.mkdir()
    written = changed / "compose_days.py"
    written.write_text(Path(str(compose_days.__file__)).read_text() + "\n# a changed composer\n")
    monkeypatch.setattr(compose_days, "COMPOSER_FILES", (written,))
    assert compose_days.engine_key() != before
