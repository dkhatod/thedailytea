"""The matte in a child process: killable, memory released at exit, no orphans.

RED before (2026-12-18, `c9b96b43f`): `matte_of` ran the model in the worker process — one
`birefnet-portrait` forward is 7-10 s and **13.6 GB resident RSS** (measured 2026-12-17) and the
worker held it after the session was cleared; two pictures in one process reached 15-18 GB.

The fake model (`MATTE_FAKE_MODEL=1`, `MATTE_FAKE_MB`, `MATTE_FAKE_SLEEP_S`) proves the isolation
without a 1 GB weight file: the same pipe, the same kill, the same memory leaving with the child.
The real-model test is skipped when `isnet-anime.onnx` is not on this machine.
"""

from __future__ import annotations

import io
import json
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import psutil
import pytest
from PIL import Image

from app.core import matte, matte_process


@pytest.fixture()
def row(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[matte.MatteRow]:
    """One photograph row whose model file exists; the fake model stands in for the forward."""
    models = tmp_path / "models"
    models.mkdir()
    (models / "photo.onnx").write_bytes(b"presence is the model, for a test that never runs it")
    monkeypatch.setenv("MATTE_MODEL_DIR", str(models))
    monkeypatch.setenv("MATTE_FAKE_MODEL", "1")
    payload = {
        "matte": {
            "hold_tolerance_px": 5.0,
            "min_coverage": 0.01,
            "plate_max_px": 256,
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


def _png(width: int = 320, height: int = 240) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (120, 30, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_the_plate_arrives_from_a_child_process(
    row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same seams the in-process call had: plate bytes, size, box, figures, mask."""
    spawned: list[int] = []
    real_popen = subprocess.Popen

    def recording_popen(*args: Any, **kwargs: Any) -> Any:
        proc = real_popen(*args, **kwargs)
        spawned.append(proc.pid)
        return proc

    monkeypatch.setattr(subprocess, "Popen", recording_popen)
    cut = matte.matte_of(row, _png(), timeout_s=30)
    assert cut is not None
    assert cut.model == "photo-light" and cut.kind == "photo"
    assert (cut.px_w, cut.px_h) == (256, 192)
    assert cut.plate[:4] == b"RIFF", "the plate is the model's lossless WEBP"
    with Image.open(io.BytesIO(cut.plate)) as plate:
        assert plate.mode == "RGBA" and plate.size == (cut.px_w, cut.px_h)
    assert cut.coverage > 0.0 and len(cut.figures) == 1
    assert cut.box == (0.25, 0.25, 0.75, 0.75)
    assert cut.mask == "fake"
    assert len(spawned) == 1, "one plate, one child"
    assert not psutil.pid_exists(spawned[0]), "the child is reaped: no orphan"


def test_the_workers_own_rss_does_not_hold_the_childs_memory(
    row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A 512 MB child allocation never appears in the parent's RSS: it leaves with the child."""
    monkeypatch.setenv("MATTE_FAKE_MB", "512")
    me = psutil.Process()
    before = me.memory_info().rss
    report = _child_report(row, _png(), {"MATTE_FAKE_MB": "512"}, monkeypatch)
    assert report["peak_rss_mb"] >= 512.0, "the child really allocated the 512 MB"
    cut = matte.matte_of(row, _png(), timeout_s=30)
    assert cut is not None
    after = me.memory_info().rss
    assert after - before < 128 * 1024 * 1024, "the parent never held the child's memory"
    assert not me.children(recursive=True), "no child left running"


def test_a_hung_child_is_killed_and_reaped(
    row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model that never answers is a killed child, not a dead worker: no orphan stays."""
    monkeypatch.setenv("MATTE_FAKE_SLEEP_S", "30")
    spawned: list[int] = []
    real_popen = subprocess.Popen

    def recording_popen(*args: Any, **kwargs: Any) -> Any:
        proc = real_popen(*args, **kwargs)
        spawned.append(proc.pid)
        return proc

    monkeypatch.setattr(subprocess, "Popen", recording_popen)
    started = time.monotonic()
    cut = matte.matte_of(row, _png(), timeout_s=0.5)
    elapsed = time.monotonic() - started
    assert cut is None
    assert elapsed < 10.0, "the timeout bit instead of waiting for the 30 s sleep"
    assert len(spawned) == 1
    assert not psutil.pid_exists(spawned[0]), "the killed child is gone, never an orphan"
    assert not psutil.Process().children(recursive=True)


def test_a_child_that_cannot_cut_answers_none(row: matte.MatteRow) -> None:
    """A child failure is reported as inference_failed, never as a model that saw no figure."""
    outcome = matte.attempt_of(row, b"not a picture", timeout_s=30)
    assert outcome.matte is None and outcome.why == "inference_failed"
    assert matte.matte_of(row, b"not a picture", timeout_s=30) is None


def test_a_child_over_its_memory_limit_is_killed_and_reaped(
    row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bound kills the whole child tree before it can grow past the stated cap."""
    monkeypatch.setenv("MATTE_FAKE_MB", "128")
    monkeypatch.setenv("MATTE_FAKE_SLEEP_S", "30")
    spawned: list[int] = []
    real_popen = subprocess.Popen

    def recording_popen(*args: Any, **kwargs: Any) -> Any:
        proc = real_popen(*args, **kwargs)
        spawned.append(proc.pid)
        return proc

    monkeypatch.setattr(subprocess, "Popen", recording_popen)
    monkeypatch.setattr(matte_process, "WORKER_HEADROOM_MB", 64 - row.peak_mb)
    started = time.monotonic()
    cut = matte.matte_of(row, _png(), timeout_s=30)
    assert cut is None
    assert time.monotonic() - started < 10.0, "the memory limit bit, not the 30 s timeout"
    assert len(spawned) == 1
    assert not psutil.pid_exists(spawned[0]), "the killed child is gone, never an orphan"
    assert not psutil.Process().children(recursive=True)


def test_a_child_under_its_memory_limit_succeeds(
    row: matte.MatteRow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A legitimate allocation below the cap is not killed."""
    monkeypatch.setenv("MATTE_FAKE_MB", "16")
    monkeypatch.setattr(matte_process, "WORKER_HEADROOM_MB", 256 - row.peak_mb)
    cut = matte.matte_of(row, _png(), timeout_s=30)
    assert cut is not None
    assert not psutil.Process().children(recursive=True)


def test_a_missing_model_never_spawns_a_child(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(matte, "available", lambda _row: False)
    monkeypatch.setattr(
        matte_process,
        "run_outcome",
        lambda *_a, **_k: pytest.fail("a missing model must not spawn"),
    )
    outcome = matte.attempt_of(matte.tools().rows[0], _png())
    assert outcome.matte is None and outcome.why == "model_absent"
    assert matte.matte_of(matte.tools().rows[0], _png()) is None


def _child_report(
    row: matte.MatteRow,
    body: bytes,
    extra: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Any]:
    """Ask the real child for its own peak RSS through `MATTE_WORKER_REPORT`."""
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "report.json"
        for key, value in extra.items():
            monkeypatch.setenv(key, value)
        monkeypatch.setenv("MATTE_WORKER_REPORT", str(path))
        try:
            matte.matte_of(row, body, timeout_s=60)
        finally:
            monkeypatch.delenv("MATTE_WORKER_REPORT", raising=False)
        return json.loads(path.read_text())


def _isnet_row() -> matte.MatteRow | None:
    for row in matte.tools().rows:
        if row.model == "isnet-anime" and row.path.is_file():
            return row
    return None


@pytest.mark.skipif(_isnet_row() is None, reason="isnet-anime.onnx is not on this machine")
def test_the_real_model_runs_in_the_child_and_the_parent_stays_small(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The live proof: the real ONNX forward loads and runs in the child, never in the parent.

    `isnet-anime` reads a synthetic frame as no subject (the same both-null finding the study
    records for the parity run), so the proof is the child's own peak RSS and the parent's
    silence: the child loaded the weights (>= 500 MB peak), the parent grew by almost nothing.
    """
    monkeypatch.delenv("MATTE_FAKE_MODEL", raising=False)
    monkeypatch.delenv("MATTE_MODEL_DIR", raising=False)
    row = _isnet_row()
    assert row is not None
    me = psutil.Process()
    before = me.memory_info().rss
    report = _child_report(row, _png(400, 300), {}, monkeypatch)
    after = me.memory_info().rss
    assert report["peak_rss_mb"] >= 500.0, "the child loaded and ran the real ONNX model"
    assert after - before < 256 * 1024 * 1024, "the parent never held the model or its activations"
    assert matte.matte_of(row, _png(400, 300), timeout_s=120) is None
    assert not me.children(recursive=True)
