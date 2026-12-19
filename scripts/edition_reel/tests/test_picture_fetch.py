"""Local-stub falsifiers for fetching missing plan pictures into the warm cache.

No external network: a loopback HTTP stub serves tiny PNG/WebP bytes, refuses, returns HTML or
times out. The fetch path is checked directly, then wired through `page_png` and (slow) through the
real SvelteKit reader to prove a fetched picture draws instead of a placeholder.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest
from PIL import Image

REEL = Path(__file__).resolve().parents[1]
SCRIPTS = REEL.parent
REPO = SCRIPTS.parent
import sys  # noqa: E402

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(REPO / "backend"))

import page_png  # noqa: E402  # pyrefly: ignore[missing-import]
import picture_fetch  # noqa: E402  # pyrefly: ignore[missing-import]


def _image_bytes(kind: str, color: tuple[int, int, int] = (220, 20, 20)) -> bytes:
    image = Image.new("RGB", (64, 64), color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG" if kind == "png" else "WEBP")
    return buffer.getvalue()


PNG = _image_bytes("png")
WEBP = _image_bytes("webp")


class _Stub(BaseHTTPRequestHandler):
    seen: ClassVar[dict[str, int]] = {}

    def _count(self) -> int:
        count = self.seen.get(self.path, 0) + 1
        self.seen[self.path] = count
        return count

    def do_GET(self) -> None:
        self._count()
        if self.path == "/gone.png":
            self.send_response(404)
            self.end_headers()
            return
        if self.path == "/denied.png":
            self.send_response(403)
            self.end_headers()
            return
        if self.path == "/slow.png":
            time.sleep(0.5)
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(PNG)))
            self.end_headers()
            with contextlib.suppress(BrokenPipeError):
                self.wfile.write(PNG)
            return
        if self.path == "/html.png":
            body = b"<html>not an image</html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/empty.png":
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path == "/big.png":
            body = b"x" * 4096
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/pic.webp":
            body, kind = WEBP, "image/webp"
        else:
            body, kind = PNG, "image/png"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Silent: a test's server says nothing."""


@pytest.fixture
def stub() -> Iterator[str]:
    _Stub.seen = {}
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def _one(url: str = "https://pics.test/a.png") -> dict[str, object]:
    return {
        "frames": [
            {
                "frame": {"frame_id": "a4"},
                "plan": {
                    "pages": [
                        {
                            "n": 1,
                            "primitives": [
                                {"type": "picture", "src": url, "alt": "a"},
                                {"type": "regions", "children": [{"type": "picture", "src": url}]},
                            ],
                        }
                    ]
                },
            }
        ]
    }


def test_a_missing_stub_picture_is_fetched_once_atomic_and_reused(
    tmp_path: Path, stub: str
) -> None:
    source_url = f"{stub}/pic.png"
    cache = tmp_path / "cache"
    report = picture_fetch.fetch_missing(
        [source_url], cache, allow_loopback=True, timeout=2.0, attempts=1
    )
    assert (report.urls, report.fetched, report.reused) == (1, 1, 0)
    assert report.failures == ()
    digest = hashlib.sha256(source_url.encode()).hexdigest()
    stored = cache / f"{digest}.png"
    assert stored.read_bytes() == PNG, "the bytes written are the stub's PNG"
    assert [path.name for path in cache.iterdir()] == [stored.name], "no temp file left behind"
    assert _Stub.seen["/pic.png"] == 1
    again = picture_fetch.fetch_missing(
        [source_url], cache, allow_loopback=True, timeout=2.0, attempts=1
    )
    assert (again.urls, again.fetched, again.reused) == (1, 0, 1)
    assert _Stub.seen["/pic.png"] == 1, "a cache hit never refetches"


def test_a_webp_stub_is_stored_under_its_content_extension(tmp_path: Path, stub: str) -> None:
    source_url = f"{stub}/pic.webp"
    cache = tmp_path / "cache"
    report = picture_fetch.fetch_missing(
        [source_url], cache, allow_loopback=True, timeout=2.0, attempts=1
    )
    assert report.fetched == 1
    stored = cache / f"{hashlib.sha256(source_url.encode()).hexdigest()}.webp"
    assert stored.read_bytes() == WEBP


