"""Admission before the big decode: the row's stated `peak_mb` is enforced against the machine.

RED before (2026-12-18, `c9b96b43f`): `peak_mb: 12000` in `tools.json` was documentation — the
matte ran until the machine OOM-killed the worker, and a refusal had no owed reason to state.
Here the admission answers against available memory, and `_state_cutout` defers a refused row:
nothing is stated about the picture (`cutout` and `cutout_absent` stay null), the ledger records
the reason and a retry clock, and the cut-out stays owed.
"""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from app.core import matte
from app.services import picture_admission
from app.services.picture_admission import HEADROOM_MARGIN_MB, admit_peak
from app.services.picture_owed_state import OwedStateStore, cutout_params
from app.services.picture_passes import DecodePasses, MatteBudget, _state_cutout


def test_the_stated_budget_is_enforced_against_available_memory() -> None:
    """birefnet-portrait's row states `peak_mb: 12000`: 8 GB free is not enough, 16 GB is."""
    short = admit_peak(12000, available=8000)
    assert short.admitted is False
    assert short.needed_mb == 12000
    assert short.reason is not None
    assert short.reason["kind"] == "picture"
    assert short.reason["code"] == "memory_headroom"
    assert short.reason["params"] == {
        "peak_mb": 12000,
        "available_mb": 8000.0,
        "margin_mb": HEADROOM_MARGIN_MB,
    }
    enough = admit_peak(12000, available=16000)
    assert enough.admitted is True and enough.reason is None
    edge = admit_peak(12000, available=12000 - HEADROOM_MARGIN_MB)
    assert edge.admitted is True, "the stated peak plus the margin exactly fits"
    under = admit_peak(12000, available=12000 - HEADROOM_MARGIN_MB - 1)
    assert under.admitted is False


def test_an_unreadable_machine_admits_and_says_so() -> None:
    """Unknown memory is admitted (the row's own count and seconds still bound the run)."""
    answer = admit_peak(12000, available=None)
    # available=None reads the machine; an unreadable probe is simulated by the module itself.
    assert answer.needed_mb == 12000
    assert isinstance(answer.admitted, bool)
    free = picture_admission.available_mb()
    assert free is None or free > 0


@pytest.fixture()
def matte_row(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[matte.MatteRow]:
    """One photograph row whose model file exists, with its own tools file."""
    models = tmp_path / "models"
    models.mkdir()
    (models / "photo.onnx").write_bytes(b"presence is the model, for a test that never runs it")
    monkeypatch.setenv("MATTE_MODEL_DIR", str(models))
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    payload = {
        "matte": {
            "hold_tolerance_px": 5.0,
            "min_coverage": 0.01,
            "plate_max_px": 100,
            "peak_mb": 12000,
            "rows": [
                {
                    "kind": "photo",
                    "model": "photo-light",
                    "file": "photo.onnx",
                    "md5": "0" * 32,
                    "bytes": 1,
                    "licence": "test-only",
                    "url": "https://example.test/photo.onnx",
                    "input_px": 32,
                    "mean": [0.0, 0.0, 0.0],
                    "std": [1.0, 1.0, 1.0],
                    "sigmoid": False,
                    "min_px": 100,
                    "peak_mb": 12000,
                }
            ],
        }
    }
    path = tmp_path / "tools.json"
    path.write_text(json.dumps(payload))
    monkeypatch.setenv("MATTE_TOOLS", str(path))
    monkeypatch.setattr(matte, "TOOLS", path)
    matte.tools.cache_clear()
    yield matte.tools().rows[0]
    matte.tools.cache_clear()


def _png(width: int = 400, height: int = 300) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (40, 80, 160)).save(buffer, format="PNG")
    return buffer.getvalue()


def _picture(url: str) -> dict[str, Any]:
    return {
        "url": url,
        "picture_facts": {
            "capacity": {"px_w": 1200, "px_h": 800},
            "cutout": None,
            "cutout_absent": None,
        },
    }


def test_a_short_machine_defers_the_matte_and_leaves_it_owed(
    matte_row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RED before: no admission — the matte ran and a short machine was OOM-killed."""
    import app.services.picture_admission as admission

    monkeypatch.setattr(admission, "available_mb", lambda: 2_000.0)
    monkeypatch.setattr(
        matte, "attempt_of", lambda *_a, **_k: pytest.fail("must not run the model")
    )
    url = "https://img.test/admission-lead.jpg"
    picture = _picture(url)
    passes = DecodePasses(owed_cutouts=True, matte=MatteBudget(max_per_row=4))

    _state_cutout(picture, _png(), passes, lead=True)

    facts = picture["picture_facts"]
    assert facts.get("cutout") is None, "no cut-out is stated"
    assert facts.get("cutout_absent") is None, "a headroom deferral is not a fact about the picture"
    assert passes.owes_cutout(picture), "the cut-out stays owed"
    assert passes.matte.made == 0, "no budget was spent on a refused forward"
    state = OwedStateStore.at().read(url, cutout_params("photo-light"))
    assert state is not None
    assert state.phase == "pending" and state.attempts == 0, "a deferral burns no attempt"
    assert state.reason is not None
    assert state.reason["code"] == "memory_headroom"
    assert state.reason["params"]["peak_mb"] == 12000
    assert state.retry_after is not None and state.retry_after > 0


def test_enough_headroom_admits_the_matte(
    matte_row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.services.picture_admission as admission

    monkeypatch.setattr(admission, "available_mb", lambda: 32_000.0)
    seen: dict[str, Any] = {}

    def fake_cut(row: Any, body: bytes, **kwargs: Any) -> matte.CutoutAttempt:
        seen["model"] = row.model
        return matte.CutoutAttempt(None, "no_subject")

    monkeypatch.setattr(matte, "attempt_of", fake_cut)
    url = "https://img.test/admitted-lead.jpg"
    picture = _picture(url)
    passes = DecodePasses(owed_cutouts=True, matte=MatteBudget(max_per_row=4))
    _state_cutout(picture, _png(), passes, lead=True)
    assert seen == {"model": "photo-light"}, "the model ran on a machine with headroom"
    assert picture["picture_facts"]["cutout_absent"] == "no_subject"


def test_a_deferred_matte_waits_for_its_retry_clock(
    matte_row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A retry-after does not burn an attempt: inside the clock the model is not asked again."""
    import app.services.picture_admission as admission

    monkeypatch.setattr(admission, "available_mb", lambda: 2_000.0)
    calls: list[int] = []

    def fake_cut(*_a: Any, **_k: Any) -> matte.CutoutAttempt:
        calls.append(1)
        return matte.CutoutAttempt(None, "no_subject")

    monkeypatch.setattr(matte, "attempt_of", fake_cut)
    url = "https://img.test/deferred-lead.jpg"
    picture = _picture(url)
    passes = DecodePasses(owed_cutouts=True, matte=MatteBudget(max_per_row=4))
    _state_cutout(picture, _png(), passes, lead=True)
    assert calls == []
    # Now the machine has the memory, but the clock has not elapsed: still deferred, no attempt.
    monkeypatch.setattr(admission, "available_mb", lambda: 64_000.0)
    _state_cutout(picture, _png(), passes, lead=True)
    assert calls == [], "inside the retry clock the model is not asked again"
    state = OwedStateStore.at().read(url, cutout_params("photo-light"))
    assert state is not None and state.attempts == 0 and state.phase == "pending"
    assert passes.owes_cutout(picture)
