"""The page end's furniture and the drop cap that opens a read (NR1f/NR1g, owner D170/D185).

The drop cap is a typographer's measure: its ink spans `initial_lines` body lines, by the face's
own cap-height metric (`flow.measure.block_text._initial_font_px`), and a paragraph that opens on a
quotation mark takes none (`flow.column_items`' `cap_index`). These are the fixture that
proves the 'L' the handoff asked for; the real page's L is on 1 Dec A4 p12 and 30 Nov A4 p11.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.curated.contracts.blocks import BodyBlock
from app.curated.contracts.minutes import LedgerNumber
from app.curated.contracts.page_plan import EndMark, Page, PagePlan, Primitive, TextLine
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.column_items import body_items
from app.curated.flow.page_primitives import column_primitives
from app.curated.flow.pages import page_end
from app.curated.flow.pages.page_offers import own_picture
from app.curated.probes.review import one_day_plans
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_fixture import load_editions, load_facts
from tests.curated_picture_fixtures import stated_picture
from tests.test_curated_editor_corpus import CORPUS, requires_corpus

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _opening(text: str) -> Primitive:
    """The printed first line of a body that opens with `text`, capped as the opener is."""
    block = BodyBlock(kind="paragraph", text=text, words=len(text.split()))
    item = facts("ell", minutes=6, words=600, ways=1).model_copy(update={"body": (block,)})
    items = body_items(STYLE, item, CUTS, 306, drop_cap=True)
    first = next(one for one in items if one.kind == "line")
    primitives, _ = column_primitives([first], 74, 107, 306)
    return primitives[0]


def test_drop_cap_L_is_drawn_at_the_style_s_own_measure() -> None:
    """A body that opens on 'L' draws the cap L, carved out of the line, at the row's size."""
    cap = _opening(
        "Long before the pier was rebuilt, the harbour's crews rowed out at dawn and "
        "counted the boats that had come home."
    )
    row = STYLE.types["body-dropcap"]
    assert cap.initial_text == "L"
    assert cap.initial_lines == row.initial_lines
    assert cap.initial_w_px is not None and cap.initial_w_px > 0
    assert (
        cap.initial_font_px is not None
        and cap.size_px is not None
        and cap.initial_font_px > cap.size_px * 2
    )
    assert not cap.lines[0].text.startswith("L"), "the cap is carved out, never drawn inside"


def test_a_quoted_opening_takes_no_cap() -> None:
    """A paragraph that opens on a quotation mark takes none: the letter belongs to the quote."""
    cap = _opening(
        "“Long before the pier was rebuilt,” the keeper said, “the crews rowed out at dawn "
        "and counted the boats that had come home.”"
    )
    assert cap.initial_text is None


def _with_image(kind: str, url: str):
    """One item whose body is a single image block of the stated kind."""
    picture = stated_picture(
        kind=kind,  # type: ignore[arg-type]
        url=url,
        capacity=PictureCapacity(px_w=1200, px_h=800, aspect_label="3:2"),
    )
    block = BodyBlock(kind="image", picture=picture, caption="A chart", words=0)
    return facts("shot", minutes=6, words=600).model_copy(update={"body": (block,)})


def _offer(item):
    return own_picture(
        STYLE,
        CUTS,
        {item.item_id: item},
        item.item_id,
        printed_end=-1,
        top=100,
        width=306,
        used=set(),
        type_scale=None,
        min_px=80,
        max_px=600,
    )


def _tail_after_a_break(printed_end: int = 1, *, picture: bool = True):
    """The shape of `live-2026-11-16`'s read: the cut ends, and an author break follows it.

    The facts keep the break where the author made it — inside the body (facts collapse
    only the edge ones) — so a page that reads the body *after* the cut opens on a break.
    """
    blocks: list[BodyBlock] = [
        BodyBlock(kind="paragraph", text="First the writer opens.", words=4),
        BodyBlock(kind="paragraph", text="Then the writer goes on.", words=5),
        BodyBlock(kind="divider", divider_copies=3),
        BodyBlock(kind="paragraph", text="After the break, the turn.", words=5),
    ]
    if picture:
        blocks.append(
            BodyBlock(
                kind="image",
                picture=stated_picture(
                    kind="photograph",
                    url="https://example.test/turn.jpg",
                    capacity=PictureCapacity(px_w=1200, px_h=800, aspect_label="3:2"),
                ),
                caption="The turn",
                words=0,
            )
        )
    item = facts("turn", minutes=6, words=600)
    return item.model_copy(update={"body": tuple(blocks)}), printed_end


