"""A matting failure reason stays distinct from an empty subject and a missing model."""

from __future__ import annotations

import pytest

from app.core import matte, matte_process


def test_a_child_failure_is_inference_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(matte, "available", lambda _row: True)
    monkeypatch.setattr(matte_process, "run_outcome", lambda *_a, **_k: (None, "inference_failed"))
    outcome = matte.attempt_of(matte.tools().rows[0], b"bytes")
    assert outcome.matte is None
    assert outcome.why == "inference_failed"
    assert matte.matte_of(matte.tools().rows[0], b"bytes") is None


def test_a_missing_model_is_model_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(matte, "available", lambda _row: False)
    monkeypatch.setattr(
        matte_process, "run_outcome", lambda *_a, **_k: pytest.fail("must not spawn")
    )
    outcome = matte.attempt_of(matte.tools().rows[0], b"bytes")
    assert outcome.matte is None
    assert outcome.why == "model_absent"
    assert matte.matte_of(matte.tools().rows[0], b"bytes") is None
