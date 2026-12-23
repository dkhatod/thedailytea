"""A test never spends the machine's matte model unless it asks for one."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core import matte, matte_process


def test_a_test_does_not_see_the_machines_matte_models(
    tmp_path: Path, monkeypatch
) -> None:
    ambient = tmp_path / "ambient-models"
    ambient.mkdir()
    row = matte.tools().rows[0]
    (ambient / row.file).write_bytes(b"ambient model, must never be read")
    monkeypatch.setattr(matte, "DEFAULT_MODEL_DIR", str(ambient))
    assert Path(matte.model_dir()) != ambient
    assert matte.available(row) is False


def test_a_test_never_spawns_the_ambient_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ambient = tmp_path / "ambient-models"
    ambient.mkdir()
    row = matte.tools().rows[0]
    (ambient / row.file).write_bytes(b"ambient model, must never be read")
    monkeypatch.setattr(matte, "DEFAULT_MODEL_DIR", str(ambient))
    monkeypatch.setattr(
        matte_process, "run", lambda *_a, **_k: pytest.fail("ambient model must not spawn")
    )
    assert matte.matte_of(row, b"") is None
