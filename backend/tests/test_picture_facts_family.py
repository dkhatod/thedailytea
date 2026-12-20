"""One measured picture-fact family, judged on the real round-3 stills.

The stills are the news-art study's own files, not synthetic images: the hue oracle comes
from `news-art/source-round3.json` and the unchanged palette values are the round-3 look's
positive control (a new fact must not move the printed colours).
"""

from __future__ import annotations

import asyncio
import json
import math
import os
from pathlib import Path

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import refusal_of
from app.curated.contracts.form_route import FORM_REASON_CODES
from app.curated.contracts.picture_facts import PictureFacts
from app.curated.contracts.picture_scale import PictureScale
from app.curated.facts.chrome_pictures import classify, load_rules
from app.services.picture_sizes import Decoded, record_quality
from tests.curated_editor_fixtures import legacy_picture

ROOT = Path(__file__).resolve().parents[2]


def _local(relative: str) -> Path:
    """The harness data in this worktree, or in the checkout `TDT_HOME` names.

    The second place is a checkout that keeps the grabbed assets, which a worktree does not
    carry: the variable names it, and its default is the owner's main checkout.
    """
    here = ROOT / "harness-local" / relative
    if here.exists():
        return here
    home = Path(os.environ.get("TDT_HOME", Path.home() / "Documents" / "cs" / "thedailytea"))
    return home / "harness-local" / relative


ASSETS = _local("review/shots/news-art/round3/assets")
SOURCE = _local("agent-workflow/evidence/news-art/source-round3.json")

#: The real corpus day the headshot-refusal test reads, absent without the owner's harness-local.
_CORPUS_DAY = _local("corpus/real/live-2026-11-16.json")

requires_corpus = pytest.mark.skipif(
    not (ASSETS.is_dir() and SOURCE.is_file() and _CORPUS_DAY.is_file()),
    reason="the private corpus is absent; harness-local/ is untracked",
)


def _measured(url: str, body: bytes) -> PictureFacts:
    """The facts the real ingest write puts in a payload, from one whole-file decode."""

    async def fetch(_url: str) -> Decoded:
        return Decoded(body=body)

    payload, filled = asyncio.run(record_quality({"image": {"url": url}}, fetch, limit=1))
    assert filled == 1
    return PictureFacts.model_validate(payload["image"]["picture_facts"])


def _still(name: str) -> PictureFacts:
    return _measured(f"https://example.test/{name}", (ASSETS / name).read_bytes())


def _oklch_hue_of_hls_degrees(hue: float) -> float:
    """The study's sampled HLS hue on the OKLCH wheel, for an independent oracle.

    The study recorded HLS angles; `PicturePalette.key_hue` is OKLCH. A hue of 209° in HLS
    is 249° in OKLCH, so comparing the two numbers directly would fail for the wrong reason.
    """
    import colorsys

    red, green, blue = colorsys.hls_to_rgb(hue / 360, 0.5, 0.5)
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in (red, green, blue)
    ]
    lms = [
        math.cbrt(sum(weight * value for weight, value in zip(row, linear, strict=True)))
        for row in (
            (0.4122214708, 0.5363325363, 0.0514459929),
            (0.2119034982, 0.6806995451, 0.1073969566),
            (0.0883024619, 0.2817188376, 0.6299787005),
        )
    ]
    _, a, b = (
        sum(weight * value for weight, value in zip(row, lms, strict=True))
        for row in (
            (0.2104542553, 0.7936177850, -0.0040720468),
            (1.9779984951, -2.4285922050, 0.4505937099),
            (0.0259040371, 0.7827717662, -0.8086757660),
        )
    )
    return math.degrees(math.atan2(b, a)) % 360


