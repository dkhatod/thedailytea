"""Alias-bearing settings round-trip together and env spelling works."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Settings
from tests.test_config_roundtrip import aliased_values, make_settings


def test_every_alias_bearing_field_round_trips_together(tmp_path: Path) -> None:
    values = aliased_values(tmp_path)
    settings = make_settings(**values)
    round_tripped = Settings.model_validate(settings.model_dump())
    assert round_tripped == settings
    assert all(getattr(round_tripped, field) == value for field, value in values.items())


def test_the_alias_still_names_the_env_var(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TDT_CORPUS_DIR", str(tmp_path / "from-alias"))
    assert make_settings().corpus_dir == tmp_path / "from-alias"
