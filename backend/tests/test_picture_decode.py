"""Pillow decode hardening: allowlisted formats, bomb warning as a local error, metadata strip."""

from __future__ import annotations

import io
import types
import warnings
import zlib
from io import BytesIO

import pytest
from PIL import Image

from app.core import matte_worker, upscale
from app.core.image_decode import ALLOWED_FORMATS, ImageDecodeError, decode_image, decode_rgb
from app.core.picture_quality import measure
from app.core.picture_text import boxes_in
from app.core.subject_mask import subject_of
from app.services.pictures import resize


def _encoded(format_name: str, image: Image.Image | None = None, **options: object) -> bytes:
    picture = image or Image.new("RGB", (120, 80), (70, 120, 150))
    buffer = BytesIO()
    picture.save(buffer, format=format_name, **options)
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


def _broken_png() -> bytes:
    body = _encoded("PNG")
    return body[:-8] + b"iEND" + body[-4:]


def _corrupt_avif() -> tuple[bytes, ...]:
    body = _encoded("AVIF")
    opened = bytearray(body)
    opened[81] ^= 0xFF
    malformed = body[:-1] + bytes([body[-1] ^ 0xFF])
    return bytes(opened), body[:-1], malformed


def test_the_decode_allowlist_is_the_accepted_corpus_formats() -> None:
    """The one named allowlist matches the formats the picture sources accept."""
    assert set(ALLOWED_FORMATS) == {"AVIF", "GIF", "JPEG", "PNG", "WEBP"}


@pytest.mark.parametrize("format_name", ["AVIF", "GIF", "JPEG", "PNG", "WEBP"])
def test_each_accepted_format_decodes_and_resizes(format_name: str) -> None:
    """Legitimate corpus formats stay accepted: the allowlist does not reject real pictures."""
    body = _encoded(format_name)
    assert measure(body) is not None
    output = resize(body, 60)
    with Image.open(BytesIO(output)) as resized:
        assert resized.format == "WEBP"
        assert resized.width == 60


@pytest.mark.parametrize("format_name", ["BMP", "TIFF"])
def test_non_allowlisted_formats_are_refused_by_every_decode_surface(format_name: str) -> None:
    """Other Pillow decoders are never reached: each consumer refuses the bytes cleanly."""
    body = _encoded(format_name)
    with pytest.raises(ImageDecodeError):
        resize(body, 60)
    assert measure(body) is None
    assert subject_of(body) is None
    assert boxes_in(body) == ()
    assert upscale.enlarge(body) is None
    assert upscale.crop_of(body, None) is None
    row = types.SimpleNamespace(model="fake", kind="photo", cut="general")
    assert matte_worker._fake(row, body) is None


def test_garbage_bytes_are_refused_by_the_decode_guard() -> None:
    with pytest.raises(ImageDecodeError), decode_image(b"not a picture"):
        pytest.fail("garbage must not open")


def test_decompression_bomb_warning_becomes_a_local_error_without_pil_mutation() -> None:
    """The warning is raised as this module's error, with filters and PIL limits restored."""
    limit = Image.MAX_IMAGE_PIXELS
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        filters = list(warnings.filters)
        with pytest.raises(ImageDecodeError) as refused, decode_image(_bomb_png()):
            pytest.fail("the bomb must not reach a decode")
        assert warnings.filters == filters
    assert not caught
    assert isinstance(refused.value.__cause__, Image.DecompressionBombWarning)
    assert limit == Image.MAX_IMAGE_PIXELS


def test_a_decompression_bomb_is_refused_by_the_picture_cache_and_desk() -> None:
    bomb = _bomb_png()
    with pytest.raises(ImageDecodeError):
        resize(bomb, 480)
    assert measure(bomb) is None


@pytest.mark.parametrize(
    "body",
    [_encoded("PNG")[:-5], _broken_png()],
    ids=["truncated", "malformed"],
)
def test_broken_png_verify_is_a_typed_decode_error(body: bytes) -> None:
    with pytest.raises(ImageDecodeError), decode_image(body) as image:
        image.verify()


@pytest.mark.parametrize(
    "body",
    list(_corrupt_avif()),
    ids=["open-runtime-error", "decode-syntax-error", "decode-runtime-error"],
)
def test_corrupt_avif_is_refused_by_every_decode_surface(body: bytes) -> None:
    with pytest.raises(ImageDecodeError), decode_image(body) as image:
        image.load()
    assert decode_rgb(body) is None
    assert measure(body) is None
    with pytest.raises(ImageDecodeError):
        resize(body, 60)


def test_resize_strips_exif_gps_and_icc_from_the_output() -> None:
    image = Image.new("RGB", (200, 120), (90, 40, 120))
    exif = image.getexif()
    exif[0x010F] = "SecretCam"
    exif[0x0110] = "SecretModel"
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (51.0, 30.0, 0.0)
    profile = b"\x00\x01\x02\x03" * 32
    body = _encoded("JPEG", image, exif=exif, icc_profile=profile)
    with Image.open(io.BytesIO(body)) as source:
        assert source.getexif().get(0x010F) == "SecretCam"
        assert source.getexif().get_ifd(0x8825)
        assert source.info.get("icc_profile") == profile
    output = resize(body, 100)
    with Image.open(io.BytesIO(output)) as resized:
        assert resized.format == "WEBP"
        assert "exif" not in resized.info
        assert "icc_profile" not in resized.info
        assert not resized.getexif()
        assert not resized.getexif().get_ifd(0x8825)
    assert b"SecretCam" not in output
    assert profile not in output
