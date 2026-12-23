"""A plate replaces a body image without losing the author's reading order."""

from dataclasses import replace

import pytest

from app.curated.contracts.facts import BodyBlock
from app.curated.flow.column_items import body_items
from app.curated.flow.immersive_plate import offer_plate
from app.curated.flow.section_types import Section
from tests.test_curated_page_end import CUTS, STYLE, _tail_after_a_break


@pytest.mark.parametrize("story", ["turn", "another-source"])
def test_a_body_picture_can_be_offered_as_a_spanning_plate(story: str) -> None:
    facts, _ = _tail_after_a_break()
    facts = facts.model_copy(
        update={
            "item_id": story,
            "body": (*facts.body, BodyBlock(kind="paragraph", text="The final turn.", words=3)),
        }
    )
    items = tuple(body_items(STYLE, facts, CUTS, 306))
    section = Section(name="read", section_id="news", items=items, features=(story,))
    sections = offer_plate((section,), {story: facts}, STYLE, CUTS, story, 4, 646, 900)
    assert len(sections) == 3
    before, plate, after = sections
    assert before.items == items[: next(i for i, item in enumerate(items) if item.block_index == 4)]
    assert plate.width_px == 646 and plate.air and plate.starts_page
    assert len(plate.items) == 1 and plate.items[0].block_index == 4
    assert plate.items[0].parts[0].w_px == 646
    assert (
        after.items == items[next(i for i, item in enumerate(items) if item.block_index == 4) + 1 :]
    )
    assert all(item.block_index != 4 for item in (*before.items, *after.items))


def test_a_plate_that_cannot_fit_is_refused_without_changing_the_stream() -> None:
    facts, _ = _tail_after_a_break()
    items = tuple(body_items(STYLE, facts, CUTS, 306))
    section = Section(name="read", section_id="news", items=items, features=(facts.item_id,))
    assert offer_plate(
        (section,), {facts.item_id: facts}, STYLE, CUTS, facts.item_id, 4, 646, 100
    ) == (section,)
    assert offer_plate(
        (replace(section, items=items[:-1]),),
        {facts.item_id: facts},
        STYLE,
        CUTS,
        facts.item_id,
        4,
        646,
        900,
    ) == (replace(section, items=items[:-1]),)


def test_pour_places_the_plate_between_the_authors_words() -> None:
    from app.curated.flow.plan_assemble import Edition
    from app.curated.flow.pour.pour import pour

    facts, _ = _tail_after_a_break()
    facts = facts.model_copy(
        update={"body": (*facts.body, BodyBlock(kind="paragraph", text="The final turn.", words=3))}
    )
    section = Section(
        name="read",
        section_id="news",
        items=tuple(body_items(STYLE, facts, CUTS, 306)),
        features=(facts.item_id,),
    )
    frame = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
    sections = offer_plate(
        (section,),
        {facts.item_id: facts},
        STYLE,
        CUTS,
        facts.item_id,
        4,
        frame.content_px,
        frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
    )
    result = pour(
        sections,
        style=STYLE,
        frame=frame,
        cuts=CUTS,
        edition=Edition("test", "news", facts.item_id),
        offset=0,
    )
    ink = [
        part for page in result.pages for part in page.primitives if part.item_id == facts.item_id
    ]
    photo = next(i for i, part in enumerate(ink) if part.type == "picture")
    assert any(part.block_index == 3 for part in ink[:photo])
    assert any(part.block_index == 5 for part in ink[photo + 1 :])
    assert ink[photo].w_px == frame.content_px
    assert len([part for part in ink if part.type == "picture"]) == 1
    plate_page = next(
        page for page in result.pages if any(part.type == "picture" for part in page.primitives)
    )
    assert not any(part.role == "body" for part in plate_page.primitives)


def test_book_draws_an_explicit_plate_candidate() -> None:
    from app.curated.contracts.facts import BodyBlock
    from app.curated.flow import book
    from app.curated.flow.choices import Candidate
    from tests.curated_fixture import EDITIONS, load_editions
    from tests.curated_picture_fixtures import drawn_picture
    from tests.test_curated_scale import facts as fixture_facts
    from tests.test_curated_scale import frame, style

    editorial = next(e for e in load_editions() if e.edition_id == EDITIONS["morning"])
    story = fixture_facts()[editorial.lead]
    image = BodyBlock(
        kind="image", picture=drawn_picture(url="https://example.test/plate.jpg", aspect="3:2")
    )
    opener = BodyBlock(
        kind="image", picture=drawn_picture(url="https://example.test/opener.jpg", aspect="3:2")
    )
    body = (opener, *story.body[:4], image, *story.body[4:])
    item = story.model_copy(update={"body": body})
    source = {**fixture_facts(), item.item_id: item}
    candidate = Candidate(
        {}, {}, {}, editorial, treatments={"immersive_plate": f"{item.item_id}:5"}
    )
    paper = book._compose_at(
        style(), editorial, source, book.cuts_for(style()), frame(), 0, candidate=candidate
    )
    found = [
        p
        for page in paper.pages
        for p in page.primitives
        if p.type == "picture" and p.src == "https://example.test/plate.jpg" and p.block_index == 5
    ]
    assert len(found) == 1
    assert found[0].w_px == frame().content_px
    assert any(
        reason.code == "layout.immersive_plate" and reason.params["block"] == 5
        for reason in paper.findings
    )


def test_continuation_preserves_its_page_from_unrelated_material() -> None:
    from app.curated.flow.plan_assemble import Edition
    from app.curated.flow.pour.pour import pour

    facts, _ = _tail_after_a_break()
    facts = facts.model_copy(
        update={"body": (*facts.body, BodyBlock(kind="paragraph", text="The final turn.", words=3))}
    )
    own = body_items(STYLE, facts, CUTS, 306)
    other = replace(own[0], item_id="another-story", group_id="body:0")
    items = (*own, other)
    section = Section(
        name="read", section_id="news", items=items, features=(facts.item_id, "another-story")
    )
    frame = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
    sections = offer_plate(
        (section,),
        {facts.item_id: facts},
        STYLE,
        CUTS,
        facts.item_id,
        4,
        frame.content_px,
        frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
    )
    assert len(sections) == 4
    assert sections[2].air and sections[2].items[-1].item_id == facts.item_id
    assert sections[3].items == (other,)
    result = pour(
        sections,
        style=STYLE,
        frame=frame,
        cuts=CUTS,
        edition=Edition("test", "news", facts.item_id),
        offset=0,
    )
    story_page = next(
        page
        for page in result.pages
        if any(part.item_id == facts.item_id and part.block_index == 5 for part in page.primitives)
    )
    assert story_page.air
    assert not any(part.item_id == "another-story" for part in story_page.primitives)
    assert any(part.item_id == "another-story" for page in result.pages for part in page.primitives)


def test_replacing_another_desk_does_not_erase_an_air_page() -> None:
    from app.curated.flow.composition import _replaced
    from tests.test_curated_page_end import _closing_paper, _line

    mark = _line(x_px=74, y_px=300, w_px=306, h_px=27, group="body:4", mark=True)
    other = _line(x_px=74, y_px=150, w_px=306, h_px=27, group="body:2")
    paper = _closing_paper(mark, other)
    page = paper.pages[0].model_copy(update={"air": True, "desk": "reading"})
    paper = paper.model_copy(update={"pages": [page]})
    result = _replaced(paper, [], desk="elsewhere", findings=[])
    assert result.pages[0].air
    assert result.pages[0].primitives == page.primitives
