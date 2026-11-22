"""The page compositor: a page ends full, and every item prints on exactly one page (§15).

The owner's rules the compositor answers: a page is full to its foot within three body lines
(rule 13), the cells of one band share one foot (rule 14a), a title is never cut and a
standfirst never ends in an ellipsis (rules 9 and 10), and every item prints once.

The test reads the page the way the pour does: one `Item` per page, its parts at page-relative
offsets. `room_px` is the body box a page is composed in, so "full" is a number the test
states from the style, not from the compositor's own constant.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Feature
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.critic.fill import cell_holes
from app.curated.flow.block_layout import render
from app.curated.flow.blocks import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.compose_page import BAND_LINES, PageFiller
from app.curated.flow.desks import has_still
from app.curated.flow.notices import Notices
from app.curated.flow.paging import carries_a_dominant, sheet_carries_a_dominant
from app.curated.flow.pieces import item_words, src_key
from app.curated.flow.templates import TEMPLATES, Template, by_name
from app.curated.flow.write import item_primitives
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts, picture_of

STYLE = load_style()
CUTS = cuts_for(STYLE)
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")

#: The body box a page is composed in: the frame's content height, which is what the fill
#: judge calls the page's own height (`critic.geometry.page_content`).
ROOM_PX = FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px


def _pool(count: int) -> dict[str, ItemFacts]:
    """`count` items, every third with a landscape still, so a picture band can be filled.

    Each still is its own file: the paper draws one picture once (the owner's rule, 17
    November), so a pool of one repeated address is a pool of one picture.
    """
    out: dict[str, ItemFacts] = {}
    for index in range(count):
        item = facts(f"i{index}", minutes=4, words=120, picture=index % 3 == 0)
        if item.picture is not None:
            item = item.model_copy(
                update={
                    "picture": item.picture.model_copy(
                        update={"url": f"https://example.test/p{index}.jpg"}
                    )
                }
            )
        out[item.item_id] = item
    return out


def _filler(
    ids: list[str], template: str = "still_hero", pool: dict[str, ItemFacts] | None = None
) -> PageFiller:
    return PageFiller(
        style=STYLE,
        cuts=CUTS,
        facts=pool if pool is not None else _pool(len(ids)),
        ids=tuple(ids),
        template=by_name(template) or TEMPLATES[0],
        content_px=FRAME.content_px,
        column_px=FRAME.columns_px[0],
        gutter_px=FRAME.gutter_px,
        desk_id="watching",
        line_px=FRAME.line_px,
        band_gap_px=STYLE.tokens.spacing_px[1],
    )


def _template(name: str) -> Template:
    """The template a test names; the style states every name a test asks for."""
    found = by_name(name)
    assert found is not None, f"the style states no template named {name}"
    return found


def _printed(item) -> list:
    """The primitives a page item prints, which is what the pour keeps of a closed page."""
    primitives, _ = item_primitives(
        item, FRAME.margin_left_px, FRAME.margin_top_px, FRAME.content_px
    )
    return primitives


def _depth(item) -> int:
    """How deep a page item's parts reach: the foot the fill judge reads."""
    return max((part.y_px + part.height_px for part in item.parts), default=0)


def _top_items(item) -> list[str]:
    """The items standing at the top of a page, in the order they print.

    One item across the top is an *opening* band (the template's dominant); two items beside
    each other are a *row* of the stride. This is what tells the two apart from geometry.
    """
    tops: dict[str, int] = {}
    for part in item.parts:
        if part.item_id:
            tops[part.item_id] = min(tops.get(part.item_id, part.y_px), part.y_px)
    if not tops:
        return []
    first = min(tops.values())
    return [item_id for item_id, top in tops.items() if top == first]


def test_a_composed_page_fills_the_body_box_and_prints_each_item_once() -> None:
    ids = [f"i{index}" for index in range(12)]
    filler = _filler(ids)
    pages = []
    while not filler.done:
        page = filler.next(ROOM_PX)
        assert page is not None, "a filler with items left must compose a page"
        pages.append(page)
    # Every item printed on exactly one page, and none dropped: a cell's parts print one item,
    # so the page a part names is what counts, not how many parts the cell took.
    printed: dict[str, set[int]] = {}
    for number, page in enumerate(pages):
        for part in page.parts:
            if part.item_id:
                printed.setdefault(part.item_id, set()).add(number)
    assert sorted(printed) == sorted(ids), "every item prints"
    assert all(len(where) == 1 for where in printed.values()), "no item prints twice"
    # Every page but the last is full: the foot is within the band's own air of the box.
    allowed = BAND_LINES * FRAME.line_px
    for page in pages[:-1]:
        assert ROOM_PX - _depth(page) <= allowed, (
            f"a page fell {ROOM_PX - _depth(page)} px short of the foot"
        )
        assert _depth(page) <= ROOM_PX, "a page prints past its body box"


