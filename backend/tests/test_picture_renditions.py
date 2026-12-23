"""Plan-aware drawn renditions, the independent quality oracle and the screen policy."""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.core.picture_oracle import compare
from app.services.picture_renditions import (
    POLICIES,
    drawn_renditions,
    edition_renditions,
    encode_rendition,
    rendition_class_for,
    screen_rendition,
)

ROOT = Path(__file__).resolve().parents[2]
SHADOW = ROOT / "frontend/static/beat/shadow-bird.jpg"
HERO = ROOT / "frontend/static/beat/bleed-hero-awake.jpg"


def photo(path: Path = SHADOW) -> bytes:
    return path.read_bytes()


def with_alpha(body: bytes) -> bytes:
    with Image.open(io.BytesIO(body)) as opened:
        image = opened.convert("RGBA")
    alpha = Image.new("L", image.size, 128)
    image.putalpha(alpha)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def plan(*primitives: dict[str, object]) -> dict[str, object]:
    return {"schema_version": "1", "pages": [{"n": 1, "primitives": list(primitives)}]}


def test_drawn_renditions_are_the_exact_unique_pairs_the_plan_prints() -> None:
    one = plan(
        {"type": "picture", "src": "https://a.test/1.jpg", "w_px": 100, "picture_item_id": "i1"},
        {"type": "picture", "src": "https://a.test/1.jpg", "w_px": 300, "picture_item_id": "i1"},
        {"type": "picture", "src": "https://a.test/2.jpg", "w_px": 650},
        {"type": "picture", "src": "https://a.test/2.jpg", "w_px": 100},
        {"type": "text", "src": "https://a.test/ignored.jpg", "w_px": 100},
        {"type": "picture", "src": "  ", "w_px": 100},
        {"type": "picture", "src": "https://a.test/zero.jpg", "w_px": 0},
    )
    two = plan(
        {"type": "picture", "src": "https://a.test/1.jpg", "w_px": 100, "picture_item_id": "i1"},
        {"type": "picture", "src": "https://a.test/3.jpg", "w_px": 745, "item_id": "i3"},
    )
    found = drawn_renditions(one, two)
    assert [(one_rend.src, one_rend.width, one_rend.item_id) for one_rend in found] == [
        ("https://a.test/1.jpg", 480, "i1"),
        ("https://a.test/2.jpg", 480, None),
        ("https://a.test/1.jpg", 960, "i1"),
        ("https://a.test/2.jpg", 1440, None),
        ("https://a.test/3.jpg", 1440, "i3"),
    ]
    assert len(found) == len({(one_rend.src, one_rend.width) for one_rend in found})
    assert edition_renditions({"a4": one, "phone": two}) == found


def test_the_lead_fixture_draws_one_retina_width_not_three_blanket_widths() -> None:
    lead = json.loads((ROOT / "frontend/src/lib/curated/fixtures/lead.json").read_text())
    found = drawn_renditions(lead)
    assert [(one.src, one.width) for one in found] == [
        ("https://images.example.com/the-long-shore/tide-mill.jpg", 960)
    ]
    blanket = {(one.src, width) for one in found for width in (480, 960, 1440)}
    assert len(found) < len(blanket)


def test_the_oracle_measures_identical_pixels_and_detects_a_difference() -> None:
    body = with_alpha(photo())
    with Image.open(io.BytesIO(body)) as opened:
        reference = opened.copy()
    same = compare(reference, reference)
    assert same.ssim == pytest.approx(1.0, abs=1e-9)
    assert same.psnr == 99.0
    assert same.edge == 0.0
    assert same.alpha_mae == 0.0
    changed = reference.copy()
    changed.putpixel((10, 10), (0, 0, 0, 0))
    other = compare(reference, changed)
    assert other.ssim < 1.0
    assert other.alpha_mae is not None and other.alpha_mae > 0.0


def test_photo_policy_takes_q70_only_when_the_independent_gate_passes() -> None:
    result = encode_rendition(photo(), 480, rendition_class="photo")
    assert result.quality == 70
    assert result.choice == "q70"
    metrics = result.metrics
    gate = POLICIES["photo"].q70_gate
    assert metrics is not None and gate is not None
    assert metrics.ssim >= gate.ssim
    assert metrics.psnr >= gate.psnr
    assert metrics.edge <= gate.edge
    assert result.body[:4] == b"RIFF" and result.body[8:12] == b"WEBP"
    assert len(result.body) < len(photo())


def test_text_policy_never_uses_q70_and_hard_content_bumps_or_keeps_lossless() -> None:
    easy = encode_rendition(photo(), 480, rendition_class="text")
    assert easy.quality == 80
    assert easy.choice == "q80"
    hard = encode_rendition(photo(HERO), 480, rendition_class="text")
    assert hard.quality != 70
    assert hard.quality is not None and hard.quality >= 80
    assert hard.lossless is False
    assert hard.choice == "q90_gate_miss"
    assert len(hard.body) < len(encode_rendition(photo(HERO), 480, print_master=True).body)


def test_alpha_cutout_keeps_exact_alpha_and_never_takes_q70() -> None:
    result = encode_rendition(with_alpha(photo()), 480, rendition_class="cutout")
    assert result.quality != 70
    assert result.width == 480 and result.height == 480
    assert result.lossless or (result.metrics is not None and result.metrics.alpha_mae == 0.0)


def test_print_master_is_explicitly_lossless_and_pixel_exact() -> None:
    source = photo()
    screen = encode_rendition(source, 320, rendition_class="photo")
    master = encode_rendition(source, 320, print_master=True)
    assert master.lossless is True and master.quality is None
    assert master.choice == "print_master"
    assert master.body != screen.body
    with Image.open(io.BytesIO(master.body)) as opened:
        encoded = opened.copy()
    with Image.open(io.BytesIO(source)) as opened:
        reference = opened.convert("RGB").resize((320, 320), Image.Resampling.LANCZOS)
    assert np.array_equal(np.asarray(encoded.convert("RGB")), np.asarray(reference))


def test_the_screen_route_picks_the_class_from_measured_facts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from app.services.picture_facts_store import PictureFactsStore

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    photo_url = "https://a.test/x.jpg"
    text_url = "https://a.test/screenshot.png"
    assert rendition_class_for(None) == "text"
    assert rendition_class_for(photo_url) == "text"
    store = PictureFactsStore.at()
    store.write(photo_url, {"capacity": {"baked_text": []}})
    store.write(text_url, {"capacity": {"baked_text": [[0.1, 0.1, 0.2, 0.2]]}})
    assert rendition_class_for(photo_url) == "photo"
    assert rendition_class_for(text_url) == "text"
    body = photo()
    assert screen_rendition(body, 480, photo_url)[:4] == b"RIFF"
