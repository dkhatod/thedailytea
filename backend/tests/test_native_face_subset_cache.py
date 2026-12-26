"""The Mincho subset cache: byte pins, content keys, immutability and live refusals."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.curated.contracts.faces import FaceError, face_cut
from app.curated.styles import load_style
from app.curated.typeset import face_subset
from app.curated.typeset.native_face import SOURCES, extra_glyphs, native_face

TITLE = "君の名は。"
SECOND = "葬送のフリーレン"
SINGLE_SHA = "7dffbb15ffed0941bf8977c82e68be3bc23fe03b7fd8cb10f96a6bf0f61959a6"
PAIR_SHA = "8af42e220fcdb5929a1cbe7dc92b3f7fd41feb04e09d82353e5ce3b8e8480e3d"


def _source() -> Path:
    style = load_style()
    base = face_cut(style.faces, "native", "watching")
    assert base is not None
    row = style.fonts[base]
    assert row.source
    return SOURCES / row.source


def _font(name: str) -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "frontend/static/fonts/curated" / name


@pytest.fixture(scope="module")
def single_face():
    face_subset.clear()
    style = load_style()
    face = native_face(style, [TITLE], scope="watching")
    assert face is not None
    return style, face


def test_the_single_title_face_keeps_its_pinned_bytes(single_face) -> None:
    _style, face = single_face
    assert face.glyphs == "名君"
    assert face.hash == "d0813acde945"
    assert hashlib.sha256(base64.b64decode(face.woff2_b64)).hexdigest() == SINGLE_SHA


def test_subset_woff2_is_content_keyed_and_opens_the_source_only_on_a_miss(
    monkeypatch,
) -> None:
    source = _font("shippori-mincho-kana-400.woff2")
    points = (ord("の"),)
    opens: list[Path] = []
    real = face_subset.TTFont
    monkeypatch.setattr(face_subset, "TTFont", lambda path: opens.append(path) or real(path))
    first = face_subset.subset_woff2(source, points)
    second = face_subset.subset_woff2(source, points)
    assert first == second
    assert len(opens) == 1, "a cache hit re-read the source face"


def test_native_face_keeps_its_bytes_for_each_glyph_set_and_title_order(single_face) -> None:
    style, single = single_face
    pair = native_face(style, [TITLE, SECOND], scope="watching")
    reordered = native_face(style, [SECOND, TITLE], scope="watching")
    assert pair is not None and reordered is not None
    assert pair.hash == reordered.hash == "1f75a0410bd1"
    assert pair.hash != single.hash
    assert pair.woff2_b64 == reordered.woff2_b64
    assert hashlib.sha256(base64.b64decode(pair.woff2_b64)).hexdigest() == PAIR_SHA
    assert single.woff2_b64 != pair.woff2_b64


def test_the_key_separates_source_and_glyph_set(tmp_path: Path) -> None:
    first_font = _font("archivo-narrow-400.woff2")
    second_font = _font("fraunces-400-opsz44.woff2")
    point = (ord("A"),)
    assert face_subset.subset_key(first_font, point) != face_subset.subset_key(second_font, point)
    tampered = tmp_path / "tampered.woff2"
    tampered.write_bytes(first_font.read_bytes()[:64] + b"changed")
    assert face_subset.subset_key(tampered, point) != face_subset.subset_key(first_font, point)
    source = _source()
    assert face_subset.subset_key(source, (ord("の"),)) != face_subset.subset_key(
        source, tuple(ord(char) for char in extra_glyphs([SECOND]))
    )
    first = face_subset.subset_woff2(first_font, point)
    second = face_subset.subset_woff2(second_font, point)
    assert first != second, "a different source reused the old font bytes"


def test_refusals_still_validate_and_faces_stay_immutable_with_a_warm_cache(
    single_face,
) -> None:
    style, first = single_face
    second = native_face(style, [TITLE], scope="watching")
    assert second is not None
    assert first is not second and first.woff2_b64 == second.woff2_b64
    with pytest.raises(ValidationError):
        cast(Any, first).glyphs = "X"
    with pytest.raises(FaceError) as missing:
        native_face(style, [TITLE + "\U0001f600"], scope="watching")
    assert missing.value.reason.code == "native.glyph_missing"
    assert missing.value.reason.params["codepoint"] == "U+1F600"
    with pytest.raises(FaceError) as no_face:
        native_face(style, [TITLE], scope="house")
    assert no_face.value.reason.code == "native.no_face"
