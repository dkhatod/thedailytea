"""A desk's stated forms take the pages its budget allows (D154, ADR-0121).

A desk row states its forms — a feature page, a wall of screens — and each form states the pages
it needs. The desk's `page_cap` is the budget every page the desk prints is counted against: the
same count `flow/reading_front.py` and `flow/compose_settle.py` read, so a designer tunes one
number and the paper's page count changes. These tests are the form's falsifiers:

- **the budget**: a form gets a page of its own, the numbers run 1..N, and `page_cap` moves the
  wall off the feature's page;
- **the ground**: a page a form draws prints on its desk's Look, never on the paper's cream;
- **the wall's own measurements**: floor, once, pixels, lettering, collision;
- **the two knobs** (`page_cap`, `envelope_margin`) and **the second consumer**: a board of
  pictures sized by the copy's own length, two pages of wall, one data row and no engine line
  naming it.

Every test is a fixture: a second, not a corpus. The real nights are shot with `page_png`.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.editor.plan import make_plan
from app.curated.flow.continuation import with_continuation
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition
from tests.wall_fixtures import (
    FORM_DESK,
    MOODBOARD_DESK,
    videos,
    walled_style,
)


def _paper(items, *, desks: tuple[dict, ...], source: str = "clips") -> PagePlan:
    """One composed paper: the house style plus the fixture desk, its items routed to it."""
    style = walled_style(*desks)
    plan = make_plan(
        edition(*items, source_desks={"src1": source}), cut_rule=HOUSE_RULE, style=style
    )
    facts_by_id = {item.item_id: item for item in items}
    return compose_plans(style=style, editorial=plan, facts=facts_by_id).lead_frame


def _codes(paper: PagePlan) -> list[str]:
    return [one.code for one in paper.findings]


def _params(paper: PagePlan, code: str) -> list[dict]:
    return [dict(one.params or {}) for one in paper.findings if one.code == code]


def _groups(page: Page) -> set[str]:
    return {str(one.group_id or "") for one in page.primitives}


def _wall_pages(paper: PagePlan) -> list[Page]:
    return [page for page in paper.pages if any(g.startswith("wall:") for g in _groups(page))]


def _feature_pages(paper: PagePlan) -> list[Page]:
    return [page for page in paper.pages if any(g.startswith("feature:") for g in _groups(page))]


def _stripped(one: Primitive) -> bool:
    """Whether a primitive is a frame of the short-clips strip under the wall."""
    return str(one.group_id or "").startswith("wall.strip:")


def _screens(page: Page) -> list[Primitive]:
    return [one for one in page.primitives if one.type == "picture"]


# --------------------------------------------------------------------------- the budget


def test_a_desk_s_stated_forms_take_the_pages_its_budget_allows() -> None:
    """`page_cap: 2` and two stated forms: the feature keeps the desk's page, the wall gets one."""
    paper = _paper(videos(9), desks=(FORM_DESK,))
    feature_pages, wall_pages = _feature_pages(paper), _wall_pages(paper)
    assert feature_pages, "the desk's stated feature page never reached the paper"
    assert wall_pages, "the desk's stated wall never reached the paper"
    assert {one.n for one in feature_pages}.isdisjoint({one.n for one in wall_pages}), (
        "the feature and the wall print on one page, and the desk states two"
    )
    assert "desk.page_budget" in _codes(paper), _codes(paper)
    budget = _params(paper, "desk.page_budget")[-1]
    assert budget["cap"] == 2 and budget["pages"] == 2, budget


def test_the_page_numbers_run_without_a_gap_when_a_form_takes_a_page() -> None:
    """`PagePlan`'s one rule: a page inserted for a form renumbers every page after it."""
    paper = _paper(videos(9), desks=(FORM_DESK,))
    numbers = [page.n for page in paper.pages]
    assert numbers == list(range(1, len(numbers) + 1)), numbers


def test_a_form_with_no_page_left_in_the_budget_states_it() -> None:
    """A desk whose budget is one page and that states two forms says which form it could not
    place: no page is drawn over, and no page is invented above the cap."""
    tight = {**FORM_DESK, "page_cap": 1}
    paper = _paper(videos(9), desks=(tight,))
    assert not _wall_pages(paper), "the wall printed although the desk's budget is one page"
    assert "desk.form_unplaced" in _codes(paper), _codes(paper)
    params = _params(paper, "desk.form_unplaced")[-1]
    assert params["form"] == "wall" and params["budget"] == 1, params


