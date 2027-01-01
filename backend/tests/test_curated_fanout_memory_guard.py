"""The compose default is serial until profile data or an explicit override asks to fan out."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.curated.runtime import fanout


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (fanout.ENV, "TDTOBS_PROFILE", "CI"):
        monkeypatch.delenv(name, raising=False)


def _table(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "harness.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_pytest_max_njobs_does_not_widen_compose_fanout(monkeypatch, tmp_path) -> None:
    body = '[capacity]\nprofile = "laptop-shared"\n[profile.laptop-shared]\nmax_njobs = 3\n'
    monkeypatch.setattr(fanout, "TABLE", _table(tmp_path, body))
    assert fanout.resolve_width() == 1
    assert isinstance(fanout.executor(), fanout.SerialExecutor)


def test_ci_without_a_compose_rung_stays_serial_not_cores(monkeypatch, tmp_path) -> None:
    body = '[capacity]\nprofile = "laptop-shared"\n[profile.laptop-shared]\nmax_njobs = 3\n'
    monkeypatch.setenv("TDTOBS_PROFILE", "ci")
    monkeypatch.setattr(fanout, "TABLE", _table(tmp_path, body))
    assert fanout.resolve_width() == 1


def test_profile_compose_workers_data_selects_the_width(monkeypatch, tmp_path) -> None:
    body = (
        '[capacity]\nprofile = "laptop-shared"\n'
        "[profile.laptop-shared]\nmax_njobs = 3\ncompose_workers = 2\n"
        "[profile.laptop-solo]\ncompose_workers = 1\n"
    )
    monkeypatch.setattr(fanout, "TABLE", _table(tmp_path, body))
    assert fanout.resolve_width() == 2 and fanout.executor().width == 2
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-solo")
    assert fanout.resolve_width() == 1
    monkeypatch.setenv(fanout.ENV, "3")
    assert fanout.resolve_width() == 3