def test_failure_causes_are_distinct_per_unique_url(tmp_path: Path, stub: str) -> None:
    gone = f"{stub}/gone.png"
    denied = f"{stub}/denied.png"
    slow = f"{stub}/slow.png"
    html = f"{stub}/html.png"
    big = f"{stub}/big.png"
    empty = f"{stub}/empty.png"
    cache = tmp_path / "cache"
    report = picture_fetch.fetch_missing(
        [gone, gone, denied, slow, html, big, empty],
        cache,
        allow_loopback=True,
        timeout=0.1,
        attempts=1,
        max_bytes=64,
    )
    assert report.urls == 6, "repeated URLs are one distinct failure"
    assert report.fetched == 0
    causes = {failure.id: failure.cause for failure in report.failures}
    expected = {
        hashlib.sha256(gone.encode()).hexdigest()[:16]: "http-404",
        hashlib.sha256(denied.encode()).hexdigest()[:16]: "http-403",
        hashlib.sha256(slow.encode()).hexdigest()[:16]: "timeout",
        hashlib.sha256(html.encode()).hexdigest()[:16]: "content-type",
        hashlib.sha256(big.encode()).hexdigest()[:16]: "too-large",
        hashlib.sha256(empty.encode()).hexdigest()[:16]: "empty",
    }
    assert causes == expected
    assert not cache.exists() or not list(cache.iterdir()), "failures write no cache entry"


def test_url_safety_refuses_scheme_loopback_and_traversal(tmp_path: Path, stub: str) -> None:
    cache = tmp_path / "cache"
    urls = [
        "file:///etc/passwd",
        f"{stub}/pic.png",
        f"http://127.0.0.1:{stub.rsplit(':', 1)[1]}/a/../escape.png",
        "http://user:secret@example.test/pic.png",
    ]
    report = picture_fetch.fetch_missing(urls, cache, timeout=1.0, attempts=1)
    assert report.fetched == 0
    assert [failure.cause for failure in report.failures] == [
        "scheme",
        "loopback",
        "path-traversal",
        "credentials",
    ]
    assert _Stub.seen == {}, "refused URLs never reach the network"
    assert not cache.exists() or not list(cache.iterdir())


def test_bundle_walk_dedupes_nested_pictures_and_names_pictures() -> None:
    bundle = _one("https://pics.test/a.png")
    assert picture_fetch.picture_urls(bundle) == ("https://pics.test/a.png",)
    assert page_png.picture_names(bundle) == {
        hashlib.sha256(b"https://pics.test/a.png").hexdigest()[:16]: "a"
    }


