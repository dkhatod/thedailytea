"""The Screening Room: the Watching desk printed as a cinema program (§14.6, r10).

The desk is not a news grid. It is a **marquee** — the rank 1 item's still across the measure
with its play mark, or its title in display type when the still cannot draw there — and a
**slate** of numbered rows, each the width of the page, each stating its whole title.

These tests read a build, not a composed page, so they fix the four things a reader sees and
the one thing the paper must not do: the rank 1 leads, the slate is numbered from 02 in the
order it prints, a video never lands in a brief block (a 306 px tile beside a standfirst it
does not state), and the edition stages one page and never the back cover.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import ItemFacts, Length, Picture
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.flow import edition_sections
from app.curated.flow.screening_room import MARQUEE_ASPECT, TYPE_BLOCK, marquee_block
from app.curated.flow.section_types import Section
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_critic_fixture import editorial_of, facts_of
from tests.curated_picture_fixtures import stated_picture

STYLE = load_style()
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")
WIDTH = FRAME.content_px


def _cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in STYLE.fonts.values()}


def _still(px_w: int = 1920, px_h: int = 1080, *, missing: bool = False) -> Picture:
    """A landscape still, or the shape a test names (a portrait, a refused file)."""
    return stated_picture(
        url=f"https://example.com/still-{px_w}x{px_h}.jpg",
        capacity=PictureCapacity(px_w=px_w, px_h=px_h, aspect_label=f"{px_w}:{px_h}"),
        missing=missing,
    )


def _video(item_id: str, *, picture: Picture | None, minutes: int = 11) -> ItemFacts:
    """One video: a stated length in minutes of watching, and the still it draws with."""
    return facts_of(item_id, kind="video", minutes=minutes).model_copy(
        update={
            "length": Length(value=minutes, unit="watch", source="stated"),
            "picture": picture,
        }
    )


def _desk(desk_id: str, name: str, key: str, ids: list[str]) -> DeskPlan:
    return DeskPlan(
        desk_id=desk_id,
        name=name,
        format=key,  # type: ignore[arg-type]
        item_ids=ids,
        usual_minutes=20,
        given_minutes=20,
        reasons=[Reason(kind="desk", code="desk.room", params={})],
    )


def _paper(
    videos: dict[str, ItemFacts],
    *,
    after: bool = True,
    lead: str = "n1",
) -> tuple[EditorialPlan, dict[str, ItemFacts]]:
    """A desk paper: the news lead, the Watching desk in rank order, and a desk after it.

    `after` is what decides whether the Screening Room's page is the edition's last: the stage
    never stands beside the back cover, so the third desk is the difference between the two
    readings. The plan's lead is a news story, so the desk's own rank 1 is the program's.
    """
    order = [lead, *videos, *(["l1"] if after else [])]
    plan = editorial_of(lead=lead, features=dict.fromkeys(order, "full"))
    facts_of_items = {"n1": facts_of("n1", minutes=6), **videos}
    desks = [
        _desk("news", "News", "briefing", [lead]),
        _desk("watching", "Watching", "watch_grid", list(videos)),
    ]
    if after:
        facts_of_items["l1"] = facts_of("l1", minutes=9)
        desks.append(_desk("long_reads", "Long reads", "feature", ["l1"]))
    return plan.model_copy(update={"desks": desks}), facts_of_items


def _built(plan: EditorialPlan, facts: dict[str, ItemFacts]) -> list[Section]:
    return edition_sections.build(
        STYLE,
        plan,
        facts,
        _cuts(),
        frame_width=WIDTH,
        column_width=FRAME.columns_px[0],
        gutter_px=FRAME.gutter_px,
    )


def _program(built: list[Section]) -> list[Section]:
    """The Watching desk's own sections, in the order it prints them."""
    return [one for one in built if one.desk_id == "watching" and one.section_id == "watch_grid"]


def _parts(item) -> list:
    return list(item.parts)


def _words(part) -> str:
    return " ".join(line.text for line in part.lines)


def _rows(built: list[Section]) -> list:
    """The slate's rows: every program item that is not the marquee."""
    program = _program(built)
    marquee = program[0].items[0] if program and program[0].items else None
    return [item for section in program for item in section.items if item is not marquee]


def _videos(count: int = 5) -> dict[str, ItemFacts]:
    return {f"v{n}": _video(f"v{n}", picture=_still()) for n in range(1, count + 1)}


def test_the_rank_one_video_is_the_marquee_and_carries_its_play_mark() -> None:
    """The reader's top pick leads: rank 1's own still across the measure, with the play mark.

    The red this pins: the marquee section printed no item at all on the live day (the rank 1
    still was taken out from under it), so the program opened on a row numbered 04.
    """
    plan, facts = _paper(_videos())
    built = _built(plan, facts)

    program = _program(built)
    assert program, "the Watching desk printed no program"
    leading = program[0].items
    assert [item.item_id for item in leading] == ["v1"], "the marquee is not the desk's rank 1"

    parts = _parts(leading[0])
    pictures = [part for part in parts if part.type == "picture"]
    assert len(pictures) == 1, "the rank 1 still does not draw"
    assert (pictures[0].w_px, pictures[0].x_px) == (WIDTH, 0)
    assert pictures[0].play, "the marquee's still states no play mark"
    assert any(part.type == "text" and part.size_px == 30 for part in parts), (
        "the marquee's title is not set at display size"
    )