def test_own_picture_offers_the_read_that_ends_on_an_author_break() -> None:
    """The page end reads the material after the cut, and the break there is no edge.

    Night `live-2026-11-16`, item `ebf0f36f-…`: the read ends at block 11 and block 12 is
    the author's break. The offer is the article's own picture after it, never a crash.
    """
    item, printed_end = _tail_after_a_break()
    offer = own_picture(
        STYLE,
        CUTS,
        {item.item_id: item},
        item.item_id,
        printed_end=printed_end,
        top=100,
        width=306,
        used=set(),
        type_scale=None,
        min_px=80,
        max_px=600,
    )
    assert offer is not None, "the read's own picture after the break is the offer"
    assert offer[1] > 0


def test_own_picture_still_offers_a_tail_that_opens_on_a_paragraph() -> None:
    """The control: a tail with no edge break reads exactly as it did before."""
    item = facts("plain", minutes=6, words=600)
    picture = stated_picture(
        kind="photograph",
        url="https://example.test/plain.jpg",
        capacity=PictureCapacity(px_w=1200, px_h=800, aspect_label="3:2"),
    )
    body = (
        BodyBlock(kind="paragraph", text="One.", words=1),
        BodyBlock(kind="paragraph", text="Two.", words=1),
        BodyBlock(kind="image", picture=picture, caption="Plain", words=0),
    )
    item = item.model_copy(update={"body": body})
    offer = own_picture(
        STYLE,
        CUTS,
        {item.item_id: item},
        item.item_id,
        printed_end=1,
        top=100,
        width=306,
        used=set(),
        type_scale=None,
        min_px=80,
        max_px=600,
    )
    assert offer is not None


def test_own_picture_offers_nothing_when_the_tail_holds_no_picture() -> None:
    """A tail that is a break and words only yields no offer — and still does not raise."""
    item, printed_end = _tail_after_a_break(picture=False)
    assert (
        own_picture(
            STYLE,
            CUTS,
            {item.item_id: item},
            item.item_id,
            printed_end=printed_end,
            top=100,
            width=306,
            used=set(),
            type_scale=None,
            min_px=80,
            max_px=600,
        )
        is None
    )


def test_own_picture_reads_a_tail_that_is_only_a_break() -> None:
    """A body whose cut ends just before a trailing break has no tail at all: no offer."""
    item = facts("break", minutes=6, words=600)
    body = (
        BodyBlock(kind="paragraph", text="One.", words=1),
        BodyBlock(kind="divider", divider_copies=2),
    )
    item = item.model_copy(update={"body": body})
    assert (
        own_picture(
            STYLE,
            CUTS,
            {item.item_id: item},
            item.item_id,
            printed_end=0,
            top=100,
            width=306,
            used=set(),
            type_scale=None,
            min_px=80,
            max_px=600,
        )
        is None
    )


def test_own_picture_refuses_a_screenshot_or_a_lettered_frame() -> None:
    """D211/G36: the page-end offer is the article's own photograph, never its words
    or a screenshot."""
    assert _offer(_with_image("screenshot", "https://example.test/chart.png")) is None
    photo = _offer(_with_image("photograph", "https://example.test/desk.jpg"))
    assert photo is not None, "a photograph is the article's own material"
    assert photo[1] >= 80


def _story(item_id: str = "b1", *, title: str = "A title of its own"):
    """One item with the words a blurb is read from: a title, a brief and two paragraphs."""
    item = facts(item_id, minutes=6, words=600, title=title)
    body = (
        BodyBlock(kind="paragraph", text="The first paragraph says one thing.", words=6),
        BodyBlock(
            kind="paragraph",
            text="The second paragraph says a great deal more than the first one does.",
            words=13,
        ),
    )
    return item.model_copy(update={"body": body})


