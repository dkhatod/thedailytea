"""The derived picture store is anchored to application data, never the process cwd."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services.derived_pictures import root_from_env
from app.services.picture_facts_store import PictureFactsStore


def _without_store_env(monkeypatch: pytest.MonkeyPatch, home: Path) -> None:
    for name in ("DERIVED_PICTURE_DIR", "TDT_DATA_DIR", "XDG_DATA_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(home))


def test_the_default_store_is_anchored_to_app_data_and_ignores_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without_store_env(monkeypatch, tmp_path / "home")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    first = tmp_path / "worktree-a"
    second = tmp_path / "worktree-b"
    first.mkdir()
    second.mkdir()

    monkeypatch.chdir(first)
    from_first = root_from_env()
    monkeypatch.chdir(second)
    from_second = root_from_env()

    assert from_first.is_absolute()
    assert from_first == from_second == tmp_path / "xdg" / "dailytea" / "derived-pictures"


def test_an_explicit_data_root_is_cwd_independent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without_store_env(monkeypatch, tmp_path / "home")
    data_root = tmp_path / "application-data"
    monkeypatch.setenv("TDT_DATA_DIR", str(data_root))
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    monkeypatch.chdir(first)
    from_first = root_from_env()
    monkeypatch.chdir(second)
    from_second = root_from_env()
    assert from_first == from_second == data_root / "derived-pictures"


def test_the_explicit_derived_picture_dir_still_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without_store_env(monkeypatch, tmp_path / "home")
    monkeypatch.setenv("TDT_DATA_DIR", str(tmp_path / "data"))
    explicit = tmp_path / "explicit-derived"
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(explicit))
    assert root_from_env() == explicit


def test_a_cold_process_and_a_warm_process_read_the_same_anchored_picture_facts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without_store_env(monkeypatch, tmp_path / "home")
    monkeypatch.setenv("TDT_DATA_DIR", str(tmp_path / "data"))
    address = "https://example.test/anchored.jpg"
    facts = {"capacity": {"px_w": 1200, "px_h": 800}}
    warm_cwd = tmp_path / "warm"
    cold_cwd = tmp_path / "cold"
    warm_cwd.mkdir()
    cold_cwd.mkdir()
    monkeypatch.chdir(warm_cwd)
    PictureFactsStore.at().write(address, facts, content_digest="a" * 64, measured_at=100.0)
    monkeypatch.chdir(cold_cwd)
    stored = PictureFactsStore.at().read(address)
    assert stored is not None and stored.facts == facts
