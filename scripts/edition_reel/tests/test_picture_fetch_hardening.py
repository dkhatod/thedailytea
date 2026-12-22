"""Falsifiers for malformed hosts and untrusted SVG/raster bytes in picture fetching.

Loopback stubs serve a valid PNG, a valid SVG and a truncated SVG; Unicode numeric hosts and
missing Pillow are exercised directly so every refusal is a named cause, never a traceback.
"""

from __future__ import annotations

import hashlib
import io
import threading
import zlib
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest
from PIL import Image

REEL = Path(__file__).resolve().parents[1]
SCRIPTS = REEL.parent
REPO = SCRIPTS.parent
import sys  # noqa: E402

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(REPO / "backend"))

import picture_fetch  # noqa: E402  # pyrefly: ignore[missing-import]


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), (190, 20, 20)).save(buffer, format="PNG")
    return buffer.getvalue()


PNG = _png()
VALID_SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"><rect width="2" height="2"/></svg>'


def _avif() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (120, 80), (70, 120, 150)).save(buffer, format="AVIF")
    return buffer.getvalue()


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        len(payload).to_bytes(4, "big")
        + kind
        + payload
        + zlib.crc32(kind + payload).to_bytes(4, "big")
    )


def _bomb_png(width: int = 9460, height: int = 9460) -> bytes:
    header = width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x01\x00\x00\x00\x00"
    compressor = zlib.compressobj()
    row = b"\x00" + b"\x00" * ((width + 7) // 8)
    compressed = bytearray()
    for _ in range(height):
        compressed.extend(compressor.compress(row))
    compressed.extend(compressor.flush())
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", bytes(compressed))
        + _chunk(b"IEND", b"")
    )


MALFORMED_HOSTS = [
    "http://\u2460\u2461\u2466.0.0.1/x",
    "http://\u00b2\u00b2\u00b2.0.0.1/x",
    "http://\uff11\uff12\uff17.\uff10.\uff10.\uff11/x",
    "http://\u0661\u0662\u0667.\u0660.\u0660.\u0661/x",
    "http://" + "9" * 5000 + "/x",
]


class _Stub(BaseHTTPRequestHandler):
    routes: ClassVar[dict[str, tuple[str, bytes]]] = {}
    seen: ClassVar[list[str]] = []

    def do_GET(self) -> None:
        self.seen.append(self.path)
        if self.path not in self.routes:
            self.send_response(404)
            self.end_headers()
            return
        kind, body = self.routes[self.path]
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Silent: a test's server says nothing."""


@pytest.fixture
def stub() -> Iterator[str]:
    _Stub.routes = {
        "/pic.png": ("image/png", PNG),
        "/ok.svg": ("image/svg+xml", VALID_SVG),
        "/trunc.svg": ("image/svg+xml", b"<svg"),
    }
    _Stub.seen = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("url", MALFORMED_HOSTS)
def test_malformed_unicode_numeric_host_is_invalid_url(url: str) -> None:
    assert picture_fetch.validate_url(url) == "invalid-url"


def test_mixed_batch_fetches_valid_url_and_names_invalid_hosts(tmp_path: Path, stub: str) -> None:
    valid = f"{stub}/pic.png"
    cache = tmp_path / "cache"
    report = picture_fetch.fetch_missing(
        [valid, *MALFORMED_HOSTS], cache, allow_loopback=True, timeout=2.0, attempts=1
    )
    assert (report.urls, report.fetched, report.reused) == (
        len(MALFORMED_HOSTS) + 1,
        1,
        0,
    )
    assert report.counts() == {"invalid-url": len(MALFORMED_HOSTS)}
    assert {failure.id for failure in report.failures} == {
        hashlib.sha256(url.encode()).hexdigest()[:16] for url in MALFORMED_HOSTS
    }
    assert _Stub.seen == ["/pic.png"]
    assert [path.name for path in cache.iterdir()] == [
        f"{hashlib.sha256(valid.encode()).hexdigest()}.png"
    ]


def test_truncated_svg_is_rejected_and_not_cached(tmp_path: Path, stub: str) -> None:
    url = f"{stub}/trunc.svg"
    cache = tmp_path / "cache"
    report = picture_fetch.fetch_missing([url], cache, allow_loopback=True, timeout=2.0, attempts=1)
    assert (report.fetched, report.reused) == (0, 0)
    assert [failure.cause for failure in report.failures] == ["invalid-image"]
    assert not cache.exists() or not list(cache.iterdir())


def test_valid_svg_is_fetched_and_cached(tmp_path: Path, stub: str) -> None:
    url = f"{stub}/ok.svg"
    cache = tmp_path / "cache"
    report = picture_fetch.fetch_missing([url], cache, allow_loopback=True, timeout=2.0, attempts=1)
    assert (report.fetched, report.failures) == (1, ())
    stored = cache / f"{hashlib.sha256(url.encode()).hexdigest()}.svg"
    assert stored.read_bytes() == VALID_SVG


def test_magic_positive_raster_garbage_is_rejected() -> None:
    assert picture_fetch._valid_image(b"\x89PNG\r\n\x1a\n" + b"garbage", "png") is False
    assert picture_fetch._valid_image(PNG, "png") is True


def test_decompression_bomb_is_not_a_valid_picture() -> None:
    assert picture_fetch._valid_image(_bomb_png(), "png") is False


def test_truncated_png_is_not_a_valid_picture() -> None:
    assert picture_fetch._valid_image(PNG[:-5], "png") is False


def test_malformed_png_is_not_a_valid_picture() -> None:
    broken = PNG[:-8] + b"iEND" + PNG[-4:]
    assert picture_fetch._valid_image(broken, "png") is False


def test_corrupt_avif_is_not_a_valid_picture() -> None:
    body = bytearray(_avif())
    body[81] ^= 0xFF
    assert picture_fetch._valid_image(bytes(body), "avif") is False


def test_missing_pillow_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "PIL", None)
    assert picture_fetch._valid_image(PNG, "png") is False
