"""Warm native faces reuse content caches; changed sources still validate and cut."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fontTools.ttLib import TTFont

from app.curated.contracts.faces import FaceError, face_cut
from app.curated.styles import load_style
from app.curated.typeset import face_subset
from app.curated.typeset.native_face import native_face

FONTS = Path(__file__).resolve().parents[2] / "frontend/static/fonts/curated"
GLYPH = "¡"


def _tiny_source(tmp_path: Path, monkeypatch, font: str) -> tuple[Any, Path]:
    style = load_style()
    base = face_cut(style.faces, "native", "watching")
    assert base is not None
    source = tmp_path / style.fonts[base].source
    source.write_bytes((FONTS / font).read_bytes())
    monkeypatch.setattr("app.curated.typeset.native_face.SOURCES", tmp_path)
    face_subset.clear()
    return style, source


def test_warm_native_face_reuses_source_digest_cmap_and_face(tmp_path, monkeypatch) -> None:
    style, source = _tiny_source(tmp_path, monkeypatch, "archivo-narrow-400.woff2")
    reads: list[Path] = []
    opens: list[object] = []
    real_init, real_read = TTFont.__init__, Path.read_bytes

    def init(self: Any, *args: Any, **kwargs: Any) -> None:
        opens.append(args)
        real_init(self, *args, **kwargs)

    def read(self: Path) -> bytes:
        reads.append(self)
        return real_read(self)

    monkeypatch.setattr(TTFont, "__init__", init)
    monkeypatch.setattr(Path, "read_bytes", read)
    first = native_face(style, [GLYPH], scope="watching")
    assert first is not None
    cold = (len(opens), len(reads))
    second = native_face(style, [GLYPH], scope="watching")
    assert second is not None and second is not first
    assert second.woff2_b64 == first.woff2_b64
    assert (len(opens), len(reads)) == cold, "a warm call reopened the source or read its bytes"
    face_subset.source_digest(source)
    face_subset.subset_key(source, (ord(GLYPH),))
    assert len(reads) == cold[1], "a warm digest read the source bytes again"


def test_changed_source_rehashes_and_revalidates_a_warmed_face(tmp_path, monkeypatch) -> None:
    style, source = _tiny_source(tmp_path, monkeypatch, "archivo-narrow-400.woff2")
    original = source.read_bytes()
    face = native_face(style, [GLYPH], scope="watching")
    assert face is not None
    digest = face_subset.source_digest(source)
    altered = bytearray(original)
    altered[-1] ^= 0xFF
    source.write_bytes(bytes(altered))
    assert face_subset.source_digest(source) != digest, "same-size rewrite kept a stale digest"
    source.write_bytes((FONTS / "fraunces-400-opsz44.woff2").read_bytes())
    changed = native_face(style, [GLYPH], scope="watching")
    assert changed is not None and changed.hash == face.hash
    assert changed.woff2_b64 != face.woff2_b64
    with pytest.raises(FaceError) as missing:
        native_face(style, ["名"], scope="watching")
    assert missing.value.reason.code == "native.glyph_missing"
    source.unlink()
    with pytest.raises(FaceError) as gone:
        native_face(style, [GLYPH], scope="watching")
    assert gone.value.reason.code == "native.source_missing"