def test_a_department_opens_light_when_its_sheet_already_carries_the_dominant() -> None:
    heavy = _printed(_filler([f"i{index}" for index in range(6)]).next(ROOM_PX))
    light = _filler([f"i{index}" for index in range(6)])
    light.light = True
    rowed = _printed(light.next(ROOM_PX))
    body_px = FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px
    at_top = FRAME.margin_top_px

    def sheet(facing: list, *, y: int = at_top) -> object:
        return SimpleNamespace(
            page=SimpleNamespace(primitives=[], y=y),
            pages=[SimpleNamespace(primitives=facing)],
            frame=FRAME,
            top=at_top,
        )

    # §15 rule 3: the page a still-across-the-measure faces opens light, so the spread keeps
    # one dominant. A page that faces a page of rows keeps its opening band.
    assert sheet_carries_a_dominant(sheet(heavy), body_px)
    assert not sheet_carries_a_dominant(sheet(rowed), body_px)
    # The first page of the paper faces nothing at all.
    first = SimpleNamespace(
        page=SimpleNamespace(primitives=[], y=at_top), pages=[], frame=FRAME, top=at_top
    )
    assert not sheet_carries_a_dominant(first, body_px)


def test_a_page_that_faces_a_dominant_opens_light() -> None:
    ids = [f"i{index}" for index in range(6)]
    filler = _filler(ids)
    # The facing page carries the spread's dominant, so this page opens on a row, not on a
    # second still across the measure (two masses of one weight is no dominant at all).
    filler.light = True
    page = filler.next(ROOM_PX)
    assert page is not None
    top = _top_items(page)
    assert len(top) == 2, f"a light page opens on a row of cells, not on one band: {top}"
    widest = max(part.w_px for part in page.parts if part.item_id)
    assert widest < FRAME.content_px, "a light page prints no cell across the measure"


def test_a_still_across_the_measure_is_the_spread_s_dominant() -> None:
    page = _filler([f"i{index}" for index in range(6)]).next(ROOM_PX)
    assert page is not None
    body_px = FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px
    assert carries_a_dominant(_printed(page), FRAME.content_px, body_px), (
        "the opening band is a still across the measure and is the spread's dominant"
    )
    # A page of rows and one-column tiles carries no such mass, however full it is.
    light = _filler([f"i{index}" for index in range(6)])
    light.light = True
    rowed = light.next(ROOM_PX)
    assert rowed is not None
    assert not carries_a_dominant(_printed(rowed), FRAME.content_px, body_px)


def test_no_page_draws_one_picture_file_twice() -> None:
    # The owner's finding of 17 November: the lead's opener printed its still, and the page
    # after it printed the same file again in the column. A picture appears once an edition.
    pool = _pool(9)
    twice = pool["i0"].picture
    assert twice is not None and twice.url is not None
    pool["i1"] = pool["i1"].model_copy(
        update={"picture": twice.model_copy(update={"url": twice.url + "?w=640"})}
    )
    filler = _filler(list(pool), pool=pool)
    drawn: list[str] = []
    while not filler.done:
        page = filler.next(ROOM_PX)
        assert page is not None
        drawn.extend(part.src or "" for part in page.parts if part.type == "picture")
    keys = [src_key(one) for one in drawn if one]
    assert len(keys) == len(set(keys)), f"one picture file drawn twice: {keys}"


def test_a_picture_with_no_file_draws_no_plate() -> None:
    # DK0402's consumer request (17 November): the fixture covers carry a picture that states
    # a label and a colour and no file. A plate drawn for it is a frame the browser never
    # fills, and a box drawn empty is a defect (the owner's rule).
    item = facts("i0", picture=True)
    assert item.picture is not None
    for url in (None, "", "   "):
        blank = item.picture.model_copy(update={"url": url, "missing": False})
        parts = render(
            STYLE,
            "watch-thumb",
            BlockContext(values=item_words(STYLE, item), item=item, picture=blank),
            FRAME.columns_px[0],
            CUTS,
        )
        drawn = [one for one in parts if one.type == "picture"]
        assert not drawn, f"a picture with url {url!r} drew a plate: {drawn}"