def test_a_form_page_prints_on_its_desk_s_ground() -> None:
    """The ground: a page a form draws takes its desk's Look, so the wall is not cream."""
    paper = _paper(videos(9), desks=(FORM_DESK,))
    wall = _wall_pages(paper)[0]
    assert wall.stock, "the wall page does not state its stock ground"
    assert wall.palette is not None, "the wall page states no palette"
    assert wall.palette.stock and wall.palette.stock != paper.palette.stock, (
        "the wall page's ground is the paper's own, not the desk's Look"
    )


# --------------------------------------------------------------------------- the wall


def test_no_screen_prints_below_its_floor() -> None:
    """Every screen is at least the spec's floor wide, and the ones under it are stated."""
    style = walled_style(FORM_DESK)
    floor = style.desk_row("clips").wall.floor_px["a4"]  # type: ignore[union-attr]
    paper = _paper(videos(9), desks=(FORM_DESK,))
    for page in _wall_pages(paper):
        # The strip under the wall is not a screen: its frames print at the strip's own height.
        screens = [one for one in _screens(page) if not _stripped(one)]
        narrow = [one for one in screens if one.w_px < floor]
        assert narrow == [], f"page {page.n} prints {len(narrow)} screens under {floor} px"
    assert "wall.below_floor" in _codes(paper) or "wall.band" in _codes(paper), _codes(paper)


def test_the_feature_s_screen_prints_once() -> None:
    """The feature's own item never prints again on the wall (ADR-0117 `item_twice`)."""
    paper = _paper(videos(9), desks=(FORM_DESK,))
    chosen = str(_params(paper, "feature.chosen")[-1]["item"])
    on_wall = [one.item_id for page in _wall_pages(paper) for one in _screens(page) if one.item_id]
    assert chosen not in on_wall, "the feature's screen prints again on the wall"


def test_no_screen_draws_above_its_own_pixels() -> None:
    """A screen never upscales its still: every wall picture draws at 1.0x or less."""
    paper = _paper(videos(9), desks=(FORM_DESK,))
    scales = [
        one.picture_scale
        for page in _wall_pages(paper)
        for one in _screens(page)
        if one.picture_scale is not None
    ]
    assert scales, "the wall printed no measured screen"
    over = [one.factor for one in scales if one.factor and one.factor > 1.0]
    assert over == [], f"a screen printed at {over}x its still's own pixels"


def test_a_screen_whose_words_matter_keeps_the_picture_whole() -> None:
    """A still with burned-in lettering prints whole inside its screen, never cut by the crop."""
    items = [
        one.model_copy(update={"picture": _lettered_still()}) if index == 3 else one
        for index, one in enumerate(videos(7))
    ]
    paper = _paper(items, desks=(FORM_DESK,))
    pictures = [one for page in _wall_pages(paper) for one in _screens(page)]
    lettered = [one for one in pictures if one.src and "lettered" in one.src]
    assert lettered, "the lettered still never reached a screen"
    one = lettered[0]
    native = 320 / 180
    assert abs(one.w_px / max(1, one.h_px) - native) < 0.12, (
        f"the lettered still printed {one.w_px}x{one.h_px}, not its own {native:.2f}:1 shape"
    )


def test_a_screen_s_title_never_crosses_its_timecode() -> None:
    """The collision falsifier: a screen's lower-third never overlaps its timecode."""
    paper = _paper(videos(9), desks=(FORM_DESK,))
    for page in _wall_pages(paper):
        by_item: dict[str, list[Primitive]] = {}
        for one in page.primitives:
            if one.item_id and str(one.group_id or "").startswith("wall:"):
                by_item.setdefault(one.item_id, []).append(one)
        for item_id, parts in by_item.items():
            texts = [one for one in parts if one.type == "text"]
            if len(texts) < 2:
                continue
            for first in texts:
                for second in texts:
                    if first is second:
                        continue
                    assert not _intersects(first, second), (
                        f"screen {item_id} prints its words over each other: "
                        f"{first.lines and first.lines[0].text!r} and "
                        f"{second.lines and second.lines[0].text!r}"
                    )


def _intersects(first: Primitive, second: Primitive) -> bool:
    return (
        first.x_px < second.x_px + second.w_px
        and second.x_px < first.x_px + first.w_px
        and first.y_px < second.y_px + second.h_px
        and second.y_px < first.y_px + first.h_px
    )


def _lettered_still():
    """A 320x180 still whose words run across its lower third: a crop cannot keep them."""
    from app.curated.contracts.blocks import Picture
    from app.curated.contracts.picture_facts import PictureCapacity, facts_for

    url = "https://i.ytimg.com/vi/lettered/mqdefault.jpg"
    return Picture.model_validate(
        {
            "kind": "video still",
            "url": url,
            "facts": facts_for(
                url=url,
                capacity=PictureCapacity(px_w=320, px_h=180, baked_text=((0.0, 0.62, 1.0, 0.38),)),
            ).model_dump(),
        }
    )