@requires_corpus
@pytest.mark.parametrize(
    ("still", "study_day", "expected"),
    [
        ("faa.jpg", "28", ("#031830", "#44a1f8", "#f0f2f4", 0.964)),
        ("nvidia.jpg", "16", ("#172017", "#70cc75", "#f1f4f1", 0.516)),
    ],
)
def test_oklch_hue_and_unchanged_palette_on_real_art(
    still: str, study_day: str, expected: tuple[str, str, str, float]
) -> None:
    """One decode states clusters, a key hue and the round-3 colours, unchanged."""
    facts = _still(still)
    assert facts.palette is not None
    assert len(facts.palette.clusters) <= 8
    assert len(facts.palette.clusters) == len(
        sorted(facts.palette.clusters, key=lambda cluster: -cluster.share)
    )
    study = json.loads(SOURCE.read_text())["palettes"][study_day]["sampled_hue_deg"]
    assert facts.palette.key_hue is not None
    assert abs(facts.palette.key_hue - _oklch_hue_of_hls_degrees(study)) <= 25
    hex_night, hex_accent, hex_ink, chroma = expected
    assert (facts.palette.night, facts.palette.accent, facts.palette.ink) == (
        hex_night,
        hex_accent,
        hex_ink,
    )
    assert facts.palette.chroma == chroma
    assert facts.palette.darkest_saturated is not None
    assert facts.affordance.measured is True


@requires_corpus
def test_quiet_region_on_the_mercedes_band_but_not_the_faa_board() -> None:
    """A quiet area exists under the round-3 slab, but the board's art has none.

    The map and its region come from the same quantised copy as the palette. A region is a
    typed box with a share; a frame with no legible quiet area states `None`, never a box
    that would put type on ink.
    """
    mercedes = _still("mercedes.jpg")
    faa = _still("faa.jpg")
    assert len(mercedes.capacity.quiet_cells) == 36
    assert len(faa.capacity.quiet_cells) == 36
    mercedes_region = mercedes.capacity.quiet_region
    assert mercedes_region is not None
    assert mercedes_region.share >= 2 / 36
    assert mercedes_region.luma is not None
    assert mercedes_region.contrast_dark is not None
    box = mercedes_region.box
    assert 0.0 <= box[0] < box[2] <= 1.0 and 0.0 <= box[1] < box[3] <= 1.0
    # A dark, edge-free strip is quiet for paper ink (build 9: the region states both inks).
    # The board's art has no region light enough for ink, and its one region is dark.
    faa_region = faa.capacity.quiet_region
    if faa_region is not None:
        assert faa_region.luma is not None and faa_region.luma < 0.35
        assert faa_region.contrast_light is not None and faa_region.contrast_light > 4.5
    for facts in (mercedes, faa):
        assert facts.capacity.value_weight is not None
        assert 0.0 <= facts.capacity.value_weight <= 1.0


def test_chrome_rules_state_one_refusal_for_one_real_address() -> None:
    """The real headshot, avatar, logo and work still each get one code from the rules."""
    rules = load_rules()
    headshot = "https://platform.theverge.com/wp-content/uploads/sites/2/chorus/author_profile_images/195820/JESSICA_WEATHERBED.0.jpg?w=2400"
    avatar = "https://avatars.githubusercontent.com/u/348410951?s=60&v=4"
    logo = "https://s2.dev/s2-logotype.svg?dpl=dpl_5psJNq3YzTCo9RfBNnqod4EKsNuC"
    still = "https://cdn.arstechnica.net/wp-content/uploads/2026/09/epb.jpg"

    assert (
        classify(
            legacy_picture(url=headshot),
            alt="Jess Weatherbed",
            maker="Jess Weatherbed",
            rules=rules,
        ).refusal
        == "author_image"
    )
    assert classify(legacy_picture(url=avatar, px_w=40, px_h=40), rules=rules).refusal == "beacon"
    assert classify(legacy_picture(url=logo), rules=rules).refusal == "source_chrome"
    still_facts = classify(legacy_picture(url=still, px_w=514, px_h=498), rules=rules)
    assert still_facts.refusal is None and still_facts.usable_work_art
    assert "theverge" not in json.dumps(rules.model_dump()).casefold()
    assert "youtube" not in json.dumps(rules.model_dump()).casefold()