def test_a_writers_headshot_is_not_a_cell_s_still() -> None:
    # The live day's page 11 (shot r3-5): a portrait of the writer above a story about a robot
    # dog, because the item's picture is an `author_profile_images` file with no alt to say so.
    # A headshot is not the story's picture (the owner's taste rule, 16 November).
    pool = _pool(6)
    pool["i0"] = pool["i0"].model_copy(
        update={
            "picture": picture_of(pool["i0"]).model_copy(
                update={
                    "url": "https://cdn.test/chorus/author_profile_images/195810/X.0.jpg",
                    "label": None,
                }
            )
        }
    )
    assert not has_still(pool["i0"]), "a writer's headshot is not a still a page may draw"
    filler = _filler(list(pool), pool=pool)
    while not filler.done:
        page = filler.next(ROOM_PX)
        assert page is not None
        drawn = [part.src for part in page.parts if part.type == "picture" and part.item_id == "i0"]
        assert not drawn, f"a headshot drew a plate: {drawn}"


def test_the_cells_of_a_band_share_one_foot() -> None:
    """§15 rule 14a, where the plan states it: a band's foot rules stand on one line.

    A spine's cell is a column and may stack rows (`flow.spine`), so two items that enter a
    band together are not two cells and their boxes may end apart — the run of items is the
    cell. The foot the reader checks is the band's own, so the assertion reads each band's
    measure: every rule it stands on bottoms on the line the band returned, one per column.
    """
    filler = _filler([f"i{index}" for index in range(6)])
    template = _template("still_hero")
    measured_any = False
    for band in (*template.opening, *template.stride):
        measured = filler._measure(band, ())
        if measured is None:
            continue
        measured_any = True
        feet = [
            (part.x_px, part.y_px)
            for part in measured.parts
            if part.type == "rule" and part.y_px + part.height_px == measured.height_px
        ]
        assert feet, "a band draws the rules it stands on"
        assert len({y for _, y in feet}) == 1, f"the band's cells end apart: {feet}"
        assert len({x for x, _ in feet}) == len(feet), "one foot rule per column"
    assert measured_any, "the day's material fills at least one band of the template"


def test_a_short_column_closes_on_a_closing_row_instead_of_air() -> None:
    """The gap between the hole allowance (48 px) and a brief row's floor (57 px) is printed.

    The r10 bar's two cell holes (live a4 p9, heavy a4 p13) stood exactly there: the spine
    broke at its own box budget while the reader counted the air above the foot rule, and no
    line count of the column's own block could stand in the room left. The closing row — a
    title and a meta one size smaller, on the same rule — is the block that stands there, so
    the short column closes on words the reader reads, not on air the critic counts.
    """
    filler = _filler([f"i{index}" for index in range(6)])
    page_item = filler.next(ROOM_PX)
    assert page_item is not None
    # The page prints the closing row's own faces nowhere else, so the cut the plan states
    # is the witness that a column reached for it.
    faces = {
        (part.cut, part.size_px, part.line_px)
        for part in page_item.parts
        if part.type == "text"
    }
    assert ("newsreader-400-opsz16", 13, 16) in faces, "no closing row on the page"
    # And what the reader is left with is no hole: read as the critic reads a cell, every
    # item the page printed stands within the allowance of its own foot rule.
    primitives, _ = item_primitives(
        page_item, FRAME.margin_left_px, FRAME.margin_top_px, FRAME.content_px
    )
    holes = cell_holes([Page(n=1, role="body", slack_px=0, primitives=primitives)])
    assert not holes, f"a cell holds more than the allowed air: {holes}"