# --------------------------------------------------------------------------- the two knobs


def test_the_page_cap_is_a_knob() -> None:
    """Change one data row (`page_cap` 1 → 2) and the wall moves to a page of its own."""
    one_page = _paper(videos(9), desks=({**FORM_DESK, "page_cap": 1},))
    two_pages = _paper(videos(9), desks=(FORM_DESK,))
    assert not _wall_pages(one_page), "the wall printed on a one-page budget"
    assert "desk.form_unplaced" in _codes(one_page), _codes(one_page)
    wall = _wall_pages(two_pages)
    assert wall, "the wall did not print on a two-page budget"
    assert wall[0].n not in {page.n for page in _feature_pages(two_pages)}, (
        "the wall shares the feature's page on a two-page budget"
    )
    assert wall[0].n == _feature_pages(two_pages)[0].n + 1, (
        "the wall does not stand immediately after its desk's feature page"
    )


def test_a_form_takes_the_page_the_budget_pays_for() -> None:
    """A desk the pour gave one page and that states two forms gains the second page.

    The insert is the risky step: a page added after the pour must renumber every page after it
    (or `PagePlan`'s 1..N rule breaks and the reader draws one page fewer). This is the cheap,
    permanent guard on that step, where a corpus would only show it.
    """
    style = walled_style(FORM_DESK)
    items = videos(9)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    facts_by_id = {one.item_id: one for one in items}
    base = compose_plans(style=style, editorial=plan, facts=facts_by_id).lead_frame
    frame = next(one for one in style.frames if one.frame_id == "a4")
    one_page = Page(
        n=1, role="body", section="clips", desk="clips", stock=False, slack_px=0, primitives=[]
    )
    drawn = with_continuation(
        base.model_copy(update={"pages": [one_page]}), plan, facts_by_id, style, frame
    )
    assert [page.n for page in drawn.pages] == [1, 2], [page.n for page in drawn.pages]
    assert any(text.startswith("feature:") for text in _groups(drawn.pages[0]))
    assert any(text.startswith("wall:") for text in _groups(drawn.pages[1]))


def test_the_envelope_margin_is_a_knob() -> None:
    """Change one data row (`envelope_margin`) and the same screens are assigned differently."""
    row = {**FORM_DESK, "page_cap": 2}
    tight = {**row, "wall": {**row["wall"], "envelope_margin": 0.0}}
    loose = {**row, "wall": {**row["wall"], "envelope_margin": 0.4}}

    def boxes(desk: dict) -> list[tuple[int, int, int, int]]:
        paper = _paper(_focused(9), desks=(desk,))
        pages = _wall_pages(paper)
        # The screen's own place in the wall, without the still's crop: the picture box *is*
        # the cell when nothing shrinks it, so its corner and size state the assignment.
        return [(one.x_px, one.y_px, one.w_px, one.h_px) for one in _screens(pages[0])]

    assert boxes(tight) != boxes(loose), (
        "the envelope margin moved no screen: the knob is not read from the row"
    )


def _focused(count: int):
    """The same videos, each still's subject stated off centre: the margin then changes its box."""
    from tests.curated_editor_fixtures import legacy_picture
    from tests.wall_fixtures import STILL

    items = videos(count)
    return [
        one.model_copy(update={"picture": legacy_picture(**STILL, focus_x=0.2, focus_y=0.5)})
        for one in items
    ]


# --------------------------------------------------------------------------- the second consumer


def test_a_second_desk_states_a_wall_of_its_own_with_pages() -> None:
    """A board of pictures sized by the copy's own length, over two pages, data only."""
    items = videos(
        10, desk_claim="article", words=[100, 200, 300, 400, 500, 600, 700, 800, 900, 1000]
    )
    paper = _paper(items, desks=(MOODBOARD_DESK,), source="moodboard")
    pages = _wall_pages(paper)
    assert len(pages) == 2, f"the board states two wall pages and printed {len(pages)}"
    assert "desk.page_budget" in _codes(paper), _codes(paper)
    weights = {str(one.params.get("weight")) for one in paper.findings if one.code == "wall.band"}
    assert "facts.words" in weights, f"the board's wall is sized by {weights}, not its own fact"


# ------------------------------------------------------- a screen at the size it prints (G44/G46)
#
# The night's stills are stated at 320x180 (`mqdefault`) while the host publishes four forms up to
# 1280x720. The wall printed every screen at the 320 file's ceiling and the feature's card at 320 px
# on a 646 px measure: the pages never asked the ladder for the file their box needs. These are the
# falsifiers, on fixtures (the real nights are shot with `page_png`).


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


def _laddered(count: int, **kwargs: Any):
    """`count` videos whose still states the host's whole ladder, not one 320 px file."""
    from app.curated.contracts.picture_facts import PictureRendition
    from tests.curated_editor_fixtures import legacy_picture
    from tests.wall_fixtures import STILL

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


