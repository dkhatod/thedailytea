"""Supplied-alpha encodings, crisp edge measurement, and duplicate claim arbitration."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.core.supplied_alpha import AlphaUnreadable, measure_supplied, read_alpha
from app.curated.contracts.pack import PackAsset, PackCutout
from app.services.supplied_cutout import SuppliedCutout, apply_supplied_cutout

FRAME = (80, 60)
SOURCE = "https://example.test/source.png"


@pytest.fixture(autouse=True)
def _derived_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    monkeypatch.setenv("MATTE_MODEL_DIR", str(tmp_path / "models"))


def _png(image: Image.Image, **save_kwargs: Any) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", **save_kwargs)
    return buffer.getvalue()


def _source_png() -> bytes:
    image = Image.new("RGB", FRAME, (30, 60, 90))
    ImageDraw.Draw(image).rectangle((8, 6, FRAME[0] - 9, FRAME[1] - 7), fill=(200, 120, 40))
    return _png(image)


def _mask(*, soft: bool = False) -> Image.Image:
    alpha = Image.new("L", FRAME, 0)
    ImageDraw.Draw(alpha).ellipse(
        (FRAME[0] * 0.15, FRAME[1] * 0.1, FRAME[0] * 0.85, FRAME[1] * 0.9), fill=255
    )
    return alpha.filter(ImageFilter.GaussianBlur(4)) if soft else alpha


def _sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _record(body: bytes) -> dict[str, Any]:
    return {
        "url": SOURCE,
        "kind": "illustration",
        "picture_facts": {
            "capacity": {"px_w": FRAME[0], "px_h": FRAME[1]},
            "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
            "content_hash": _sha(body),
        },
    }


def _asset(
    alpha: bytes, *, source_digest: str, kind: Literal["portrait", "object", "general"] = "object"
) -> PackAsset:
    return PackAsset(
        path="cutouts/alpha.png",
        sha256=_sha(alpha),
        licence="CC-BY-4.0",
        cutout=PackCutout(source_digest=source_digest, frame_px=FRAME, kind=kind),
    )


def test_a_palette_indexed_grayscale_mask_reads_as_its_grayscale_values() -> None:
    mask = _mask()
    supplied = read_alpha(_png(mask.convert("P")))
    assert (supplied.px_w, supplied.px_h) == FRAME
    assert np.array_equal(supplied.alpha, np.asarray(mask, dtype=np.float32) / 255.0)


def test_a_palette_indexed_grayscale_mask_measures_a_supplied_plate() -> None:
    source = _source_png()
    matte, why = measure_supplied(
        source,
        _png(_mask().convert("P")),
        model="supplied:palette",
        kind="object",
        cut="object",
        frame_px=FRAME,
    )
    assert why is None
    assert matte is not None
    assert (matte.px_w, matte.px_h) == FRAME
    assert 0.0 < matte.coverage < 1.0
    assert matte.holds_px == matte.px_w


def test_a_palette_with_transparency_keeps_its_alpha_channel() -> None:
    mask = _mask()
    supplied = read_alpha(_png(mask.convert("P"), transparency=0))
    expected = np.where(np.asarray(mask) == 0, 0.0, 1.0).astype(np.float32)
    assert np.array_equal(supplied.alpha, expected)


def test_a_colored_palette_without_transparency_is_refused_not_guessed() -> None:
    indexed = Image.new("RGB", FRAME, (200, 30, 40)).quantize(colors=8)
    with pytest.raises(AlphaUnreadable, match="palette"):
        read_alpha(_png(indexed))


def test_a_16_bit_grayscale_mask_is_refused_as_unreadable() -> None:
    values = np.where(np.asarray(_mask()) > 0, 65535, 0).astype(np.uint16)
    with pytest.raises(AlphaUnreadable):
        read_alpha(_png(Image.fromarray(values)))


def test_a_palette_indexed_mask_stores_a_crisp_offer_with_zero_ramp(tmp_path: Path) -> None:
    body = _source_png()
    alpha = _png(_mask().convert("P"))
    pack = tmp_path / "pack"
    (pack / "cutouts").mkdir(parents=True)
    (pack / "cutouts" / "alpha.png").write_bytes(alpha)
    asset = _asset(alpha, source_digest=_sha(body), kind="object")
    outcome = apply_supplied_cutout(
        _record(body), body, (SuppliedCutout(pack_dir=pack, asset=asset),)
    )
    assert outcome is not None and outcome.absent is None
    assert outcome.fact is not None
    assert outcome.fact["ramp_px"] == 0.0
    assert outcome.fact["holds_px"] == FRAME[0]
    assert outcome.fact["cutout"]["origin"] == "supplied"
    assert outcome.fact["cutout"]["holds_px"] == FRAME[0]


def test_a_crisp_binary_mask_records_zero_ramp_and_holds_its_plate_width() -> None:
    source = _source_png()
    crisp, crisp_why = measure_supplied(
        source,
        _png(_mask()),
        model="supplied:crisp",
        kind="object",
        cut="object",
        frame_px=FRAME,
    )
    soft, soft_why = measure_supplied(
        source,
        _png(_mask(soft=True)),
        model="supplied:soft",
        kind="object",
        cut="object",
        frame_px=FRAME,
    )
    assert crisp_why is None and crisp is not None
    assert soft_why is None and soft is not None
    assert crisp.ramp_px == 0.0
    assert crisp.holds_px == crisp.px_w
    assert soft.ramp_px > 0.0
    assert 0 < soft.holds_px < crisp.holds_px


def test_conflicting_duplicate_claims_for_one_asset_refuse_instead_of_taking_manifest_order(
    tmp_path: Path,
) -> None:
    body = _source_png()
    alpha = _png(_mask())
    pack = tmp_path / "pack"
    (pack / "cutouts").mkdir(parents=True)
    (pack / "cutouts" / "alpha.png").write_bytes(alpha)
    digest = _sha(body)
    first = _asset(alpha, source_digest=digest, kind="object")
    second = first.model_copy(
        update={"cutout": PackCutout(source_digest=digest, frame_px=FRAME, kind="portrait")}
    )
    bindings = (
        SuppliedCutout(pack_dir=pack, asset=first),
        SuppliedCutout(pack_dir=pack, asset=second),
    )
    outcome = apply_supplied_cutout(_record(body), body, bindings)
    assert outcome is not None
    assert outcome.fact is None
    assert outcome.absent == "provenance_inconsistent"


def test_identical_duplicate_claims_keep_the_same_offer(tmp_path: Path) -> None:
    body = _source_png()
    alpha = _png(_mask())
    pack = tmp_path / "pack"
    (pack / "cutouts").mkdir(parents=True)
    (pack / "cutouts" / "alpha.png").write_bytes(alpha)
    asset = _asset(alpha, source_digest=_sha(body), kind="object")
    bindings = (
        SuppliedCutout(pack_dir=pack, asset=asset),
        SuppliedCutout(pack_dir=pack, asset=asset.model_copy()),
    )
    outcome = apply_supplied_cutout(_record(body), body, bindings)
    assert outcome is not None
    assert outcome.absent is None
    assert outcome.fact is not None
    assert outcome.fact["cutout"]["kind"] == "object"
    assert outcome.fact["cutout"]["origin"] == "supplied"
