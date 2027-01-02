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

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.editor.edition_plan import make_plan
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition
from tests.curated_picture_fixtures import stated_picture
from tests.wall_fixtures import FORM_DESK, MOODBOARD_DESK, still, videos, walled_style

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


def _paper(
    items,
    *,
    desks: tuple[dict, ...],
    source: str = "clips",
    frames: tuple[str, ...] = (),
) -> PagePlan:
    """One composed paper: the house style plus the fixture desk, its items routed to it."""
    style = walled_style(*desks)
    plan = make_plan(
        edition(*items, source_desks={"src1": source}), cut_rule=HOUSE_RULE, style=style
    )
    composed = compose_plans(
        style=style, editorial=plan, facts={one.item_id: one for one in items}, frames=frames
    )
    return composed.lead_frame


def _laddered(count: int, **kwargs: Any):
    """`count` videos whose still states the host's whole ladder, not one 320 px file."""
    from app.curated.contracts.picture_facts import PictureRendition

    forms = tuple(PictureRendition.model_validate(one) for one in LADDER_FORMS)
    out = []
    for one in videos(count, **kwargs):
        picture = still()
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
    assert biggest.src is not None, "a screen states the file it prints"
    assert biggest.src.endswith(("hqdefault.jpg", "sddefault.jpg", "maxresdefault.jpg")), (
        f"the biggest screen prints {biggest.src.rsplit('/', 1)[-1]}, not a larger form"
    )
    for one in screens:
        assert one.picture_scale is not None and one.picture_scale.native_px is not None
        assert one.picture_scale.native_px[0] >= min(one.w_px, 480), (
            f"a {one.w_px} px screen prints {one.picture_scale.native_px[0]} px of file"
        )