def test_page_png_fetches_before_shooting_and_keeps_pictures_in_the_plan(
    tmp_path: Path, stub: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source_url = f"{stub}/pic.png"
    cache = tmp_path / "cache"
    day = page_png.Day("stubday", tmp_path / "real", tmp_path / "measured")
    monkeypatch.setattr(page_png, "resolve_day", lambda asked: day)
    monkeypatch.setattr(page_png, "engine_key", lambda: "e")
    monkeypatch.setattr(page_png, "style_sha256", lambda: "s")
    monkeypatch.setattr(page_png, "miss_reason", lambda *a, **k: "test")
    monkeypatch.setattr(
        page_png, "write_bundle", lambda out, result: out.mkdir(parents=True, exist_ok=True)
    )
    seen: dict[str, object] = {}

    def fake_compose(*args: object, **kwargs: object) -> dict[str, object]:
        seen["picture_cache"] = kwargs.get("picture_cache")
        return {
            "bundle": _one(source_url),
            "cache_hit": False,
            "input_key": "k",
        }

    def fake_prefetch(
        bundle: Any, picture_cache: Path, **kwargs: object
    ) -> picture_fetch.FetchReport:
        seen["fetched_before_shoot"] = True
        return picture_fetch.prefetch_pictures(
            bundle, picture_cache, allow_loopback=True, timeout=2.0, attempts=1
        )

    def fake_shoot(**kwargs: object) -> dict[str, object]:
        digest = hashlib.sha256(source_url.encode()).hexdigest()
        seen["cached_at_shoot"] = (cache / f"{digest}.png").is_file()
        return {
            "pages": [
                {"n": 1, "path": "p", "pictures": 1, "printed": 1, "broken": 0, "missing": []}
            ]
        }

    monkeypatch.setattr(page_png, "cached_compose", fake_compose)
    monkeypatch.setattr(page_png, "prefetch_pictures", fake_prefetch)
    monkeypatch.setattr(page_png, "shoot", fake_shoot)
    out = tmp_path / "out"
    code = page_png.main(
        [
            "--day",
            "stubday",
            "--pages",
            "1",
            "--frames",
            "a4",
            "--out",
            str(out),
            "--cache",
            str(cache),
            "--port",
            "4999",
            "--fetch-pictures",
        ]
    )
    assert code == 0, capsys.readouterr().out
    assert seen == {"picture_cache": None, "fetched_before_shoot": True, "cached_at_shoot": True}


def test_page_png_reports_each_unavailable_url_and_fails_without_tolerance(
    tmp_path: Path, stub: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gone = f"{stub}/gone.png"
    cache = tmp_path / "cache"
    day = page_png.Day("stubday", tmp_path / "real", tmp_path / "measured")
    monkeypatch.setattr(page_png, "resolve_day", lambda asked: day)
    monkeypatch.setattr(page_png, "engine_key", lambda: "e")
    monkeypatch.setattr(page_png, "style_sha256", lambda: "s")
    monkeypatch.setattr(page_png, "miss_reason", lambda *a, **k: "test")
    monkeypatch.setattr(
        page_png, "write_bundle", lambda out, result: out.mkdir(parents=True, exist_ok=True)
    )
    monkeypatch.setattr(
        page_png,
        "cached_compose",
        lambda *a, **k: {"bundle": _one(gone), "cache_hit": False, "input_key": "k"},
    )
    monkeypatch.setattr(
        page_png,
        "prefetch_pictures",
        lambda bundle, picture_cache, **kwargs: picture_fetch.prefetch_pictures(
            bundle, picture_cache, allow_loopback=True, timeout=1.0, attempts=1
        ),
    )
    monkeypatch.setattr(
        page_png,
        "shoot",
        lambda **kwargs: {
            "pages": [
                {
                    "n": 1,
                    "path": "p",
                    "pictures": 1,
                    "printed": 0,
                    "broken": 1,
                    "missing": [
                        {"name": "a", "hash": hashlib.sha256(gone.encode()).hexdigest()[:16]}
                    ],
                }
            ]
        },
    )
    argv = [
        "--day",
        "stubday",
        "--pages",
        "1",
        "--frames",
        "a4",
        "--out",
        str(tmp_path / "out"),
        "--cache",
        str(cache),
        "--port",
        "4998",
        "--fetch-pictures",
    ]
    assert page_png.main(argv) == 1
    output = capsys.readouterr().out
    digest = hashlib.sha256(gone.encode()).hexdigest()[:16]
    assert f"unavailable picture a  {digest}  http-404" in output
    assert "pictures fetched 0, reused 0, unavailable 1" in output
    assert page_png.main([*argv, "--allow-missing-pictures"]) == 0
    assert "unavailable picture a" in capsys.readouterr().out


@pytest.mark.slow
@pytest.mark.skipif(
    not (REPO / "frontend" / "node_modules" / "playwright").is_dir(),
    reason="frontend/node_modules/playwright is needed for the real reader shot",
)
def test_fetched_stub_picture_draws_in_the_real_reader_not_a_placeholder(
    tmp_path: Path, stub: str
) -> None:
    source_url = f"{stub}/pic.png"
    cache = tmp_path / "cache"
    report = picture_fetch.fetch_missing(
        [source_url], cache, allow_loopback=True, timeout=2.0, attempts=1
    )
    assert report.fetched == 1
    lead = json.loads((REPO / "frontend/src/lib/curated/fixtures/lead.json").read_text())
    for page in lead["pages"]:
        for primitive in page["primitives"]:
            if primitive.get("type") == "picture":
                primitive["src"] = source_url
    plan = lead
    bundles = tmp_path / "bundles"
    bundles.mkdir()
    bundle = {"frames": [{"frame": {"frame_id": "a4"}, "plan": plan}]}
    (bundles / "stubday.json").write_text(json.dumps(bundle))
    (bundles / "stubday-a4.json").write_text(json.dumps(plan))
    shot = page_png.shoot(
        bundles=bundles,
        out=tmp_path / "shot",
        cache=cache,
        day="stubday",
        frame="a4",
        pages="1",
        port=page_png.free_port(),
        missing=False,
    )
    assert "error" not in shot, shot
    page = shot["pages"][0]
    assert (page["pictures"], page["printed"], page["broken"], page["missingFrames"]) == (
        1,
        1,
        0,
        0,
    )
    image = Image.open(page["path"]).convert("RGB")
    pixel = image.getpixel((250, 440))
    assert isinstance(pixel, tuple), pixel
    assert pixel[0] > 150 and pixel[0] > pixel[1] + 60 and pixel[0] > pixel[2] + 60, pixel
