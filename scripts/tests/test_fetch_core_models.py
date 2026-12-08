"""The model fetcher must never install bytes that fail SHA-256 verification."""

import hashlib
import io
from pathlib import Path
from unittest.mock import patch

import pytest
from scripts.fetch_core_models import fetch


def test_fetch_verifies_and_caches(tmp_path: Path) -> None:
    content = b"verified model"
    digest = hashlib.sha256(content).hexdigest()
    with patch("urllib.request.urlopen", return_value=io.BytesIO(content)) as request:
        fetch("model.onnx", "https://example.com/model", digest, tmp_path)
        fetch("model.onnx", "https://example.com/model", digest, tmp_path)
    assert (tmp_path / "model.onnx").read_bytes() == content
    assert request.call_count == 1


def test_bad_download_does_not_replace_existing_file(tmp_path: Path) -> None:
    target = tmp_path / "model.onnx"
    target.write_bytes(b"old bytes")
    with (
        patch("urllib.request.urlopen", return_value=io.BytesIO(b"wrong bytes")),
        pytest.raises(ValueError, match="checksum"),
    ):
        fetch("model.onnx", "https://example.com/model", "0" * 64, tmp_path)
    assert target.read_bytes() == b"old bytes"
    assert not (tmp_path / "model.onnx.part").exists()


def test_rejects_non_https_url(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        fetch("model.onnx", "file:///etc/passwd", "0" * 64, tmp_path)
