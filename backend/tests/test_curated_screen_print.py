"""A screen prints the rendition its box needs, and the wall fills the measure it was given.

The wall and the feature page printed the file the payload happened to name — YouTube's 320 px
`mqdefault` — while the host published four forms up to 1280x720. Measured on 1 Dec 2026 through
`scripts/page_png.py`: the feature's still was 320 px wide on a 646 px measure, and no wall screen
could be taller than the 320 file's 180 px on a 1019 px page, so the sheet could not fill its
measure and no screen could dominate.

These are the falsifiers for the fix, on fixtures (a second, not a corpus): the real nights are
shot with `page_png`. They live in this module, not in `test_curated_desk_forms.py`, because the
budget cases there belong to the desk-forms seam and these four belong to the screen's own
picture.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.editor.plan import make_plan
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, legacy_picture
from tests.wall_fixtures import FORM_DESK, STILL, videos, walled_style

#: The four forms YouTube publishes for one video, with the 4:3 forms' content box stated: the
#: ladder a page must read instead of the file the payload happened to name.
LADDER_FORMS: list[dict[str, Any]] = [
    {
        "url": "https://i.ytimg.com/vi/ladder/mqdefault.jpg",
        "w_px": 320,
        "h_px": 180,
        "content_box": None,
    },
    {
        "url": "https://i.ytimg.com/vi/ladder/hqdefault.jpg",
        "w_px": 480,
        "h_px": 360,
        "content_box": [0.0, 0.125, 1.0, 0.875],
    },
    {
        "url": "https://i.ytimg.com/vi/ladder/sddefault.jpg",
        "w_px": 640,
        "h_px": 480,
        "content_box": [0.0, 0.125, 1.0, 0.875],
    },
    {
        "url": "https://i.ytimg.com/vi/ladder/maxresdefault.jpg",
        "w_px": 1280,
        "h_px": 720,
        "content_box": None,
    },
]


def _paper(items, *, desks: tuple[dict, ...]) -> PagePlan:
    """One composed paper: the house style plus the fixture desk, its items routed to it."""
    style = walled_style(*desks)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    composed = compose_plans(style=style, editorial=plan, facts={one.item_id: one for one in items})
    return composed.lead_frame


def _laddered(count: int, **kwargs: Any):
    """`count` videos whose still states the host's whole ladder, not one 320 px file."""
    from app.curated.contracts.picture_facts import PictureRendition

    forms = tuple(PictureRendition.model_validate(one) for one in LADDER_FORMS)
    out = []
    for one in videos(count, **kwargs):
        picture = legacy_picture(**STILL)
        out.append(
            one.model_copy(
                update={
                    "picture": picture.model_copy(
                        update={"facts": picture.facts.model_copy(update={"renditions": forms})}
                    )
                }
            )
        )
    return out


def _groups(page: Page) -> set[str]:
    return {str(one.group_id or "") for one in page.primitives}


def _wall_page(paper: PagePlan) -> Page:
    return next(page for page in paper.pages if any(g.startswith("wall:") for g in _groups(page)))


def _feature_page(paper: PagePlan) -> Page:
    return next(
        page for page in paper.pages if any(g.startswith("feature:") for g in _groups(page))
    )


def _screens(page: Page) -> list[Primitive]:
    return [one for one in page.primitives if one.type == "picture"]


def _params(paper: PagePlan, code: str) -> list[dict]:
    return [dict(one.params or {}) for one in paper.findings if one.code == code]


def _biggest(screens: list[Primitive]) -> Primitive:
    return max(screens, key=lambda one: one.w_px * one.h_px)


def test_a_screen_prints_from_the_rendition_its_box_needs() -> None:
    """A screen's file is the ladder's form, never the 320 px copy drawn wider than it is.

    `picture_scale.native_px` is the file the page asked for: every screen that prints wider than
    the 320 px copy's own width states a bigger form, and no screen claims an upscale.
    """
    paper = _paper(_laddered(9), desks=(FORM_DESK,))
    screens = _screens(_wall_page(paper))
    biggest = _biggest(screens)
    assert biggest.src.endswith(("hqdefault.jpg", "sddefault.jpg", "maxresdefault.jpg")), (
        f"the biggest screen prints {biggest.src.rsplit('/', 1)[-1]}, not a larger form"
    )
    for one in screens:
        assert one.picture_scale is not None and one.picture_scale.native_px is not None
        assert one.picture_scale.native_px[0] >= min(one.w_px, 480), (
            f"a {one.w_px} px screen prints {one.picture_scale.native_px[0]} px of file"
        )