def test_a_blurb_is_read_once_per_material_and_never_twice() -> None:
    """The page end asks the same verdict on every hole of every re-compose: read it once.

    One night asks `blurb_of` 25,632 times for 72 distinct inputs (measured). The verdict is a
    reading of the item's own words, so one key, one answer.
    """
    item = _story()
    words = page_end.MoreWords(min_chars=20)
    first = words.of(item)
    second = words.of(item)
    assert first == second == page_end.blurb_of(item, 20)


def test_the_blurb_key_follows_the_words_not_the_version() -> None:
    """A copied or re-measured item with the same version but other words earns another key."""
    item = _story()
    words = page_end.MoreWords(min_chars=20)
    assert words.of(item) == page_end.blurb_of(item, 20)

    renamed = item.model_copy(update={"title": "Another title entirely"})
    assert words.of(renamed) == page_end.blurb_of(renamed, 20)

    described = item.model_copy(update={"brief": "A standfirst the facts state for this story."})
    assert words.of(described) == page_end.blurb_of(described, 20)

    rewritten = item.model_copy(
        update={
            "body": (
                BodyBlock(kind="paragraph", text="A wholly different opening line it now states."),
            )
        }
    )
    assert words.of(rewritten) == page_end.blurb_of(rewritten, 20)


def test_the_blurb_key_follows_the_predicate_s_threshold() -> None:
    """The style states `min_blurb_chars`: a row that changes invalidates the verdict."""
    item = _story()
    short = page_end.MoreWords(min_chars=20)
    long = page_end.MoreWords(min_chars=120)
    assert short.of(item) != long.of(item), "the same words pass one threshold and not the other"


def test_two_requests_never_read_one_another_s_verdicts() -> None:
    """The cache belongs to the caller that owns the compose: a second request starts empty."""
    item = _story()
    first = page_end.MoreWords(min_chars=20)
    assert first.of(item)
    second = page_end.MoreWords(min_chars=20)
    assert second.verdicts == {}
    assert second.of(item) == first.of(item)


def test_the_more_pool_is_the_same_with_and_without_the_cache() -> None:
    """The offer's own output — order, membership and the reasons — is unchanged."""
    items = [_story(f"b{index}", title=f"Story number {index}") for index in range(6)]
    editorial = edit(edition(*items))
    facts_by_id = {one.item_id: one for one in items}
    cached = page_end.MoreWords(min_chars=20)
    asked = page_end.more_pool(editorial, set(), 6, facts_by_id, min_blurb_chars=20, words=cached)
    plain = page_end.more_pool(editorial, set(), 6, facts_by_id, min_blurb_chars=20)
    assert asked == plain
    assert cached.verdicts, "the cache answered at least one candidate"


def test_a_cache_made_for_another_threshold_is_refused_by_name() -> None:
    """`more_pool` states its own `min_blurb_chars`; a cache made for another cannot answer it.

    The pool's eligibility gate and the cached verdict must read one threshold. If they differ,
    the cache would answer a question the gate did not ask and an item could enter the band that
    the plain rule refuses: refuse the mismatch instead of printing a silently different page.
    """
    items = [_story(f"b{index}", title=f"Story number {index}") for index in range(3)]
    editorial = edit(edition(*items))
    facts_by_id = {one.item_id: one for one in items}
    cached = page_end.MoreWords(min_chars=20)

    with pytest.raises(ValueError, match=r"20.*120|120.*20"):
        page_end.more_pool(editorial, set(), 3, facts_by_id, min_blurb_chars=120, words=cached)


def test_two_materials_whose_title_and_brief_boundaries_alias_earn_two_verdicts() -> None:
    """A key is a digest of fields, never their concatenation: no field may move into the next.

    These two items state the same bytes with the title/brief boundary in another place, which a
    `\\x00`-joined key would read as one material and answer with the other's verdict.
    """
    paragraph = BodyBlock(
        kind="paragraph", text="The long paragraph that becomes the blurb.", words=8
    )
    titled = facts("b1", title="T").model_copy(
        update={"title": "AA\x00BB", "brief": "", "deck": "", "body": (paragraph,)}
    )
    briefed = facts("b2", title="T").model_copy(
        update={"title": "AA", "brief": "BB\x00", "deck": "", "body": (paragraph,)}
    )
    assert page_end.blurb_of(titled, 2) != page_end.blurb_of(briefed, 2), "two readings"

    words = page_end.MoreWords(min_chars=2)

    assert words.of(titled) == page_end.blurb_of(titled, 2)
    assert words.of(briefed) == page_end.blurb_of(briefed, 2)