def test_the_three_real_hero_chrome_families_are_refused() -> None:
    """The reel's promo, brand mark and stock logo are source chrome, not story art.

    These are the exact addresses the 28 November reel printed as heroes. A real
    photograph must still pass: the name families are the first net, not a blanket rule.
    """
    rules = load_rules()
    chrome = (
        "https://platform.theverge.com/wp-content/uploads/sites/2/2026/11/"
        "classic-games-home-page-trimmed.jpeg?quality=90&strip=all&w=2400",
        "https://cdn.arstechnica.net/wp-content/uploads/2026/11/ars-petri-dish-640x360.jpg",
        "https://platform.theverge.com/wp-content/uploads/sites/2/2025/11/"
        "STK069_APPLE_TV_C.jpg?quality=90&strip=all&w=2400",
    )
    for url in chrome:
        result = classify(legacy_picture(url=url), rules=rules)
        assert result.refusal == "source_chrome", url
        assert result.usable_work_art is False
    work = classify(
        legacy_picture(
            url="https://cdn.arstechnica.net/wp-content/uploads/2026/09/epb.jpg",
            px_w=514,
            px_h=498,
        ),
        rules=rules,
    )
    assert work.refusal is None and work.usable_work_art


@requires_corpus
def test_build_states_the_headshot_refusal_from_the_real_payload() -> None:
    """The consuming path records the headshot refusal, not just the classifier helper."""
    from app.curated.facts.build import build_facts
    from app.curated.facts.adapter_types import StoredVersion

    corpus = json.loads((_local("corpus/real/live-2026-11-16.json")).read_text())
    raw = next(
        item
        for item in corpus["items"]
        if "author_profile_images" in (item["payload"].get("image") or {}).get("url", "")
    )
    item = build_facts(
        StoredVersion(
            item_id=raw["item_id"],
            version_id=raw["version_id"],
            source_id=raw["source"],
            plugin_id=raw["plugin"],
            type=raw["kind"],
            payload={
                "url": raw["url"],
                "image": raw["payload"]["image"],
                "body": [],
            },
            title=raw["title"],
            url=raw["url"],
            outlet=raw["source"],
        )
    )
    assert item.picture is None
    assert any(
        edit.kind == "source_chrome" and "author_profile_images" in edit.text
        for edit in item.body_edits
    )


def test_build_records_a_measured_refusal_from_one_classifier_call() -> None:
    """A kept void picture carries the refusal the classifier found, not a stale one."""
    from app.curated.contracts.picture_facts import PictureCapacity, facts_for
    from app.curated.facts.build import build_facts
    from app.curated.facts.adapter_types import StoredVersion

    stale = facts_for(
        url="https://example.test/void.jpg",
        capacity=PictureCapacity(px_w=1600, px_h=900, contrast=0.12),
        measured=True,
    ).model_dump(mode="json")
    stale["affordance"] = {"usable_work_art": True, "refusal": None, "measured": True}
    item = build_facts(
        StoredVersion(
            item_id="i2",
            version_id="v2",
            source_id="s2",
            plugin_id="rss",
            type="article",
            payload={
                "title": "A void plate",
                "author": "A Writer",
                "image": {"url": "https://example.test/void.jpg", "picture_facts": stale},
                "body": [],
            },
            title="A void plate",
            url="https://example.test/story",
        )
    )
    assert item.picture is not None
    assert refusal_of(item) == "void"


def test_scale_contract_carries_the_j5_layer_and_reasons() -> None:
    """Step 1 states the typed inputs the later critic reads, without judging them."""
    reason = Reason(kind="layout", code="picture.atmosphere", params={"sigma_px": 30})
    scale = PictureScale(
        native_px=(1900, 400),
        factor=2.0,
        layer="atmosphere",
        blur_sigma_px=30,
        floor_px=(120, 96),
        reasons=(reason,),
    )
    assert scale.layer == "atmosphere" and scale.blur_sigma_px == 30
    assert scale.floor_px == (120, 96) and scale.reasons == (reason,)
    for code in ("picture.upscaled_bounded", "picture.atmosphere", "composition.unaffordable"):
        assert code in FORM_REASON_CODES
    words = json.loads((ROOT / "backend/app/curated/styles/magazine/words.json").read_text())
    for code in (
        "picture.upscaled_bounded",
        "picture.atmosphere",
        "composition.unaffordable",
        "fit.picture_upscale_unstated",
        "night.no_usable_hue",
    ):
        assert words["reason_text"][code]["says"]
    assert refusal_of.__name__ == "refusal_of"