def test_the_size_floor_row_decides_whether_a_screen_dominates() -> None:
    """The row says how far the wall may go for one dominant screen, and the sheet obeys it.

    `WallSpec.size_floor` is the stated share the least screen may print of the tallest. At the
    house's 0.62 the wall is a contact sheet of near-equal screens; at 0.25 one screen takes the
    measure and the rest stand beside it. This is the knob the owner's "one dominant when its
    pixels allow" lives in — a row, not a line.
    """
    low_floor = {**FORM_DESK["wall"], "size_floor": 0.25}
    style = walled_style({**FORM_DESK, "wall": low_floor})
    frame = next(one for one in style.frames if one.frame_id == "a4")
    content_h = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    tape = _laddered(11, minutes=[61, 45, 29, 28, 14, 12, 12, 2, 2, 1, 1])

    uniform = _screens(_wall_page(_paper(tape, desks=(FORM_DESK,))))
    heights = sorted(one.h_px for one in uniform)
    middle = heights[len(heights) // 2]
    assert max(heights) < 1.8 * middle, (
        f"the house's floor let a {max(heights)} px screen stand beside a {middle} px one: "
        "the row is not read"
    )

    dominated = _screens(_wall_page(_paper(tape, desks=({**FORM_DESK, "wall": low_floor},))))
    biggest = _biggest(dominated)
    assert biggest.h_px >= content_h * 0.28, (
        f"a 0.25 floor prints a {biggest.h_px} px lead on a {content_h} px measure"
    )
    assert biggest.h_px >= 1.8 * sorted(one.h_px for one in dominated)[len(dominated) // 2], (
        "a 0.25 floor still prints no screen that dominates the wall"
    )


def test_the_feature_s_still_prints_at_the_rendition_its_card_needs() -> None:
    """The feature's still is asked at the size its card prints, never at the 320 px file."""
    paper = _paper(_laddered(6), desks=(FORM_DESK,))
    card = _params(paper, "feature.card_fit")[-1]
    assert card["rendition"] > 320, (
        f"the card states rendition {card['rendition']} px: the ladder was not asked"
    )
    still = next(
        one
        for one in _feature_page(paper).primitives
        if one.type == "picture" and str(one.group_id or "").startswith("feature:")
    )
    assert still.src.endswith(("hqdefault.jpg", "sddefault.jpg", "maxresdefault.jpg")), (
        f"the feature prints {still.src.rsplit('/', 1)[-1]}"
    )


def test_a_running_time_prints_as_the_source_stated_it() -> None:
    """A stated second prints `36:46`, once: every page reads the one word for a running time.

    The feature page and the wall each kept their own clock and printed `37:00` for a source that
    stated minutes only. The film vocabulary's own word prints a stated second (`36:46`) and a
    minutes-only length as `37 min`, and both pages read it.
    """
    from app.curated.contracts.facts import Length

    items = videos(3, minutes=[37, 12, 2])
    items[0] = items[0].model_copy(
        update={"length": Length(value=37, unit="watch", source="stated", seconds=2206)}
    )
    items[1] = items[1].model_copy(
        update={"length": Length(value=12, unit="watch", source="stated", seconds=704)}
    )
    paper = _paper(items, desks=(FORM_DESK,))
    said = " ".join(
        line.text
        for one in _feature_page(paper).primitives
        if one.type == "text"
        for line in one.lines
    )
    assert "36:46" in said, f"the feature's on-screen display prints {said!r}, not 36:46"
    wall = " ".join(
        line.text
        for one in _wall_page(paper).primitives
        if one.type == "text"
        for line in one.lines
    )
    assert "11:44" in wall and "37:00" not in wall, (
        f"the wall's corner timecodes print {wall!r}: they do not read the one word a stated "
        "running time prints"
    )