def test_a_day_of_text_opens_on_a_display_band() -> None:
    """§15 rule 3: a department with no still opens on one piece of text across the measure.

    Two brief rows beside each other are two masses of one weight, so a text-only page has no
    dominant at all (`rhythm.dominance` measured it on days-heavy p3). The DISPLAY band family
    gives the artist's fill somewhere to happen: `display-piece` sets a lead title and the
    item's own deck as a display statement, and a department asks for it only when its material
    states that prose.
    """
    prose = "One whole sentence. And a second one."
    pool = {
        one.item_id: one.model_copy(update={"deck": prose})
        for one in (facts(f"t{index}", minutes=4, words=120) for index in range(6))
    }
    ids = list(pool)
    filler = _filler(ids, template="still_hero", pool=pool)
    # A still-less day cannot open on a still, and a day with prose can open on a display piece.
    assert filler.opening_px(_template("still_hero")) == 0, "no still to open on"
    assert filler.opening_px(_template("display_page")) > 0, "the deck is a piece"
    display = _filler(ids, template="display_page", pool=pool)
    page = display.next(ROOM_PX)
    assert page is not None
    assert len(_top_items(page)) == 1, "a display page opens on one band, not a row of two"
    assert _depth(page) > ROOM_PX // 4, "a display band is a mass, not a brief row"


def test_a_display_band_asks_for_the_prose_it_prints() -> None:
    """The pick rule: a display band never invents the standfirst it sets (§15 rule 10).

    `display-piece` prints the item's own deck as a statement, and `display-tracklist` prints
    the album's own tracks: a one-clause summary is a brief, and an item with no tracks fills
    nothing, so neither opens the band.
    """
    bare = {one.item_id: one for one in (facts(f"t{index}", words=120) for index in range(4))}
    ids = list(bare)
    assert _filler(ids, pool=bare).opening_px(_template("display_page")) == 0, (
        "an item with no deck states no piece"
    )
    clause = {
        "t0": bare["t0"].model_copy(update={"deck": "One clause only"}),
        **{one: bare[one] for one in ids[1:]},
    }
    assert _filler(ids, pool=clause).opening_px(_template("display_page")) == 0, (
        "a one-clause deck is a brief"
    )
    album = {
        "t0": facts("t0", kind="album").model_copy(update={"tracks": ["One", "Two"]}),
        **{one: bare[one] for one in ids[1:]},
    }
    assert _filler(ids, pool=album).opening_px(_template("tracklist_page")) > 0, (
        "an album's own tracks are the band's art"
    )
    assert _filler(ids, pool=bare).opening_px(_template("tracklist_page")) == 0, (
        "an item with no tracks fills nothing"
    )


def _notice_pictures(drawn: set[str], item) -> list[str]:
    """The stills a notice head prints, with `drawn` as the edition's picture registry."""
    feature = Feature(
        item_id=item.item_id,
        mode="notice",
        weight=1,
        reasons=[Reason(kind="signal", code="signal.selected", params={})],
    )
    notices = Notices(
        style=STYLE,
        cuts=CUTS,
        frame_width=FRAME.content_px,
        column_width=FRAME.columns_px[0],
        gutter_px=FRAME.gutter_px,
        scale=0.0,
        pairing=lambda one: [],
        drawn=drawn,
    )
    sections = [*notices.add(feature, item, []), *notices.flush()]
    return [
        part.src for one in sections for part in one.head if part.type == "picture" and part.src
    ]


def test_a_notice_never_draws_a_still_the_edition_already_printed() -> None:
    """§15 rule 8 (the owner's rule, 17 November): one picture file an edition, notices too.

    A notice head prints its still beside its words. When a page already draws that file, the
    notice prints its words alone: the block is told there is no picture, so it lays out as the
    notice without one (`blocks._context_picture`) rather than leaving a frame nothing fills.
    """
    item = facts("n0", kind="video", picture=True)
    picture = item.picture
    assert picture is not None and picture.url
    key = src_key(picture.url)
    assert _notice_pictures(set(), item), "a notice prints its own still when nothing has it"
    assert not _notice_pictures({key}, item), "a notice printed a file the paper already draws"
    # The still a notice does print joins the registry, so the next notice cannot repeat it.
    drawn: set[str] = set()
    _notice_pictures(drawn, item)
    assert key in drawn, "the notice did not note the still it drew"


def test_no_title_is_cut_and_no_standfirst_ends_in_an_ellipsis() -> None:
    pool = _pool(9)
    long_title = "A headline with enough words that no column of the frame holds it on four lines"
    pool["i1"] = pool["i1"].model_copy(update={"title": long_title})
    filler = _filler(list(pool), pool=pool)
    printed: list[str] = []
    while not filler.done:
        page = filler.next(ROOM_PX)
        assert page is not None
        for part in page.parts:
            if part.type not in ("text", "rows"):
                continue
            text = " ".join(line.text for line in part.lines)
            printed.append(text)
    words = " ".join(printed)
    assert long_title in words, "a long title prints whole, never cut to its box"
    for part_text in printed:
        assert not part_text.rstrip().endswith("…"), part_text


