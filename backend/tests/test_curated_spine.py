"""The page as one composition: a spine's two columns stand on one datum, never a checkerboard.

The owner's r10 goal beyond the goal: every multi-item page is one intentional composition, and
no reader's eye hops a checkerboard or falls into a band's internal hole. These tests hold the
mechanisms that answer it:

1. **The law of modular purity.** A multi-cell band pairs one kind of block with itself; kinds
   mix between regions across the horizon datum, never inside a region by zig-zagging. The old
   `still_hero` stride printed (tile, brief) then (brief, tile): the eye hopped the gutter at
   every band. This walks `TEMPLATE_ORDER`'s templates and every band each one opens.
2. **The spine fills its columns to one foot.** One tile in the left column faces two or three
   briefs in the right, not one brief and a band-sized hole. The measure is the band's own: the
   tallest column's content bottom minus the shortest column's, which is the air a foot rule
   used to hide.
3. **The phone linearizes it honestly.** A one-column frame has no gutter, so the spine prints
   the left stack, then the right, at the page measure: nothing is dropped and nothing oversets.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.flow.book import cuts_for
from app.curated.flow.compose_page import PageFiller
from app.curated.flow.crown import CrownedFiller
from app.curated.flow.page_templates import TEMPLATES, Band, Frame, Spine, Template, by_name
from app.curated.flow.spine import SPINE_HOLE_PX, Measured
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts
from tests.curated_picture_fixtures import recast

STYLE = load_style()
CUTS = cuts_for(STYLE)
A4 = next(one for one in STYLE.frames if one.frame_id == "a4")
PHONE = next(one for one in STYLE.frames if one.frame_id == "phone")
ROOM_PX = A4.height_px - A4.margin_top_px - A4.margin_bottom_px


def _pool(count: int, *, picture: bool = True) -> dict[str, ItemFacts]:
    """`count` items, every third with its own landscape still (one file drawn once)."""
    out: dict[str, ItemFacts] = {}
    for index in range(count):
        item = facts(f"i{index}", minutes=4, words=120, picture=picture and index % 3 == 0)
        if item.picture is not None:
            item = item.model_copy(
                update={"picture": recast(item.picture, url=f"https://example.test/p{index}.jpg")}
            )
        out[item.item_id] = item
    return out


def _template(name: str) -> Template:
    found = by_name(name)
    assert found is not None, f"the style states no template named {name}"
    return found


def _filler(
    ids: list[str],
    template: str,
    pool: dict[str, ItemFacts] | None = None,
    *,
    phone: bool = False,
    crown: dict[int, str] | None = None,
    page_number: int = 1,
) -> PageFiller:
    frame = PHONE if phone else A4
    base = PageFiller(
        style=STYLE,
        cuts=CUTS,
        facts=pool if pool is not None else _pool(len(ids)),
        ids=tuple(ids),
        template=_template(template),
        content_px=frame.content_px,
        column_px=frame.columns_px[0],
        gutter_px=frame.gutter_px,
        desk_id="watching",
        line_px=frame.line_px,
        band_gap_px=STYLE.tokens.spacing_px[1],
    )
    if crown is None:
        return base
    crowned = CrownedFiller.from_filler(base, crowns=crown)
    crowned.page_number = lambda: page_number
    return crowned


def _band_holes(filler: PageFiller, room_px: int = ROOM_PX) -> list[int]:
    """Every band the filler measures for its next page, as its columns' foot difference.

    The measure is the band's own: each `_measure` call returns the parts of one band at the
    band's local origin, so the cells' bottoms are comparable. A band's hole is the tallest
    column's content bottom minus the shortest column's. Reading the band (not the printed
    page) is what tells a spine's stacked briefs from one item: the band is the unit that has
    a shared bottom.
    """
    holes: list[int] = []
    original = filler._measure

    def measured(frame: Frame, seen: Sequence[str], *, falls_back: bool = True) -> Measured | None:
        found = original(frame, seen, falls_back=falls_back)
        if found is not None and len(found.cells) > 1:
            holes.append(max(found.cells) - min(found.cells))
        return found

    filler._measure = measured  # type: ignore[method-assign]
    try:
        filler.next(room_px)
    finally:
        filler._measure = original  # type: ignore[method-assign]
    return holes


def test_no_template_zig_zags_two_kinds_inside_one_band() -> None:
    """The Law of Modular Purity: a band's cells are one kind, and no stride flips them.

    The red case is the old `still_hero` stride: `Band((TILE, BRIEF))` then
    `Band((BRIEF, TILE))`. The eye reads the tile on the left, then the tile on the right, and
    the gutter becomes a checkerboard. Every band in every template is one kind now, and every
    spine states one kind per column.
    """
    from app.curated.flow.deskflow import TEMPLATE_ORDER

    named = {name for names in TEMPLATE_ORDER.values() for name in names}
    for template in TEMPLATES:
        for frame in (*template.opening, *template.stride):
            if isinstance(frame, Band):
                kinds = {zone.block for zone in frame.zones}
                assert len(kinds) == 1, (
                    f"{template.name} prints {sorted(kinds)} inside one band: "
                    "a band pairs one kind with itself"
                )
            else:
                for column in (frame.left, frame.right):
                    kinds = {zone.block for zone in column}
                    assert len(kinds) == 1, f"{template.name}'s spine column prints {sorted(kinds)}"
    # The walk covers every template a desk may choose, so a new name cannot skip the rule.
    assert named <= {template.name for template in TEMPLATES}


def test_the_spine_fills_its_short_column_to_one_foot() -> None:
    """The red-first hole measure: a spine band's cells end within `SPINE_HOLE_PX` of a line.

    The old (tile, brief) band's short cell was padded with air to the tall cell and a rule was
    drawn over the air; the hole was 105-344 px across the corpus. A spine fills the short
    column with its own kind until it reaches the datum.
    """
    holes = _band_holes(_filler([f"i{index}" for index in range(14)], "grid_of_stills"))
    assert holes, "a page of cells measures at least one band"
    for hole in holes:
        assert hole <= SPINE_HOLE_PX, f"a band leaves {hole} px of air"


def test_the_spine_prints_more_than_one_brief_beside_a_cell() -> None:
    """One tile faces a column of briefs, not one brief and a hole (the owner's own shape)."""
    filler = _filler([f"i{index}" for index in range(14)], "grid_of_stills")
    page = filler.next(ROOM_PX)
    assert page is not None
    first_band = [part for part in page.parts if part.item_id is not None and part.y_px < 260]
    pictures = [part for part in first_band if part.type == "picture"]
    assert len(pictures) == 1, "the band's left column is one still"
    brief_items = {
        part.item_id for part in first_band if part.x_px > A4.columns_px[0] and part.type != "rule"
    }
    assert len(brief_items) >= 2, "the right column prints several briefs beside the still"


def _column_bottoms(page) -> dict[int, int]:
    """The last ink in each column of a printed page, read the way the eye reads it.

    Rules are furniture, not ink: a foot rule drawn over air is the defect the r10 split
    found. A column with no ink at all is a quiet page's rest, not a hole.
    """
    bottoms: dict[int, int] = {}
    for part in page.parts:
        if part.item_id is None or part.type == "rule":
            continue
        columns = (
            (0, 1) if part.w_px >= A4.content_px else (0 if part.x_px < A4.columns_px[0] else 1,)
        )
        for column in columns:
            bottoms[column] = max(bottoms.get(column, 0), part.y_px + part.height_px)
    return bottoms


def test_a_two_column_page_never_leaves_one_column_short() -> None:
    """A page that opened on two columns ends on one datum; a solo band spans the measure.

    Red on the r10 tree: the News desk page (watching a4 p4) opened on two brief cells, then
    printed its last brief in the left column alone. Its right column's ink stopped 160 px
    above the left's while the eye read one page. A band's cells passed the rule because each
    band was measured apart, but the page's own columns did not share a foot. Blind F-004/F-008
    also showed a solo brief row left in one 306 px column: a one-cell brief band now spans the
    page measure, so both columns share the same foot rather than leaving half a page empty.
    """
    quiet = _filler(["i0"], "briefing_lead")
    quiet_page = quiet.next(ROOM_PX)
    assert quiet_page is not None
    solo = [part for part in quiet_page.parts if part.type == "text" and part.item_id == "i0"]
    assert solo and max(part.w_px for part in solo) == A4.content_px, (
        "a one-item page leaves half the measure empty beside its solo brief row"
    )
    quiet_bottoms = _column_bottoms(quiet_page)
    assert len(quiet_bottoms) == 2 and abs(quiet_bottoms[0] - quiet_bottoms[1]) <= SPINE_HOLE_PX

    ids = [f"i{index}" for index in range(5)]
    filler = _filler(ids, "briefing_lead")
    page = filler.next(ROOM_PX)
    assert page is not None
    bottoms = _column_bottoms(page)
    assert len(bottoms) == 2, "the page opened on two columns and must end on two"
    assert abs(bottoms[0] - bottoms[1]) <= SPINE_HOLE_PX, (
        f"one column's ink ends {abs(bottoms[0] - bottoms[1])} px from the other's: {bottoms}"
    )


def test_a_page_fills_to_its_datum_and_never_to_its_last_line() -> None:
    """The heft law: the page's datum is its foot less the breathing budget (capture 76ee20bd).

    Red at the banked revision, which had no datum at all: the compositor filled every page to
    `room_px`, so a page proved it was full by printing on its last line. The owner's ruling (19
    November) reads the other way - forcing density until the last line is overwhelming, and the
    reference is the approved mockup's composed air. The datum is now `room_px` less
    `BREATH_LINES`, and the page stops there.

    The budget is one line, and that is measured, not preferred: one line leaves the corpus
    unmoved (the closing row already lands within a line of the foot), while two lines reflow the
    heavy day and cost it a passing spread (0.7143 -> 0.5714, under the owner's 0.60 bar). The
    mechanism is what this holds; the number is the owner's (`evidence/r10-lane1/heft.txt`).
    """
    filler = _filler([f"i{index}" for index in range(14)], "grid_of_stills")
    page = filler.next(ROOM_PX)
    assert page is not None
    datum = filler.datum_px(ROOM_PX)
    assert datum == ROOM_PX - filler.breath_px, "the datum is the foot less the budget"
    bottom = max(part.y_px + part.height_px for part in page.parts)
    assert bottom <= datum + filler.band_px, (
        f"the page prints to {bottom} px, past its datum of {datum} px"
    )


def test_the_breathing_budget_never_reaches_a_defect() -> None:
    """The budget is air on purpose, not a hole: it stays inside the band's own allowance.

    A page that stops on its datum must still count as full (`critic.fill.FILL_SHARE` reads a
    column at 0.92 of the box as full, and `rhythm.underfill` fails a bottom band over
    `BAND_LINES`), so the budget is the smaller of the two. This is the one number that keeps
    the heft law and the no-hole law from disagreeing.
    """
    filler = _filler([f"i{index}" for index in range(4)], "grid_of_stills")
    assert 0 < filler.breath_px <= filler.band_px, (
        f"the budget ({filler.breath_px} px) must stand inside the band ({filler.band_px} px)"
    )


def test_the_phone_linearizes_the_spine() -> None:
    """A one-column frame prints the left stack, then the right, at the page measure.

    Nothing oversets: no part is wider than the phone's content width, and both columns print.
    It is a linearization, not a dropped column.
    """
    filler = _filler([f"i{index}" for index in range(14)], "grid_of_stills", phone=True)
    page = filler.next(PHONE.height_px - PHONE.margin_top_px - PHONE.margin_bottom_px)
    assert page is not None
    assert all(part.x_px + part.w_px <= PHONE.content_px + 1 for part in page.parts), (
        "a spine never oversets the one-column measure"
    )
    printed = {
        part.item_id for part in page.parts if part.item_id is not None and part.type != "rule"
    }
    assert len(printed) >= 2, "the linearized spine prints both columns' items"


def test_a_pictureless_page_opens_on_a_poster_of_source_words() -> None:
    """A page with no still opens on the source's own pull-quote at display scale (r10).

    The quote is the item's own body block, attribution and all: 100% source words, framed by
    rules (`quote-block`). A day whose lead states no quote falls back to its two-sentence deck
    (`display-piece`), and neither poster invents a line.
    """
    quote_item = facts("q0", minutes=6, words=120).model_copy(
        update={
            "body": [BodyBlock(kind="quote", text="The city is a body. We are its pulse.", by="A")]
        }
    )
    prose = {f"p{index}": facts(f"p{index}", minutes=4, words=120) for index in range(3)}
    pool = {"q0": quote_item, **prose}
    ids = list(pool)
    quoted = _filler(ids, "display_page", pool=pool)
    assert quoted.opening_px(_template("display_page")) > 0
    page = quoted.next(ROOM_PX)
    assert page is not None
    assert any(
        part.type == "text" and any("city is a body" in line.text for line in part.lines)
        for part in page.parts
    ), "the poster prints the source's own words"
    prose_pool = {
        one.item_id: one.model_copy(update={"deck": "One whole sentence. And a second one."})
        for one in prose.values()
    }
    deck = _filler(list(prose_pool), "display_page", pool=prose_pool).opening_px(
        _template("display_page")
    )
    assert deck > 0, "no quote, but a two-sentence deck is still a poster"


def test_an_unattributed_promo_quote_never_opens_a_poster() -> None:
    """issue-02: an unattributed quote is not a poster; the page prints its story row."""
    promo = facts("q0", minutes=6, words=120).model_copy(
        update={
            "title": "Zara Larsson on Sweden musical light and dark",
            "body": [BodyBlock(kind="quote", text="Listen anywhere you get podcasts")],
        }
    )
    pool = {"q0": promo, "p0": facts("p0", minutes=4, words=120)}
    filler = _filler(["q0", "p0"], "display_page", pool=pool)
    assert filler.opening_px(_template("display_page")) == 0, (
        "an unattributed promo quote is not the page's poster anchor"
    )
    page = filler.next(ROOM_PX)
    assert page is not None
    words = [
        " ".join(line.text for line in part.lines) for part in page.parts if part.type == "text"
    ]
    assert any("Zara Larsson" in text for text in words)
    assert not any("Listen anywhere you get podcasts" in text for text in words)


def test_the_crown_prints_the_lead_still_at_its_native_aspect() -> None:
    """The r9 p9 decapitation: the old `crown-cell` drew a 646 px still half-cropped.

    A portrait lead came out as a horizontal slit through the subject's head. The crown band is
    now a spine: the lead's asymmetric module at one column's measure, its still at the native
    aspect its file states, its headline, deck and byline beside it.
    """
    lead = facts("lead", minutes=8, words=200, picture=True)
    assert lead.picture is not None
    lead = lead.model_copy(
        update={
            "picture": recast(
                lead.picture,
                url="https://example.test/portrait.jpg",
                capacity=PictureCapacity(px_w=800, px_h=1200, aspect_label="2:3"),
            )
        }
    )
    pool = {"lead": lead, **_pool(6)}
    filler = _filler(list(pool), "still_hero", pool=pool, crown={1: "lead"})
    page = filler.next(ROOM_PX)
    assert page is not None
    picture = next(part for part in page.parts if part.type == "picture")
    assert abs(picture.height_px / picture.w_px - 1200 / 800) < 0.05, (
        f"the crowned still draws {picture.w_px}x{picture.height_px}: not its native aspect"
    )
    assert picture.w_px <= A4.columns_px[0] + 1, "the still stands at one column's measure"
    assert isinstance(filler, CrownedFiller)
    stated = filler.stated()
    assert stated[0]["page"] == 1
    assert stated[0]["desk"] == "watching"


def test_the_crown_band_is_a_spine_with_one_foot() -> None:
    """The crowned band's module and its brief column stand on one datum (no slit, no hole)."""
    pool = _pool(8)
    filler = _filler(list(pool), "grid_of_stills", pool=pool, crown={1: "i0"})
    holes = _band_holes(filler)
    assert holes, "the crown band measures two columns"
    assert holes[0] <= SPINE_HOLE_PX, f"the crowned band leaves {holes[0]} px of air"


def test_the_spine_band_is_a_spine_not_a_band() -> None:
    """The shape itself: a spine holds two zone stacks, and `zones` walks both columns."""
    template = _template("grid_of_stills")
    assert template.stride and isinstance(template.stride[0], Spine)
    spine = template.stride[0]
    assert spine.left and spine.right
    assert len(spine.zones) == len(spine.left) + len(spine.right)


def test_a_short_column_fill_never_prints_past_its_datum() -> None:
    """The fill is bounded: a brief row is cut to whole lines that stand inside the room."""
    filler = _filler([f"i{index}" for index in range(14)], "grid_of_stills")
    page = filler.next(ROOM_PX)
    assert page is not None
    bottom = max(part.y_px + part.height_px for part in page.parts)
    assert bottom <= ROOM_PX, "a filled spine never prints past the body box"


def test_the_corpus_pages_have_no_band_hole_over_the_limit() -> None:
    """Zero intra-band cell holes over `SPINE_HOLE_PX` across every captured desk day.

    The squint test: a band's cells fill to the shared bottom. The measure reads every band the
    compositor measures while it chooses and fills each page (a candidate band's cells are
    filled to its datum by the same code that prints it), grouped by the column each cell
    stands in.
    """
    from app.curated.critic.rhythm import score
    from app.curated.flow import compose
    from app.curated.probes.review import CORPUS, real_day_plans

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")
    holes: list[int] = []
    original = PageFiller._measure

    def measured(
        self: PageFiller, frame: Frame, seen: Sequence[str], *, falls_back: bool = True
    ) -> Measured | None:
        found = original(self, frame, seen, falls_back=falls_back)
        if found is not None and len(found.cells) > 1:
            holes.append(max(found.cells) - min(found.cells))
        return found

    PageFiller._measure = measured  # type: ignore[method-assign]
    try:
        for name, plan, pool in real_day_plans():
            if not name.endswith("desks"):
                continue
            compose(
                style=STYLE,
                plan=plan,
                facts={item.item_id: item for item in pool},
                cuts=CUTS,
                frame_id="a4",
                judge=score,
            )
    finally:
        PageFiller._measure = original  # type: ignore[method-assign]
    over = sorted({hole for hole in holes if hole > SPINE_HOLE_PX})
    assert not over, f"{len(over)} band sizes leave air over {SPINE_HOLE_PX} px: {over}"