def test_parameter_the_size_floor_row_decides_whether_a_screen_dominates() -> None:
    """The row says how far the wall may go for one dominant screen, and the sheet obeys it.

    `WallSpec.size_floor` is the stated share the least screen may print of the tallest. At the
    house's 0.62 the wall is a contact sheet of near-equal screens; at 0.25 one screen takes the
    measure and the rest stand beside it. This is the parameter the owner's "one dominant when its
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
    # The feature's reasons ride its page (GAP-51); `findings` keeps only the paper's own.
    card = dict(
        next(one for one in _feature_page(paper).reasons if one.code == "feature.card_fit").params
    )
    assert int(card["rendition"]) > 320, (
        f"the card states rendition {card['rendition']} px: the ladder was not asked"
    )
    still = next(
        one
        for one in _feature_page(paper).primitives
        if one.type == "picture" and str(one.group_id or "").startswith("feature:")
    )
    assert still.src is not None, "the feature states the file it prints"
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


@pytest.mark.parametrize("desk,kind", [(FORM_DESK, "video"), (MOODBOARD_DESK, "article")])
def test_a_strip_with_only_five_pixels_does_not_make_negative_timecode_width(
    desk: dict[str, Any], kind: str
) -> None:
    """Two wall consumers refuse an unreadable strip but still draw one that fits."""
    from app.curated.flow.wall import _strip, channel_numbers

    style = walled_style(desk)
    row = style.desk_row(desk["id"])
    assert row is not None and row.wall is not None
    items = videos(11, desk_claim=kind)
    for width, height in ((346, 5), (10, 80)):
        primitives, shown, minutes = _strip(
            style,
            items,
            foot_px=11,
            channels=channel_numbers(items),
            box=(0, 0, width, height),
            top=0,
            height_px=height,
            spec=row.wall,
            reason=[],
        )
        assert primitives == []
        assert shown == 0 and minutes == 0
    primitives, shown, _ = _strip(
        style,
        items[:2],
        foot_px=11,
        channels=channel_numbers(items),
        box=(0, 0, 346, 100),
        top=0,
        height_px=100,
        spec=row.wall,
        reason=[],
    )
    assert primitives and shown == 2


@pytest.mark.parametrize("desk,kind", [(FORM_DESK, "video"), (MOODBOARD_DESK, "article")])
def test_a_wall_reports_items_that_its_tiny_strip_cannot_seat(
    desk: dict[str, Any], kind: str
) -> None:
    """The caller accounts for every item the strip could not draw."""
    from app.curated.flow.wall import wall

    style = walled_style(desk)
    frame = next(one for one in style.frames if one.frame_id == "phone")
    row = style.desk_row(desk["id"])
    assert row is not None and row.wall is not None
    items = videos(11, desk_claim=kind)
    drawn = wall(
        style,
        {item.item_id: item for item in items},
        [item.item_id for item in items],
        box=(0, 0, 346, 60),
        spec=row.wall,
        frame=frame,
    )
    overflow = [reason for reason in drawn.reasons if reason.code == "wall.overflow"]
    assert len(overflow) == 1
    assert overflow[0].params["unshown"] == len(items)
    assert not any((one.group_id or "").startswith("wall.strip:") for one in drawn.primitives)


def test_the_band_names_its_channel_under_each_frame() -> None:
    """A frame in the band carries its channel word under it, inside the page's measure.

    The band is the smallest tier of the wall, and the reader must still know what it is looking
    at: the mock names the channel under every frame, and a band frame without a word is a
    thumbnail with no source. The words stand under the frame, on the page's ground.
    """
    from app.curated.flow.wall import wall

    style = walled_style(FORM_DESK)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    row = style.desk_row("clips")
    assert row is not None and row.wall is not None, "the clips row states its wall"
    spec = row.wall
    tape = _laddered(14, minutes=list(range(60, 46, -1)))
    facts = {one.item_id: one for one in tape}
    drawn = wall(
        style,
        facts,
        [one.item_id for one in tape],
        # A box that seats one row: the rest of the tape can only print in the band.
        box=(74, 100, 646, 700),
        spec=spec,
        frame=frame,
    )
    band = [
        one
        for one in drawn.primitives
        if one.type == "picture" and str(one.group_id or "").startswith("wall.strip:")
    ]
    assert band, f"the band printed nothing for a tape of fourteen in a 700 px box: {drawn.reasons}"
    words = [
        one
        for one in drawn.primitives
        if one.type == "text" and (one.group_id or "").startswith("wall.strip:")
    ]
    for picture in band:
        below = [
            one
            for one in words
            if one.y_px >= picture.y_px + picture.h_px and one.x_px < picture.x_px + picture.w_px
        ]
        assert below, f"the band frame at {picture.x_px},{picture.y_px} names no channel"


def _ink_overlaps(page: Page) -> list[tuple[str, str]]:
    """The pairs of a wall's pictures and words that print over one another (2 px tolerance).

    One geometry helper, the critic's own: `Box.overlap_px` is what `space.overlap` judges a page
    with, so a lane's control and the paper's critic cannot disagree about what an overlap is. A
    screen's caption is not an overlap: the wall places it *under* the picture, and the reader lays
    the words in that box.
    """
    from app.curated.critic.geometry import Box

    def as_box(one: Primitive) -> Box:
        return Box(one.x_px, one.y_px, one.w_px, one.h_px)

    ink = [one for one in page.primitives if one.type in ("picture", "text") and one.w_px > 0]
    found: list[tuple[str, str]] = []
    for index, one in enumerate(ink):
        for other in ink[index + 1 :]:
            if one.item_id and one.item_id == other.item_id:
                continue
            x_px, y_px = as_box(one).overlap_px(as_box(other))
            if x_px > 2 and y_px > 2:
                found.append((str(one.group_id or one.type), str(other.group_id or other.type)))
    return found


def test_the_band_never_prints_over_the_row_above_it() -> None:
    """A wall's band starts below the lowest screen and caption the sheet seated.

    The positive control is the page; the negative control proves the checker can see an overlap
    at all (a control that always passes measures nothing). The band sat on the sheet's summed
    height once, and on the 1 Dec size_floor 0.25 shot it printed over the last row's pictures and
    captions: two frames were hidden and two captions unreadable.
    """
    from app.curated.contracts.page_plan import Primitive as Ink

    tape = _laddered(16, minutes=[61, 45, 29, 28, 14, 12, 12, 11, 10, 9, 8, 2, 2, 1, 1, 1])
    page = _wall_page(_paper(tape, desks=(FORM_DESK,)))
    assert not _ink_overlaps(page), f"the wall's ink overlaps: {_ink_overlaps(page)}"

    # The negative control: two boxes the checker must report.
    over = Page(
        n=1,
        role="body",
        slack_px=0,
        primitives=[
            Ink(type="picture", role="picture", x_px=0, y_px=0, w_px=100, h_px=100),
            Ink(type="picture", role="picture", x_px=10, y_px=10, w_px=100, h_px=100),
        ],
    )
    assert _ink_overlaps(over), "the overlap checker cannot see two boxes printed over each other"


def test_the_wall_states_one_total_of_the_screen_s_own_time() -> None:
    """The head's total counts every screen the page prints, in one unambiguous word.

    Two frames of one night print the same screens, so the same total. The head used to sum only
    the seated screens and to print a clock's colon (`3:04` beside a screen's `1:53`), so 1 Dec
    read `11 screens · 3:04` on A4 and `11 screens · 2:59` on the phone: the band's minutes were
    missing, and the colon claimed seconds no source stated.
    """
    tape = _laddered(11, minutes=[61, 45, 29, 28, 14, 12, 12, 2, 2, 1, 1])
    paper = _paper(tape, desks=(FORM_DESK,))
    page = _wall_page(paper)
    printed = {one.item_id for one in _screens(page) if one.item_id}
    head = next(
        line.text
        for one in _wall_page(paper).primitives
        if one.type == "text"
        for line in one.lines
        if "to watch" in line.text
    )
    assert ":" not in head.split("·")[-1], f"the total prints a clock's colon: {head!r}"
    assert "h" in head or "min" in head, f"the total states no unit: {head!r}"
    # The total is the screens the page prints, not the desk's tape: the feature's own item is
    # the feature page's, and a head that added it would claim a screen the wall does not hold.
    total = sum(
        one.length.value
        for one in tape
        if one.item_id in printed and one.length is not None and one.length.value is not None
    )
    hours, rest = divmod(total, 60)
    want = f"{hours} h {rest:02d} min" if hours else f"{rest} min"
    assert want in head, f"the head prints {head!r}, not the tape's own total {want!r}"


def test_the_wall_s_words_print_at_the_sizes_its_rows_declare() -> None:
    """No page solves a fit by setting a word smaller than the style states.

    The sizes are the style's type rows (`screen-meta`, `screen-timecode`, `wall-head`,
    `screen-title`) and the paper's own read floor (`space.read_floor_px`). This is the control
    that the page reads those rows instead of keeping numbers, and that a caption which cannot
    fit steps down to the floor and no further.
    """
    style = walled_style(FORM_DESK)
    tape = _laddered(11, minutes=[61, 45, 29, 28, 14, 12, 12, 2, 2, 1, 1])
    page = _wall_page(_paper(tape, desks=(FORM_DESK,)))
    words = [one for one in page.primitives if one.type == "text"]
    assert words, "the wall printed no words"
    floor = int(style.space.read_floor_px) if hasattr(style, "space") else 11
    for one in words:
        assert one.size_px is not None and one.size_px >= floor, (
            f"a word prints at {one.size_px} px, under the paper's {floor} px read floor"
        )
    meta = int(style.types["screen-meta"].size_px or 0)
    channels = [one for one in words if (one.group_id or "").startswith("wall:")]
    assert any(one.size_px == meta for one in channels), (
        f"no channel line prints at the style's screen-meta row ({meta} px): "
        f"{sorted({one.size_px for one in channels if one.size_px is not None})}"
    )


def test_second_consumer_a_board_sized_by_its_own_fact_prints_at_print_size() -> None:
    """A board of pictures sized by a different fact hires the same screen at print size.

    The second consumer of `flow/screen_picture.py`: a desk states a wall sized by its own fact
    (`facts.words` here, not running time) and its screens are asked of the rendition ladder at the
    box they print, with no engine line naming the desk. Data only: the desk row and the fixture
    facts.
    """
    items = _laddered(
        10,
        desk_claim="article",
        words=[100, 200, 300, 400, 500, 600, 700, 800, 900, 1000],
    )
    paper = _paper(items, desks=(MOODBOARD_DESK,), source="moodboard")
    screens = [
        one
        for page in paper.pages
        if any(str(g).startswith("wall:") for g in _groups(page))
        for one in _screens(page)
    ]
    assert screens, "the board printed no wall"
    assert all(one.picture_scale is not None for one in screens), (
        "a board's screen states no scale: the ladder was not asked"
    )
    bigger = [
        one
        for one in screens
        if one.picture_scale is not None
        and one.picture_scale.native_px is not None
        and one.picture_scale.native_px[0] > 320
    ]
    assert bigger, "no board screen read a form bigger than the 320 px copy"
    # The wall's reasons ride its pages (GAP-51), not the paper's findings.
    weights = {
        str(one.params.get("weight"))
        for page in paper.pages
        if any(str(g).startswith("wall:") for g in _groups(page))
        for one in page.reasons
        if one.code == "wall.band"
    }
    assert "facts.words" in weights, f"the board's wall is sized by {weights}, not its own fact"


def test_a_screen_prints_only_an_address_its_item_states() -> None:
    """A printed picture's file is one of the item's OWN stated addresses, never an invented one.

    The product invariant (§2.10, `test_curated_real_pictures`): a picture primitive names the item
    whose picture it is, and its `src` is one of that item's own addresses. The engine's negotiation
    may choose a different *form* of the same picture — the facts state those forms in
    `PictureFacts.renditions` — but a host that resamples a width (a CDN's `,w_450,`) hands back an
    address nobody stated. This is the red that shows it: the screen must print the stated address,
    not the rewritten one.
    """
    from app.curated.contracts.picture_facts import of

    address = (
        "https://substackcdn.com/image/fetch/,w_450,c_limit/"
        "https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fplate.jpeg"
    )
    picture = stated_picture(
        url=address,
        kind="photograph",
        capacity=PictureCapacity(px_w=450, px_h=337),
    )
    item = videos(1)[0].model_copy(
        update={"picture": picture.model_copy(update={"facts": picture.facts})}
    )
    stated = {url for url in ({picture.url} | {one.url for one in of(picture).renditions}) if url}
    screen = _screen(item, (74, 107, 646, 400))
    assert screen is not None
    assert screen.src is not None, "the screen states its address"
    assert screen.src in stated, (
        f"the screen prints {screen.src!r}, which the item's facts never state "
        f"(stated: {sorted(stated)})"
    )


def _screen(item, cell: tuple[int, int, int, int]):
    """One screen from the fixture item at a box, through the wall's own path."""
    from app.curated.flow.screen_picture import at

    style = walled_style(FORM_DESK)
    return at(style, item, cell, max_factor=1.0)


def test_a_short_clips_strip_keeps_its_frames_their_shape_and_labels_apart() -> None:
    """A portrait short is its own content shape, and each label keeps its CH word and gap."""
    from app.curated.flow.wall import _content_aspect

    tape = _laddered(12)
    portrait = stated_picture(
        url="https://i.ytimg.com/vi/short/hqdefault.jpg",
        kind="video still",
        capacity=PictureCapacity(px_w=480, px_h=360).model_copy(
            update={"frame": (0.30, 0.0, 0.70, 1.0)}
        ),
    )
    tape = [
        one.model_copy(update={"picture": portrait}) if index < 3 else one
        for index, one in enumerate(tape)
    ]
    paper = _paper(tape, desks=(FORM_DESK,), frames=("phone",))
    page = _wall_page(paper)
    strip_rules = [one for one in page.primitives if "strip" in str(one.group_id or "")]
    labels = [
        one
        for one in strip_rules
        if one.type == "text"
        and one.role == "label"
        and "CH " in " ".join(line.text for line in one.lines)
    ]
    assert labels, "the strip prints its channel label with the CH prefix"
    assert all(" ".join(line.text for line in one.lines).startswith("CH ") for one in labels)
    ordered = sorted(labels, key=lambda one: one.x_px)
    from itertools import pairwise

    for left, right in pairwise(ordered):
        gap = right.x_px - (left.x_px + left.w_px)
        assert gap >= 8, (left.x_px, left.w_px, right.x_px, gap)
    pictures = [one for one in strip_rules if one.type == "picture"]
    assert pictures
    for one in pictures:
        item = next(fact for fact in tape if fact.item_id == one.item_id)
        wanted = _content_aspect(item)
        assert abs(one.w_px / one.h_px - wanted) < 0.15, (one.w_px, one.h_px, wanted)


def test_a_strip_meets_its_style_floor_fills_its_measure_and_wraps_labels_in_two_lines() -> None:
    """F-004 phone p36: frames meet WallSpec.strip_px, cells spend the measure, labels <=2 lines."""
    from app.curated.flow.wall import _strip, channel_numbers
    from app.curated.styles import load_style

    style = load_style()
    row = style.desk_row("youtube")
    assert row is not None and row.wall is not None
    spec = row.wall
    portrait = stated_picture(
        url="https://i.ytimg.com/vi/short/hqdefault.jpg",
        kind="video still",
        capacity=PictureCapacity(px_w=180, px_h=320),
    )
    tape = [
        one.model_copy(update={"picture": portrait}) if index in (1, 2) else one
        for index, one in enumerate(_laddered(3))
    ]
    reasons: list[Any] = []
    primitives, shown, _ = _strip(
        style,
        tape,
        foot_px=11,
        channels=channel_numbers(tape),
        box=(22, 701, 346, 120),
        top=701,
        height_px=120,
        spec=spec,
        reason=reasons,
    )
    assert shown == 3, f"strip seated {shown}: {reasons}"
    pictures = [one for one in primitives if one.type == "picture"]
    assert len(pictures) == 3
    for one in pictures:
        assert one.h_px >= spec.strip_px, (
            f"strip frame {one.w_px}x{one.h_px} below {spec.strip_px} floor"
        )
    labels = [
        one
        for one in primitives
        if one.type == "text"
        and one.role == "label"
        and "CH " in " ".join(line.text for line in one.lines)
    ]
    assert len(labels) == 3
    for one in labels:
        assert len(one.lines) == 1, (one.lines, one.w_px)
    ordered = sorted(labels, key=lambda one: one.x_px)
    span = ordered[-1].x_px + ordered[-1].w_px - ordered[0].x_px
    assert span >= 344, f"strip cells span {span} of the 346px measure"


def test_wall_title_boxes_use_the_one_line_box_owner_and_cover_their_lines() -> None:
    """F-004/wall: declared title boxes match line_px_for's line box on both frames."""
    from app.curated.flow.form_primitives import line_px_for

    tape = _laddered(11)
    for frame_id in ("a4", "phone"):
        paper = _paper(tape, desks=(FORM_DESK,), frames=(frame_id,))
        page = _wall_page(paper)
        checked = 0
        for pr in page.primitives:
            gid = str(pr.group_id or "")
            if pr.type != "text" or not gid.startswith("wall:"):
                continue
            lines = pr.lines or []
            if not lines:
                continue
            assert pr.line_px is not None and pr.size_px is not None, (frame_id, page.n, pr.role)
            assert abs(pr.line_px - line_px_for(pr.role, pr.size_px)) < 0.6, (
                frame_id,
                page.n,
                pr.role,
                pr.size_px,
                pr.line_px,
            )
            if pr.role == "title":
                assert pr.h_px + 0.5 >= round(pr.line_px * len(lines)), (
                    frame_id,
                    page.n,
                    pr.role,
                    pr.h_px,
                    pr.line_px,
                    len(lines),
                )
            checked += 1
        assert checked > 0, frame_id
