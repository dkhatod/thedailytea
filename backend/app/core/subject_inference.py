"""One onnxruntime session call at a time: concurrent runs multiply the model's memory."""

from __future__ import annotations

from threading import Lock
from typing import Any

_LOCK = Lock()


def infer(session: Any, tensor: Any) -> Any:
    """Run one model forward pass while holding the process-wide inference lock."""
    with _LOCK:
        return session.run(None, {session.get_inputs()[0].name: tensor})[0]
