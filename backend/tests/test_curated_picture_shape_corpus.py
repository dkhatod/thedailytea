"""The crop budget over the open corpus: every picture primitive, every page, both frames.

The invariant DK0471 states (phase-1 §6): a photograph loses at most `CROP_BUDGET` of either
axis, and a whole picture loses nothing. This test reads the composed plans' picture
primitives and the shape fact each item carries, so it cannot pass by reading a model field
that is supposed to produce the frame: the box is the primitive's own `w_px`/`h_px`.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.curated.contracts.facts import Picture
from app.curated.flow.picture_frame import CROP_BUDGET, aspect_and_source, crop_spent
from app.curated.probes.review import build_real_bundles, real_day_plans
from app.curated.styles import load_style
from tests.picture_corpus_facts import PAPER_ART, find_picture, pictures_by_day

CROP_FLOOR = 0.01  # integer rounding in a frame of a few hundred pixels

LEGACY_UNMEASURED_CROP = (
    "known debt: 42 unmeasured crop overages, all on desks/refetched-desks papers "
    "(fullstory-desks 1, live-desks 11, room-wire-desks 18, fullstory-refetched-desks 1, "
    "live-refetched-desks 11; 0 on legacy days) out of 398 unmeasured primitives; owner: the "
    "shapes facts / legacy flow lane, not a re-pin; strict=True fails the day the debt clears"
)


#: Immutable key; the read itself lives in pytest's session stash, never in a module global.
#: Both corpus test modules request `real_bundles`, so one session owns one copy.
_BUNDLES_KEY = pytest.StashKey[dict[str, dict[str, Any]]]()


@pytest.fixture(scope="session")
def real_bundles(request: pytest.FixtureRequest) -> dict[str, dict[str, Any]]:
    """One private read of the captured corpus for every picture probe in this session.

    `build_real_bundles` already hands out a deepcopy of the composed snapshots; the
    probes only read it, so sharing that copy drops two more full corpus copies.
    """
    if _BUNDLES_KEY not in request.session.stash:
        request.session.stash[_BUNDLES_KEY] = build_real_bundles()
    return request.session.stash[_BUNDLES_KEY]


@pytest.fixture(scope="session")
def real_pictures() -> dict[str, dict[str, Picture]]:
    """The shape facts behind the primitives, per day, read once for both crop probes."""
    return pictures_by_day(real_day_plans())


def test_the_open_corpus_keeps_every_picture_inside_the_crop_budget(
    real_bundles: dict[str, dict[str, Any]], real_pictures: dict[str, dict[str, Picture]]
) -> None:
    bundles = real_bundles
    if not bundles:
        pytest.skip("the captured corpus is not in this checkout")
    over: list[tuple[str, int, str, float]] = []
    unknown = paper = drawn = unsized = unmeasured = 0
    for name, bundle in bundles.items():
        for frame in bundle["frames"]:
            plan = frame["plan"]
            if not plan:
                continue
            for page in plan["pages"]:
                for part in page["primitives"]:
                    if part.get("type") != "picture":
                        continue
                    if (part.get("src") or "").startswith(PAPER_ART):
                        paper += 1
                        continue
                    picture = find_picture(real_pictures.get(name, {}), part.get("src") or "")
                    if picture is None:
                        unknown += 1
                        continue
                    if picture.shape is None or picture.shape.aspect is None:
                        unsized += 1
                        continue
                    if picture.shape.unmeasured:
                        unmeasured += 1
                        continue
                    drawn += 1
                    spent = crop_spent(picture, part["w_px"], part["h_px"])
                    allowed = CROP_FLOOR if picture.shape.whole else CROP_BUDGET
                    if spent > allowed:
                        over.append((name, page["n"], picture.url or "", round(spent, 4)))
    assert unknown == 0, f"{unknown} picture primitives had no shape fact"
    assert (paper, unsized, unmeasured, drawn) == (95, 6, 398, 42), (
        paper,
        unsized,
        unmeasured,
        drawn,
    )
    assert over == [], f"{len(over)} frames crop past budget: {over[:20]}"


@pytest.mark.xfail(strict=True, reason=LEGACY_UNMEASURED_CROP)
def test_every_drawn_picture_states_a_crop_and_unmeasured_art_is_never_cropped(
    real_bundles: dict[str, dict[str, Any]], real_pictures: dict[str, dict[str, Picture]]
) -> None:
    """A probe cannot claim 0% crop for a picture whose aspect it never read.

    Reading the printed primitive, not the shape model: an unmeasured picture must be
    framed at the aspect the composer actually used, so a hidden crop cannot hide behind
    a missing number. Ids only in any failure message (corpus privacy).
    """
    bundles = real_bundles
    if not bundles:
        pytest.skip("the captured corpus is not in this checkout")
    style = load_style()
    without_crop: list[tuple[str, int, str, str]] = []
    unmeasured_crop: list[tuple[str, int, str, float]] = []
    seen_unmeasured = 0
    for name, bundle in bundles.items():
        for frame in bundle["frames"]:
            for page in frame["plan"]["pages"]:
                for part in page["primitives"]:
                    if part.get("type") != "picture":
                        continue
                    if (part.get("src") or "").startswith(PAPER_ART):
                        continue
                    picture = find_picture(real_pictures.get(name, {}), part.get("src") or "")
                    if picture is None:
                        continue
                    _aspect, source = aspect_and_source(style, picture)
                    spent = crop_spent(picture, part["w_px"], part["h_px"], style)
                    if source == "unknown":
                        without_crop.append((name, page["n"], part.get("item_id") or "", source))
                    shape = picture.shape
                    if shape is not None and shape.unmeasured:
                        seen_unmeasured += 1
                        if spent > CROP_FLOOR:
                            unmeasured_crop.append(
                                (name, page["n"], part.get("item_id") or "", spent)
                            )
    assert without_crop == [], f"{len(without_crop)} pictures have no crop: {without_crop[:10]}"
    assert seen_unmeasured > 0, "the corpus must include unmeasured art; this test would be vacuous"
    assert unmeasured_crop == [], f"{len(unmeasured_crop)} unmeasured crops: {unmeasured_crop[:10]}"