def test_two_materials_whose_paragraph_boundaries_alias_earn_two_verdicts() -> None:
    """One paragraph that holds a break is not the two paragraphs the author wrote around it."""
    joined = facts("b1", title="T").model_copy(
        update={
            "brief": "",
            "deck": "",
            "body": (BodyBlock(kind="paragraph", text="x\x01y", words=1),),
        }
    )
    split = facts("b2", title="T").model_copy(
        update={
            "brief": "",
            "deck": "",
            "body": (
                BodyBlock(kind="paragraph", text="x", words=1),
                BodyBlock(kind="paragraph", text="y", words=1),
            ),
        }
    )
    assert page_end.blurb_of(joined, 1) != page_end.blurb_of(split, 1), "two readings"

    words = page_end.MoreWords(min_chars=1)

    assert words.of(joined) == page_end.blurb_of(joined, 1)
    assert words.of(split) == page_end.blurb_of(split, 1)


def test_the_blurb_cache_reads_facts_that_cannot_change() -> None:
    """The identity shortcut keeps one digest per object: the facts contract is what makes it safe.

    `MoreWords` reads an item's words once and keeps them with the item itself. That is only
    sound because a fact model is frozen and its body a tuple, so the words cannot change under
    a cached digest between two asks of one compose.
    """
    item = _story()

    with pytest.raises(ValidationError):
        item.title = "Another title"  # type: ignore[misc]
    assert isinstance(item.body, tuple)


# --------------------------------------------------------------------------- the read's close
STORY = "the-read"

#: The a4 grid's own foot (`styles/magazine/tokens.json::grid.a4`, 1123 - 104): the field's floor.
FOOT = 1019


def _line(
    *, x_px: int, y_px: int, w_px: int, h_px: int, group: str, mark: bool = False
) -> Primitive:
    """One printed line of the read, in its column, its ink ending at `y_px + h_px`."""
    return Primitive(
        type="text",
        role="body",
        x_px=x_px,
        y_px=y_px,
        w_px=w_px,
        h_px=h_px,
        cut=STYLE.fonts[STYLE.types["body"].cut].metrics_id,
        size_px=18.0,
        line_px=27.0,
        lines=[TextLine(text="the words this line sets", width_px=w_px)],
        item_id=STORY,
        group_id=group,
        end_mark=EndMark(size_px=11.0) if mark else None,
    )


def _closing_paper(mark: Primitive, other: Primitive) -> PagePlan:
    """A read's closing page: its end mark in the right column, its last words in the left."""
    page = Page(n=5, role="body", slack_px=18, primitives=[other, mark])
    printed: LedgerNumber = LedgerNumber(
        key=f"item.{STORY}.cut.c1.printed", value=1.25, unit="minutes", sitting_minutes=1
    )
    total: LedgerNumber = LedgerNumber(
        key=f"item.{STORY}.cut.c1.total", value=5.0, unit="minutes", sitting_minutes=5
    )
    record = SimpleNamespace(item_id=STORY, printed_number=printed, total_number=total, end_block=2)
    return PagePlan.model_construct(
        edition_id="closing",
        frame_id="a4",
        pages=[page],
        printed_bodies={STORY: record},
        findings=[],
    )


def _closes(paper: PagePlan) -> PagePlan:
    """The page end's own pass on a poured paper, with no band and no picture to spend."""
    item = facts(STORY, minutes=5, words=600, title="The read's own title")
    plan = edit(edition(item))
    return page_end.fill_last_page(paper, plan, STYLE, {}, CUTS)


def _overlaps(one: Primitive, other: Primitive) -> bool:
    return (
        one.x_px < other.x_px + other.w_px
        and other.x_px < one.x_px + one.w_px
        and one.y_px < other.y_px + other.h_px
        and other.y_px < one.y_px + one.h_px
    )


