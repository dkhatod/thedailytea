"""A picture that would paint nothing never earns a frame: the consumers refuse it.

Terra's r5 review of the committed tree named empty frames in the live body (a4 pp. 6 and
11-12): the image requests all succeeded, so those frames held a beacon (a spacer that loads
and paints nothing) or a void (a file with no range). One rule answers all of them, and every
selection path asks it: a desk cell, a page zone, the cover's lead. A refused picture prints
type instead — never an empty box (the owner's rule, 17 November).
"""

from __future__ import annotations

import pytest

from app.core.picture_quality import VOID_CONTRAST_AT
from app.curated.contracts.editorial import Feature
from app.curated.contracts.facts import VOID_CONTRAST_AT as CONTRACT_VOID_CONTRAST_AT
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.flow.book import cuts_for
from app.curated.flow.compose_page import PageFiller
from app.curated.flow.desk_format import has_still
from app.curated.flow.page_templates import TEMPLATES, by_name
from app.curated.styles import load_style
from tests.curated_critic_fixture import editorial_of
from tests.curated_editor_fixtures import facts, picture_of
from tests.curated_picture_fixtures import recast
from tests.test_curated_covers import first_cover

STYLE = load_style()
CUTS = cuts_for(STYLE)
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")
ROOM_PX = FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px


def _photo(item_id: str = "i0", **measured: object):
    """An item whose picture states a real photograph's size and measurements."""
    item = facts(item_id, minutes=4, words=120, picture=True)
    capacity = PictureCapacity(
        px_w=1600,
        px_h=1067,
        aspect_label="3:2",
        sharpness=0.7,
        contrast=0.55,
    ).model_copy(update=measured)
    return item.model_copy(update={"picture": recast(picture_of(item), capacity=capacity)})


def test_a_measured_photograph_is_a_still() -> None:
    """The rule refuses what cannot paint; a measured photograph is not refused."""
    assert has_still(_photo())


def test_a_picture_the_pipeline_never_measured_is_not_a_still() -> None:
    """A 7300 px file the decode ceiling left unmeasured has no still (DK0415).

    The live day's page 6 drew `GettyImages-2298538124.jpg` — 12 MB, 7300x4867, one of the
    files past the 3 MB decode ceiling — and the owner saw an empty photo. The pipeline
    never decoded it, so the paper has no evidence it paints, and the story prints type.
    """
    giant = _photo(
        px_w=7300,
        px_h=4867,
        aspect_label="7300:4867",
        sharpness=None,
        contrast=None,
    )
    assert not has_still(giant), "an unmeasured 7300 px file was drawn as a still"


def test_the_contract_states_the_pipeline_s_void_threshold() -> None:
    """The contract may not import `app.core`, so the threshold is stated twice: pinned here.

    `contracts.facts` copies ingest's number because the curated contracts stand alone
    (import-linter). A copy nothing reads together drifts: this assertion is what makes the
    copy's promise ("a change there changes this") true.
    """
    assert CONTRACT_VOID_CONTRAST_AT == VOID_CONTRAST_AT


def test_a_void_picture_is_not_a_still() -> None:
    """A frame with no range carries no photograph: contrast is the fact that says so."""
    void = _photo(contrast=VOID_CONTRAST_AT - 0.05)
    assert not has_still(void), "a void plate was drawn as a still"


def test_a_picture_below_the_pixel_floor_is_not_a_still() -> None:
    """A spacer that loads and paints nothing: 40x40 is not a picture on newsprint."""
    assert not has_still(_photo(px_w=40, px_h=40))


def test_a_letterbox_band_is_not_a_still() -> None:
    """A 1-pixel rule inside an image file states no story: a band is refused by shape."""
    assert not has_still(_photo(px_w=2000, px_h=182, aspect_label="500:46"))


def test_a_chrome_address_is_not_a_still() -> None:
    """An analytics address is never a story's picture, whatever size it claims."""
    item = _photo()
    assert not has_still(
        item.model_copy(
            update={
                "picture": recast(
                    picture_of(item),
                    url="https://stats.example.test/pixel.gif?track=1",
                )
            }
        )
    )