def test_a_type_role_the_reader_has_no_row_for_prints_in_ink_not_gold() -> None:
    """A new type role must never print as gold furniture (DK0392's finding, class 12).

    `blocks.ROLE_BY_TYPE` maps a style's type role to the reader's role, and a role it does not
    know used to print as `label`, whose tone is the accent: a headline became gold furniture
    the day a style named a role the table had not learned. The fallback is ink, because the
    words a block sets are read. A label that *should* be gold states its role in the table.
    """
    from app.curated.contracts.style import Block, Glue, Primitive

    words = Primitive(
        type="text",
        style="a-role-the-table-does-not-know",
        text="The council approved the budget",
        glue=Glue(min_px=0, ideal_px=0, max_px=0),
    )
    style = STYLE.model_copy(
        update={
            "types": {
                **STYLE.types,
                "a-role-the-table-does-not-know": STYLE.types["body"],
            },
            "blocks": {**STYLE.blocks, "test-unknown-role": Block(needs=[], primitives=[words])},
        }
    )
    parts = render(
        style,
        "test-unknown-role",
        BlockContext(values={}, item=None, open=False, scale=0.0),
        FRAME.content_px,
        CUTS,
    )
    assert parts, "the block printed nothing"
    assert [part.role for part in parts] == ["body"], "an unknown role is read, not furniture"
    assert [part.tone for part in parts] == ["ink"], "an unknown role must never draw the accent"


def test_a_notice_never_draws_a_picture_that_will_paint_nothing() -> None:
    """The picture-desk refusal reaches a notice (DK0402's consumer request, class 1).

    `desks.has_still` is the one rule a page asks before it draws a still: an address, not
    missing, not a beacon, not a flat file, not a headshot. A notice that reads only
    `item.picture is not None` draws a frame the file never fills — Terra's r5 shoot found
    those frames empty beside Apple TV and the Tesla lead. The answer must be authoritative
    (`stated`), or `blocks._context_picture` falls back to the item's own picture.
    """
    live = facts("n1", kind="video", picture=True)
    assert live.picture is not None
    # A stated address that is a 1x1 counter: the file loads and paints nothing.
    beacon = live.model_copy(
        update={"picture": live.picture.model_copy(update={"url": "https://t.test/1x1.gif"})}
    )
    assert not _notice_pictures(set(), beacon), "a notice drew a beacon as a still"
    # A file measured as one tone: it paints, but not as a picture a reader sees.
    void = live.model_copy(
        update={"picture": live.picture.model_copy(update={"contrast": 0.05, "url": ""})}
    )
    assert not _notice_pictures(set(), void), "a notice drew a void still"
    # The control: the same notice with a real still still prints one.
    assert _notice_pictures(set(), live), "the refusal took a real still with it"


def test_the_opener_never_draws_a_second_picture_that_paints_nothing() -> None:
    """The same rule on the lead's opener: the body's image is asked, not just counted.

    `book._opener_picture` takes the lead's *second* picture, because the cover shows the
    first. It asked only whether a second picture existed, so a beacon or a void body image
    printed an empty frame beside the lead's text.
    """
    from app.curated.contracts.facts import BodyBlock
    from app.curated.flow.book import _opener_picture

    item = facts("l0", picture=True)
    assert item.picture is not None
    first = item.picture.model_copy(update={"url": "https://t.test/first.jpg"})
    dead = item.picture.model_copy(update={"url": "https://t.test/1x1.gif"})
    real = item.picture.model_copy(update={"url": "https://t.test/body.jpg"})
    # `_opener_picture` reads one field of the plan, so the test states the field it reads:
    # the cast says the fake stands in for the rest of the plan it never touches.
    plan = cast(EditorialPlan, SimpleNamespace(lead=item.item_id))

    def _with_body(picture):
        """The item, its own still first, and one body image after it (`pieces.pictures_of`)."""
        block = BodyBlock(kind="image", picture=picture)
        return item.model_copy(update={"picture": first, "body": [block]})

    assert _opener_picture(plan, {item.item_id: _with_body(dead)})[0] is None, (
        "the opener drew a body picture that paints nothing"
    )
    assert _opener_picture(plan, {item.item_id: _with_body(real)})[0] == real, (
        "the opener refused a body picture that paints"
    )