def test_the_coda_never_crosses_a_line_the_other_column_still_prints() -> None:
    """1 Dec a4 p5: the mark closes the right column at 929 px, the left still prints to 1001.

    The calm field is page-wide, so its top is the deepest ink on the page, not the end mark's
    bottom: started from the mark it set the coda at 982 px, through the left column's second
    line (947-1001). Where that field cannot fit above the foot (1019), the coda stays under
    its own mark, in its own column, where the other column's ink cannot reach it.
    """
    mark = _line(x_px=414, y_px=524, w_px=306, h_px=405, group="body:4", mark=True)
    other = _line(x_px=74, y_px=947, w_px=306, h_px=54, group="body:2")
    closed = _closes(_closing_paper(mark, other))
    page = closed.pages[0]
    tail = next(one for one in page.primitives if (one.group_id or "") == "tail")
    body = next(one for one in page.primitives if (one.group_id or "") == "body:2")

    assert not _overlaps(tail, body), (tail.y_px, body.y_px + body.h_px)
    assert tail.y_px + tail.h_px <= FOOT, "the coda prints above the foot"
    assert any(one.end_mark is not None for one in page.primitives), "the mark stays"


def test_a_page_with_room_keeps_the_coda_in_its_centred_calm_field() -> None:
    """The valid case: a page whose hole holds the field still sets it page-centred, below ink."""
    mark = _line(x_px=414, y_px=200, w_px=306, h_px=200, group="body:4", mark=True)
    other = _line(x_px=74, y_px=440, w_px=306, h_px=60, group="body:2")
    closed = _closes(_closing_paper(mark, other))
    page = closed.pages[0]
    tail = next(one for one in page.primitives if (one.group_id or "") == "tail")
    body = next(one for one in page.primitives if (one.group_id or "") == "body:2")

    assert tail.y_px >= body.y_px + body.h_px, "the field begins below the deepest ink"
    assert tail.y_px + tail.h_px <= FOOT, "and inside the foot"
    assert not _overlaps(tail, body)


def test_the_non_desk_walk_hands_the_page_end_one_cache_per_request(monkeypatch) -> None:
    """A plan whose desks are off walks `book.compose`'s own scale loop, not the detached drawer.

    That loop is a second way into `_compose_at`; when it forgot the request's `MoreWords`, a
    desks-off edition still read every blurb on every hole of every candidate. One compose, one
    cache: every page-end call in the walk gets the same object, never `None`.
    """
    seen: list[object] = []
    real = page_end.fill_last_page

    def spy(paper, plan, style, facts_, cuts, **kwargs):
        seen.append(kwargs.get("words"))
        return real(paper, plan, style, facts_, cuts, **kwargs)

    monkeypatch.setattr(page_end, "fill_last_page", spy)
    plan = next(one for one in load_editions() if one.edition_id == "days-reading")
    plan = plan.model_copy(update={"desks": ()})
    facts_by_id = load_facts()
    compose(
        style=STYLE,
        plan=plan,
        facts=facts_by_id,
        cuts=CUTS,
        frame_id="a4",
    )

    assert seen, "the non-desk walk composes at least one candidate"
    assert all(isinstance(one, page_end.MoreWords) for one in seen), seen
    assert len({id(one) for one in seen}) == 1, "one cache per request, shared by the walk"


@requires_corpus
def test_the_non_desk_compose_reads_each_blurb_once(monkeypatch) -> None:
    """The cache is not merely passed there: an a4 desks-off night reads far fewer blurbs.

    Without the wiring this night asks `blurb_of` tens of thousands of times per frame; with
    one cache per compose it reads each distinct material once.
    """
    calls = {"n": 0}
    real_blurb = page_end.blurb_of

    def counting(item, min_chars):
        calls["n"] += 1
        return real_blurb(item, min_chars)

    monkeypatch.setattr(page_end, "blurb_of", counting)
    _, plan, pool = one_day_plans("live-2026-11-16", directory=CORPUS, desks=False)[0]
    paper = compose(
        style=STYLE,
        plan=plan,
        facts={item.item_id: item for item in pool},
        cuts=CUTS,
        frame_id="a4",
    )

    assert len(paper.pages) >= 20
    assert 0 < calls["n"] < 5_000, f"the cache was bypassed: {calls['n']} blurb reads"