def _biggest(screens: list[Primitive]) -> Primitive:
    return max(screens, key=lambda one: one.w_px * one.h_px)


def test_a_screen_prints_from_the_rendition_its_box_needs() -> None:
    """The largest screen is drawn from a form bigger than the 320 px file the source names.

    `wall.pixel_cap` is the law that a screen draws no more than its own pixels; the file's own
    pixels are the *ladder's*, so the page asks for the form its box needs (`maxresdefault` here)
    and never prints the 320 px copy at twice its size.
    """
    paper = _paper(_laddered(9), desks=(FORM_DESK,))
    screens = _screens(_wall_pages(paper)[0])
    biggest = _biggest(screens)
    # The file the box asks for: no screen draws the 320 px copy at a box wider than 320, and
    # every screen that prints wider than the 320 file's own width reads a bigger form.
    assert biggest.src.endswith(("hqdefault.jpg", "sddefault.jpg", "maxresdefault.jpg")), (
        f"the biggest screen prints {biggest.src.rsplit('/', 1)[-1]}, not a larger form"
    )
    for one in screens:
        assert one.picture_scale is not None and one.picture_scale.native_px is not None
        assert one.picture_scale.native_px[0] >= min(one.w_px, 480), (
            f"a {one.w_px} px screen prints {one.picture_scale.native_px[0]} px of file"
        )
    assert biggest.picture_scale is not None
    assert biggest.picture_scale.factor is not None and biggest.picture_scale.factor <= 1.0, (
        f"the biggest screen claims a {biggest.picture_scale.factor}x upscale"
    )


def test_the_wall_prints_one_dominant_and_fills_its_measure() -> None:
    """One screen earns the eye first, and the sheet leaves no hole above or below it.

    The sheet sizes every screen from its own picture's ceiling; with the ladder read, a screen
    may justify to the full measure, so the heaviest one dominates the page and the sheet fills
    the room it was given (`wall.air` is the state the page must not need).
    """
    style = walled_style(FORM_DESK)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    content_h = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    items = _laddered(11, minutes=[61, 45, 29, 28, 14, 12, 12, 2, 2, 1, 1])
    paper = _paper(items, desks=(FORM_DESK,))
    page = _wall_pages(paper)[0]
    screens = _screens(page)
    biggest = _biggest(screens)
    assert biggest.h_px >= content_h * 0.28, (
        f"the tallest screen is {biggest.h_px} px of a {content_h} px measure: no screen "
        "dominates the wall"
    )
    heights = sorted(one.h_px for one in screens)
    assert biggest.h_px >= 1.8 * heights[len(heights) // 2], (
        f"the tallest screen is {biggest.h_px} px against a median of {heights[len(heights) // 2]}"
    )
    assert "wall.air" not in _codes(paper), (
        f"the wall left its page part empty: {_params(paper, 'wall.air')}"
    )


def test_the_feature_s_still_prints_at_the_rendition_its_card_needs() -> None:
    """The feature's still is asked at the size its card prints, never at the 320 px file."""
    paper = _paper(_laddered(6), desks=(FORM_DESK,))
    card = _params(paper, "feature.card_fit")[-1]
    assert card["px"] > 320, f"the feature's still prints {card['px']} px: the card never asked"
    assert card["rendition"] > 320, (
        f"the card states rendition {card['rendition']} px: the ladder was not asked"
    )
    still = next(
        one
        for one in _feature_pages(paper)[0].primitives
        if one.type == "picture" and str(one.group_id or "").startswith("feature:")
    )
    assert still.src.endswith(("hqdefault.jpg", "sddefault.jpg", "maxresdefault.jpg")), (
        f"the feature prints {still.src.rsplit('/', 1)[-1]}"
    )


def test_a_running_time_prints_as_the_source_stated_it() -> None:
    """A stated second prints `36:46`, once: the page's clock is the one word every page reads.

    The feature page and the wall each kept their own `_clock`, which prints minutes as `37:00` —
    a second the source never stated. The film vocabulary's own word prints a stated second and a
    minutes-only source as `37 min`, and both pages read it.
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
        for one in _feature_pages(paper)[0].primitives
        if one.type == "text"
        for line in one.lines
    )
    assert "36:46" in said, f"the feature's on-screen display prints {said!r}, not the stated 36:46"
    wall = " ".join(
        line.text
        for one in _wall_pages(paper)[0].primitives
        if one.type == "text"
        for line in one.lines
    )
    assert "11:44" in wall and "12:00" not in wall, (
        f"the wall's corner timecodes print {wall!r}: they do not read the one word a stated "
        "running time prints"
    )