def test_the_slate_numbers_its_rows_from_two_and_states_each_whole_title() -> None:
    """A program, not a list: 02, 03, 04 … in the order it prints, and never a cut title.

    The red this pins: the live day's slate printed 04 then 05, counting items that another
    shape had already printed, and the ranks it stated were not the program's.
    """
    long_title = "The last analogue film lab in Europe is closing its doors this winter"
    videos = _videos()
    videos["v2"] = videos["v2"].model_copy(update={"title": long_title})
    plan, facts = _paper(videos)
    built = _built(plan, facts)

    rows = _rows(built)
    assert [item.item_id for item in rows] == ["v2", "v3", "v4", "v5"]
    numbers = [
        _words(part)
        for item in rows
        for part in _parts(item)
        # The approved contents-number type grew from 14px to 15px.
        if part.type == "text" and part.size_px == STYLE.types["contents-number"].size_px
    ]
    assert numbers == ["02", "03", "04", "05"], numbers

    stated = [
        _words(part)
        for item in rows
        for part in _parts(item)
        if part.type == "text" and part.size_px == 16
    ]
    assert long_title in stated, "the slate cut the title it prints"
    assert not [part for item in rows for part in _parts(item) if part.finding], (
        "a slate row records a cut"
    )


def test_no_video_prints_in_a_brief_block() -> None:
    """A video states no standfirst, so a brief row beside a thumbnail is a hole and a lie.

    The red this pins: r9's Watch pages paired a 306 px still with a brief row, and the 200 px
    the row could not fill opened beside it.
    """
    plan, facts = _paper(_videos())
    built = _built(plan, facts)

    program = _program(built)
    marquee = program[0].items[0]
    for item in _rows(built):
        pictures = [part for part in _parts(item) if part.type == "picture"]
        assert pictures == [], f"a slate row drew a thumbnail: {item.item_id}"
    assert all(part.w_px != 306 for part in _parts(marquee) if part.type == "picture")


def test_every_program_row_spans_the_measure() -> None:
    """One cell the width of the page: no neighbour to fall short beside it, no hole."""
    plan, facts = _paper(_videos())
    built = _built(plan, facts)

    rows = _rows(built)
    marquee = _program(built)[0].items[0]
    # Every video the desk owns prints once: the marquee, then one row each, in rank order.
    assert [item.item_id for item in (marquee, *rows)] == ["v1", "v2", "v3", "v4", "v5"]
    for item in rows:
        rules = [part for part in _parts(item) if part.type == "rule"]
        assert rules, f"the row states no rule: {item.item_id}"
        assert {part.w_px for part in rules} == {WIDTH}, (
            f"the row is not at the measure: {item.item_id}"
        )
        widest = max(part.w_px for part in _parts(item))
        assert widest == WIDTH


@pytest.mark.parametrize("shape", ["refused", "portrait"])
def test_a_still_the_page_cannot_draw_takes_the_type_marquee(shape: str) -> None:
    """Never demote the top pick to show someone else's picture, and never take the page.

    A still the pipeline refuses cannot draw anywhere; a pillarboxed vertical short would draw
    taller than it is wide and take the page. Both print the title in display type instead.
    """
    picture = _still(missing=True) if shape == "refused" else _still(px_w=900, px_h=1600)
    videos = _videos()
    videos["v1"] = videos["v1"].model_copy(update={"picture": picture})
    assert marquee_block(videos["v1"]) == TYPE_BLOCK
    assert MARQUEE_ASPECT > 900 / 1600

    plan, facts = _paper(videos)
    built = _built(plan, facts)
    program = _program(built)
    leading = program[0].items
    assert [item.item_id for item in leading] == ["v1"]
    parts = _parts(leading[0])
    assert [part for part in parts if part.type == "picture"] == []
    assert any(part.type == "text" and part.size_px == 38 for part in parts), (
        "the type marquee's title is not set at display size"
    )
    # The rest of the program is untouched: the rank 1 is not demoted into the slate.
    assert [item.item_id for item in _rows(built)] == ["v2", "v3", "v4", "v5"]


def test_the_edition_stages_one_page_and_never_the_back_cover() -> None:
    """The marquee's page is drawn on the Look's ground: one per edition, never the last.

    A stock page beside the back cover reads as a second cover, so a desk that closes the
    paper stages nothing. Only the program's stage is read here: the lead's own page is drawn
    on the look's ground by the style's `lead` section rule, which is the body's opener and
    not the Screening Room's.
    """
    plan, facts = _paper(_videos())
    staged = [one for one in _built(plan, facts) if one.stock and one.section_id == "watch_grid"]
    # L2.9: the desk's row states its stock, so the marquee and the slate that continues it
    # print on the desk's own ground (the 1 Dec cream continuation pages were the defect).
    assert len(staged) == 2, "the marquee and its continuation both print on the desk's stock"
    marquee = [one for one in staged if any(item.item_id == "v1" for item in one.items)]
    assert len(marquee) == 1 and marquee[0].starts_page, "the marquee does not open a page"
    assert marquee[0].desk_id == "watching"

    closing_plan, closing_facts = _paper(_videos(), after=False)
    closing = _built(closing_plan, closing_facts)
    assert [one for one in closing if one.stock and one.section_id == "watch_grid"] == []
    # The program still prints: the stage is the one thing the paper's last desk gives up.
    assert [one.section_id for one in closing if one.desk_id == "watching"] == [
        "watch_grid",
        "watch_grid",
    ]