def test_a_page_zone_does_not_print_a_refused_picture() -> None:
    """The compositor's picture zone asks the same rule: a void item prints no plate."""
    ids = ["i0", *[f"i{index}" for index in range(1, 9)]]
    pool = {}
    for index, item_id in enumerate(ids):
        item = facts(item_id, minutes=4, words=120, picture=index % 3 == 0)
        if item.picture is not None:
            item = item.model_copy(
                update={
                    "picture": recast(
                        item.picture,
                        url=f"https://example.test/p{index}.jpg",
                        capacity=PictureCapacity(
                            px_w=1600,
                            px_h=1067,
                            aspect_label="3:2",
                            sharpness=0.7,
                            contrast=0.55,
                        ),
                    )
                }
            )
        pool[item_id] = item
    base = picture_of(pool["i0"]).facts.capacity
    void = pool["i0"].model_copy(
        update={
            "picture": recast(
                picture_of(pool["i0"]),
                capacity=base.model_copy(update={"contrast": 0.12}),
            )
        }
    )
    pool["i0"] = void
    filler = PageFiller(
        style=STYLE,
        cuts=CUTS,
        facts=pool,
        ids=tuple(ids),
        template=by_name("still_hero") or TEMPLATES[0],
        content_px=FRAME.content_px,
        column_px=FRAME.columns_px[0],
        gutter_px=FRAME.gutter_px,
        desk_id="watching",
        line_px=FRAME.line_px,
        band_gap_px=STYLE.tokens.spacing_px[1],
    )
    drawn: list[str] = []
    while not filler.done:
        page = filler.next(ROOM_PX)
        assert page is not None
        drawn.extend(
            part.src or "" for part in page.parts if part.type == "picture" and part.item_id == "i0"
        )
    assert not drawn, f"a void plate drew a frame: {drawn}"


def _lead_plan():
    """An edition whose lead is `lead-1`, with enough features not to be a quiet day."""
    plan = editorial_of()
    lead = Feature.model_construct(item_id="lead-1", page=2, minutes=4)
    first = plan.features[0]
    extras = [first.model_copy(update={"item_id": f"extra-{index}"}) for index in (1, 2)]
    return plan.model_copy(update={"lead": "lead-1", "features": [lead, *extras]})


@pytest.mark.parametrize(
    ("measured", "expected"),
    [
        ({"contrast": 0.55}, "picture-lead"),
        ({"contrast": VOID_CONTRAST_AT - 0.05}, "type-only"),
        ({"px_w": 40, "px_h": 40}, "type-only"),
    ],
)
def test_the_cover_never_prints_a_lead_picture_that_cannot_paint(
    measured: dict[str, object], expected: str
) -> None:
    """A lead whose plate would paint nothing gets the type cover, not an empty frame."""
    lead = _photo("lead-1", **measured)
    assert first_cover(_lead_plan(), {"lead-1": lead}).name == expected


def _bar(height: int, y_px: int = 0):
    """One measured part, at the height and the offset a test states."""
    import dataclasses

    from app.curated.flow.block_parts import Part

    part = Part(
        type="rule",
        role="rule",
        tone="ink",
        cut="body",
        size_px=10,
        line_px=height,
        w_px=400,
        height_px=height,
    )
    return dataclasses.replace(part, y_px=y_px)


def test_a_rundown_cover_keeps_its_rows_glued_and_breathes_in_one_place() -> None:
    """The spare height of a rundown cover is air around the rows, not a gap between them.

    DK0392 measured the committed cover at gaps of 53/53/66 px between rows the style glues
    at 6 px: the rows floated apart under the masthead. A newspaper breathes in one place,
    and the rows are one block of type (the manager's routing note, 17 November).
    """
    from app.curated.flow.furniture.cover import breathe
    from app.curated.flow.measure.block_layout import height_of

    head = [_bar(60, 0), _bar(20, 66)]
    parts = [*head]
    top = 92
    for _ in range(3):
        parts.append(_bar(30, top))
        top += 36
    breathe(parts, len(head), 400)
    gaps = [
        parts[index].y_px - (parts[index - 1].y_px + parts[index - 1].height_px)
        for index in range(len(head) + 1, len(parts))
    ]
    assert set(gaps) == {6}, f"the rundown rows floated apart: {gaps}"
    last_head = parts[len(head) - 1]
    after_head = parts[len(head)].y_px - (last_head.y_px + last_head.height_px)
    assert after_head > 6, "the spare height did not reach the cover's one air gap"
    assert height_of(parts) < 400, "the air was not shared with the foot"
    assert parts[0].y_px == 0, "the masthead moved off the box's top"
