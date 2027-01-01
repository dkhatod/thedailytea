"""The subject model runs one inference at a time: concurrent runs multiply onnxruntime memory."""

from __future__ import annotations

import io
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

from app.core import subject_mask


def _body() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (120, 120), (20, 20, 20)).save(buffer, format="PNG")
    return buffer.getvalue()


class FakeSession:
    def __init__(self) -> None:
        self.active = 0
        self.peak = 0
        self._lock = threading.Lock()

    def get_inputs(self):
        return [type("Input", (), {"name": "input"})()]

    def run(self, _outputs, _feeds):
        with self._lock:
            self.active += 1
            self.peak = max(self.peak, self.active)
        time.sleep(0.05)
        with self._lock:
            self.active -= 1
        mask = np.zeros((320, 320), dtype=np.float32)
        mask[80:240, 80:240] = 1.0
        return [mask[None, None]]


def test_concurrent_subject_calls_run_one_inference_at_a_time(monkeypatch):
    session = FakeSession()
    monkeypatch.setattr(subject_mask, "_session", lambda: session)
    body = _body()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(subject_mask.subject_of, [body, body]))
    assert all(result is not None for result in results)
    assert session.peak == 1
