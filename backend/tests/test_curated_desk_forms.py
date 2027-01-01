"""A desk's stated forms take the pages its budget allows (D154, ADR-0121).

A desk row states its forms — a feature page, a wall of screens — and each form states the pages
it needs. The desk's `page_cap` is the budget every page the desk prints is counted against: the
same count `flow/reading_front.py` and `flow/compose_settle.py` read, so a designer tunes one
number and the paper's page count changes. These tests are the form's falsifiers:

- **the budget**: a form gets a page of its own, the numbers run 1..N, and `page_cap` moves the
  wall off the feature's page;
- **the ground**: a page a form draws prints on its desk's Look, never on the paper's cream;
- **the wall's own measurements**: floor, once, pixels, lettering, collision;
- **the two parameters** (`page_cap`, `envelope_margin`) and **the second consumer**: a board of
  pictures sized by the copy's own length, two pages of wall, one data row and no engine line
  naming it.

Every test is a fixture: a second, not a corpus. The real nights are shot with `page_png`.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.editor.edition_plan import make_plan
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


def _stated(paper: PagePlan) -> list:
    """Every reason the paper states: its own findings and the reasons its pages ride."""
    return [*paper.findings, *(one for page in paper.pages for one in page.reasons)]


def _codes(paper: PagePlan) -> list[str]:
    return [one.code for one in _stated(paper)]


def _params(paper: PagePlan, code: str) -> list[dict]:
    return [dict(one.params or {}) for one in _stated(paper) if one.code == code]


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


# --------------------------------------------------------------------------- the two parameters


def test_the_page_cap_is_a_parameter() -> None:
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


def test_the_envelope_margin_is_a_parameter() -> None:
    """Change one data row (`envelope_margin`) and the same screens are assigned differently."""
    row: dict[str, Any] = {**FORM_DESK, "page_cap": 2}
    tight = {**row, "wall": {**row["wall"], "envelope_margin": 0.0}}
    loose = {**row, "wall": {**row["wall"], "envelope_margin": 0.4}}

    def boxes(desk: dict) -> list[tuple[int, int, int, int]]:
        paper = _paper(_focused(9), desks=(desk,))
        pages = _wall_pages(paper)
        # The screen's own place in the wall, without the still's crop: the picture box *is*
        # the cell when nothing shrinks it, so its corner and size state the assignment.
        return [(one.x_px, one.y_px, one.w_px, one.h_px) for one in _screens(pages[0])]

    assert boxes(tight) != boxes(loose), (
        "the envelope margin moved no screen: the parameter is not read from the row"
    )


def _focused(count: int):
    """The same videos, each still's subject stated off centre: the margin then changes its box."""
    from tests.wall_fixtures import still

    items = videos(count)
    return [one.model_copy(update={"picture": still(focus=(0.2, 0.5))}) for one in items]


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
    weights = {str(one.params.get("weight")) for one in _stated(paper) if one.code == "wall.band"}
    assert "facts.words" in weights, f"the board's wall is sized by {weights}, not its own fact"


def test_no_picture_is_drawn_twice_across_a_desk_s_forms() -> None:
    """A desk's feature and wall forms share no picture content; the cover keeps its own lead."""
    from app.curated.contracts.picture_facts import src_key

    items = []
    for index, one in enumerate(videos(7)):
        assert one.picture is not None
        picture = one.picture.model_copy(
            update={"url": f"https://i.ytimg.com/vi/video{index}/maxresdefault.jpg"}
        )
        items.append(one.model_copy(update={"picture": picture}))
    paper = _paper(items, desks=(FORM_DESK,))
    srcs = [
        src_key(one.src)
        for page in paper.pages
        for one in page.primitives
        if one.type == "picture" and one.src and "youtube.com/vi/" in src_key(one.src)
    ]
    assert len(srcs) == len(set(srcs)), "one picture content drawn twice in one edition"
