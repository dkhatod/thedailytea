"""The corpus tool measures a day through the real path, and writes only through `dev.measured`.

Three wiring failures shipped in build 7 because this test did not exist: a flag named `force`
that no parser set, a store block written into a function that had moved to another module, and an
enlargement that took a stale width. Each looked plausible; only a run over a day caught them.
This test runs the tool's own `measure_day` over a small day with a stub client, so a lane learns
in 2 s what a day run learns in 60.
"""

from __future__ import annotations

import importlib.util
import io
from collections.abc import AsyncIterator
from pathlib import Path
from types import ModuleType

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[2]


_LOADED: list[ModuleType] = []


def _tool() -> ModuleType:
    """The tool as a module, loaded once: `scripts/` is not a package, so it is imported by path.

    Loaded once because a monkeypatched client must be the class the tool's own code calls: a second
    load would hand the test a different module object than the one it patched.
    """
    if _LOADED:
        return _LOADED[0]
    path = REPO / "scripts" / "corpus_measure.py"
    spec = importlib.util.spec_from_file_location("corpus_measure", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _LOADED.append(module)
    return module


def _png(width: int = 640, height: int = 480) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (40, 90, 160)).save(buffer, format="PNG")
    return buffer.getvalue()


class _Stream:
    def __init__(self, body: bytes) -> None:
        self._body = body
        self.status_code = 200
        self.headers = {"content-type": "image/png"}

    async def __aenter__(self) -> _Stream:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def aiter_bytes(self) -> AsyncIterator[bytes]:
        yield self._body


class _Response:
    def __init__(self, body: bytes) -> None:
        self.content = body
        self.status_code = 200


class _Client:
    """A stub of the one http client: a range read and a whole-file read, both answering a PNG."""

    def __init__(self, body: bytes) -> None:
        self._body = body

    async def __aenter__(self) -> _Client:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def get(self, _url: str, **_kwargs: object) -> _Response:
        return _Response(self._body[:65536])

    def stream(self, _method: str, _url: str, **_kwargs: object) -> _Stream:
        return _Stream(self._body)


def _day(count: int = 2) -> dict[str, object]:
    return {
        "name": "stub-day",
        "items": [
            {
                "item_id": f"item-{index}",
                "version_id": f"v-{index}",
                "plugin": "rss",
                "source": "stub feed",
                "kind": "article",
                "url": f"https://example.test/{index}",
                "title": f"A story {index}",
                "payload": {
                    "image": {"url": f"https://example.test/{index}.png"},
                    "body": [],
                },
            }
            for index in range(count)
        ],
    }


@pytest.fixture(autouse=True)
def _stub_client(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _tool()
    monkeypatch.setattr(module.httpx, "AsyncClient", lambda **_kwargs: _Client(_png()))


async def test_the_tool_measures_every_item_and_its_picture() -> None:
    tool = _tool()
    measured, stats = await tool.measure_day(
        _day(),
        source_name="stub-day",
        source_label="real/stub-day.json",
        pictures_per_item=4,
        max_requests=10,
        max_bytes=10_000_000,
        enlarge=False,
    )
    images = [item["payload"]["image"] for item in measured["items"]]
    assert stats["requests"] >= 1
    for image in images:
        assert image.get("width") == 640, "the header read states the file's own size"
        assert image.get("sharpness") is not None, "the decode measured the picture"
    assert measured["overlay"]["pictures_per_item"] == 4
    assert measured["overlay"]["requests"] == stats["requests"]


async def test_the_tool_writes_through_dev_measured_and_will_not_replace(tmp_path: Path) -> None:
    from app.curated.probes import measured as measured_module

    tool = _tool()
    document, _stats = await tool.measure_day(
        _day(1),
        source_name="stub-day",
        source_label="real/stub-day.json",
        pictures_per_item=4,
        max_requests=10,
        max_bytes=10_000_000,
        enlarge=False,
    )
    out = tmp_path / "measured"
    written = measured_module.write(out, "stub-day", document)
    assert written.name == measured_module.named("stub-day"), "the overlay is named by the shape"
    with pytest.raises(FileExistsError):
        measured_module.write(out, "stub-day", document)
    again = measured_module.write(out, "stub-day", document, replace=True)
    assert again.read_text() == written.read_text()


async def test_the_day_ceiling_stops_before_any_write() -> None:
    tool = _tool()
    with pytest.raises(tool.Budget):
        await tool.measure_day(
            _day(1),
            source_name="stub-day",
            source_label="real/stub-day.json",
            pictures_per_item=4,
            max_requests=0,
            max_bytes=10_000_000,
            enlarge=False,
        )
