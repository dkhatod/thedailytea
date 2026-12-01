"""The edition as sections: page kit §7.2's list, before anything is poured.

Checks: lead first, features once, notes ordered, and only unused items in the rundown.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.common import BlockKind
from app.curated.contracts.editorial import EditorialPlan
from app.curated.flow import sections
from app.curated.flow.errors import FlowError
from app.curated.flow.pieces import body_items
from app.curated.flow.section_types import Section
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_editor_fixtures import drawn_picture
from tests.curated_fixture import EDITIONS, load_editions, load_facts

#: The seven fixture editions, by the baseline's names, in a fixed order.
KEYS = sorted(EDITIONS)


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in load_style().fonts.values()}


def _plan(edition: str) -> EditorialPlan:
    return next(p for p in load_editions() if p.edition_id == EDITIONS[edition])


def build(edition: str = "reading") -> list[Section]:
    """The edition's sections in the a4 frame: 646 px of content, two 306 px columns."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    return sections.build(
        style,
        _plan(edition),
        load_facts(),
        cuts(),
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
    )


def test_a_rundown_edition_builds_only_its_rundown() -> None:
    """§8.0: a rundown edition has no lead, so its sections are the rundown and nothing else.

    The builder must not reach for a lead it does not have, and every item prints once as a
    rundown row whose head names its group. The fixture states such a plan, so this runs
    without the private corpus.
    """
    plan = next(e for e in load_editions() if e.edition_id.endswith("-rundown"))
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    built = sections.build(
        style,
        plan,
        load_facts(),
        cuts(),
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
    )
    assert [section.name for section in built] == ["rundown"], [s.name for s in built]
    assert built[0].groups, "the rundown holds the day's groups"
    assert sum(len(group.rows) for group in built[0].groups) == plan.counts.rundown


@pytest.mark.parametrize("edition", KEYS)
def test_every_edition_builds_with_the_lead_first(edition: str) -> None:
    """§7.2: the lead's section opens the edition and takes the stock page."""
    built = build(edition)
    assert built, edition
    assert built[0].name == "lead"
    assert built[0].starts_page is True
    assert built[0].stock is True
    assert built[0].features == (_plan(edition).lead,)


@pytest.mark.parametrize("edition", KEYS)
def test_every_feature_prints_in_exactly_one_section(edition: str) -> None:
    """No feature is lost and none prints twice: the section list is a partition."""
    built = build(edition)
    printed = [item for section in built for item in section.features]
    assert sorted(printed) == sorted(f.item_id for f in _plan(edition).features)


@pytest.mark.parametrize("edition", KEYS)
def test_no_reason_note_prints_on_a_page_and_the_reasons_stay_in_the_plan(
    edition: str,
) -> None:
    """§5: a page prints no note; a reason lives in the editorial plan, behind a tap.

    The owner's decision of 16 November 2026: reasons are not printed on pages any more. The
    paper still states them — one structured reason on the feature it explains, which is what
    the reader shows — so this reads the plan, not the pages, and proves the pages are clean.
    """
    built = build(edition)
    assert not [part for section in built for part in section.head if part.note_n is not None]
    assert not [item for section in built for item in section.items if item.note_n is not None]
    reasons = [reason for feature in _plan(edition).features for reason in feature.reasons]
    assert reasons, "the edition's features state their reasons"
    assert all(reason.code and reason.kind for reason in reasons)


@pytest.mark.parametrize("edition", ["heavy", "watching"])
def test_a_notice_s_head_states_the_marks_of_its_series(edition: str) -> None:
    """§5, "previously": a row of marks, one an episode, filled up to this one.

    The row is a `marks` part, which drew a blank rule until the plan could state its
    counts: the reader needs both the filled marks and the total, and they come from the
    episode's facts, never from a style (the owner's decision of 15 November).
    """
    from app.curated.flow.block_layout import render
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.furniture.words import previously_words
    from app.curated.flow.pieces import item_words

    facts = load_facts()
    episode = next(it for it in facts.values() if it.episode is not None and it.of is not None)
    style = load_style()
    block = style.sections["notices"].head_blocks.get(episode.kind, "notice-episode")
    parts = render(
        style,
        block,
        BlockContext(
            values={**item_words(style, episode), **previously_words(style, episode, [])},
            item=episode,
        ),
        646,
        cuts(),
    )
    marks = next(part for part in parts if part.type == "marks")
    assert (marks.marks_filled, marks.marks_of) == (episode.episode, episode.of)

    # And the plan a composed edition prints carries the same two numbers.
    from app.curated.flow import compose

    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    plan = compose(style=style, plan=plan_ed, facts=facts, frame_id="a4")
    drawn = [p for page in plan.pages for p in page.primitives if p.type == "marks"]
    assert drawn, f"{edition}: no page draws a marks row"
    assert all(
        p.marks_filled is not None and p.marks_of is not None and p.marks_filled <= p.marks_of
        for p in drawn
    ), [(p.marks_filled, p.marks_of) for p in drawn]


@pytest.mark.parametrize("edition", KEYS)
def _row_style(shape: str):
    """The magazine's style with the row an unsized picture of any kind takes (§5a)."""
    from app.curated.contracts.style import PictureStretch

    style = load_style()
    return style.model_copy(
        update={
            "picture_stretch": [
                one for one in style.picture_stretch if one.picture_kind != "unspecified"
            ]
            + [PictureStretch(picture_kind="unspecified", shrink=0.6, grow=1.6, aspect=shape)]
        }
    )


def _unsized(item: Any) -> Any:
    """The item's own picture with nothing stated about its shape (a real feed's picture)."""
    assert item.picture is not None
    bare = item.picture.model_copy(update={"aspect": None, "px_w": None, "px_h": None})
    return item.model_copy(update={"picture": bare})


def test_an_unsized_picture_takes_its_style_shape_where_a_block_is_chosen() -> None:
    """§5a: every path that asks a picture's shape asks the style, not the facts alone.

    The lead's head block is chosen by the picture's shape (`flow.js`'s `leadHead`: a tall
    picture narrows the head). A picture whose facts state nothing must be read at the style's
    shape, or the opener picks the wide block for a picture the page draws 3:2 (or tall).
    """
    from app.curated.flow.leadhead import lead_block

    style = _row_style("2:3")
    pictured = next(item for item in load_facts().values() if item.picture is not None)
    assert lead_block(style, _unsized(pictured), "lead-head") == "lead-head-tall"


def test_an_unsized_notice_is_arranged_by_its_style_shape() -> None:
    """§7.4: a run of notices is arranged by picture shape, and the style states the shape.

    A notice whose facts state no aspect used to count as `none` (no picture shape at all), so
    a run mixed shapes that print the same. With the style's row the run sees what the page
    draws: 3:2 is a wide picture, so it pairs with wide ones.
    """
    from app.curated.flow.notices import _shape as notice_shape

    style = _row_style("3:2")
    pictured = next(item for item in load_facts().values() if item.picture is not None)
    assert notice_shape(style, _unsized(pictured)) == "wide"


@pytest.mark.parametrize("edition", KEYS)
def test_a_pairing_names_each_paired_item_on_its_own_row(edition: str) -> None:
    """§5, `flow.js`'s `data-pairing-id`: every row a pairing prints names the item it is.

    A pairing line is not one thing: it is a heading and one row per paired item, and the
    reference stamps each row with the item's id so a reader can open the article. Our block
    prints the rows, so each row's parts carry that item's id (`Part.line_ids`).
    """
    facts = load_facts()
    pairings = list(_plan(edition).pairings)
    checked = 0
    for section in build(edition):
        for item in section.items:
            if not (item.group_id or "").startswith("pairing:"):
                continue
            pairing = next(one for one in pairings if f"pairing:{one.feature_id}" == item.group_id)
            titles = {facts[item_id].title: item_id for item_id in pairing.item_ids}
            named = {
                title: part.line_ids[0]
                for part in item.parts
                if part.line_ids
                and (title := " ".join(line.text for line in part.lines).strip()) in titles
            }
            assert named == titles, (edition, pairing.feature_id, named, titles)
            checked += 1
    assert checked or not pairings, f"{edition}: {len(pairings)} pairings, none printed"


def test_a_pair_cell_prints_the_kind_s_cell_block_when_the_style_has_one() -> None:
    """§7.4, `flow.js`'s `card`: a pair cell is half a wide head, so it has its own block.

    The wide head draws the picture beside the words; in a 306 px cell that row leaves the
    words too narrow (C's typesetter cut a word at 34 px). The style names the cell
    `<head>-cell` - wide art above the title, tall art beside it - and the pair uses it; a
    style with no cell block keeps the head block, so an older style still composes.
    """
    from app.curated.flow import notices

    style = load_style()
    plan = _plan("watching")
    feature = next(
        one
        for one in plan.features
        if load_facts()[one.item_id].body == [] and load_facts()[one.item_id].picture is not None
    )
    item = load_facts()[feature.item_id]
    head = notices._block(style, item)
    assert f"{head}-cell" in style.blocks, f"the style prints no {head}-cell"
    assert notices._cell_block(style, item) == f"{head}-cell"
    without = style.model_copy(
        update={
            "blocks": {
                name: block for name, block in style.blocks.items() if name != f"{head}-cell"
            }
        }
    )
    assert notices._cell_block(without, item) == head, "an older style still composes"


def test_a_pairing_line_that_does_not_print_is_stated_by_the_plan() -> None:
    """§8.0 and set 22's census: the build says which pairing lines the paper prints.

    The heavy fixture plans six pairing lines and the paper prints three: the lead's cover
    cannot hold its pairing, so its items return to the rundown (§8.0). Until this set the
    plan kept all six and said nothing about the three that never printed, so a reader of the
    plan could not tell a printed line from a returned one (B1b-2's finding,
    `flow/feature_sections.py:176-200`). The build now states one `pairing.returned` reason per
    returned pairing -- naming the feature and its items -- and those items print as ordinary
    rows and never as a pairing line.
    """
    plan = _plan("heavy")
    sections = build("heavy")
    returned = [one for one in sections.pairing_returns if one.code == "pairing.returned"]
    assert len(returned) == 3, [one.params for one in returned]
    said = {str(one.params["feature"]) for one in returned}
    assert said <= {pairing.feature_id for pairing in plan.pairings}
    assert len({pairing.feature_id for pairing in plan.pairings} - said) == 3
    rows = {
        item.item_id
        for section in sections
        for group in (section.groups or ())
        for item in group.rows
        if item.item_id
    }
    printed_lines = {
        item.item_id
        for section in sections
        for item in section.items
        if item.item_id and (item.group_id or "").startswith("pairing")
    }
    for one in returned:
        items = str(one.params["items"]).split(",")
        assert items and items[0], one.params
        for item_id in items:
            assert item_id in rows, (item_id, sorted(rows))
            assert item_id not in printed_lines, (item_id, sorted(printed_lines))


@pytest.mark.parametrize("edition", KEYS)
def test_the_rundown_holds_only_what_nothing_else_prints(edition: str) -> None:
    """§7.3: the rundown rows are the items no feature and no pairing line prints.

    The reading is what PRINTS: on the heavy day the plan pairs six items and the paper
    prints three pairing lines, so three print as rundown rows (the lead's own pairing
    returns to the rundown, §8.0). That divergence — `plan.pairings` outliving its printed
    line, `plan.rundown` not naming the returned item — is a defect to open, not a rule.
    """
    plan = _plan(edition)
    built = build(edition)
    run = next((section for section in built if section.name == "rundown"), None)
    left = {item for group in plan.rundown for item in group.item_ids}
    assert run is not None or not left, f"{edition}: the rundown is missing"
    rows = (
        {item.item_id for group in run.groups for item in group.rows if item.item_id}
        if run
        else set()
    )
    features = {feature.item_id for feature in plan.features}
    # A pairing line that prints carries its item once, on the feature's page.
    printed = {
        i.item_id
        for section in built
        for i in section.items
        if i.item_id and (i.group_id or "").startswith("pairing")
    }
    assert not features & rows and not printed & rows
    if run is not None:
        assert len(rows) == sum(1 for group in run.groups for i in group.rows if i.item_id), (
            f"{edition}: a rundown row prints twice"
        )
        assert run.head_of is not None and run.head_of(len(rows)), "the section counts its rows"


def test_a_section_that_has_no_rule_is_refused() -> None:
    """A style that cannot say where an item goes must fail, not guess a section."""
    style = load_style().model_copy(update={"section_rules": []})
    with pytest.raises(FlowError, match="section rule"):
        sections.build(
            style,
            _plan("reading"),
            load_facts(),
            cuts(),
            frame_width=646,
            column_width=306,
        )


def test_a_notice_run_is_arranged_before_it_is_placed() -> None:
    """§7.4: an odd run opens with a feature notice, and the rest go in pairs."""
    built = build("watching")
    names = [section.name for section in built]
    assert "notices" in names
    notices = [section for section in built if section.name == "notices"]
    assert all(len(section.features) in (1, 2) for section in notices)


def test_the_mixed_stream_holds_short_full_articles() -> None:
    """§7.2: a short full article pours into the mixed stream, and only once."""
    built = build("weekend")
    mixed = [section for section in built if section.name == "mixed"]
    assert mixed, [section.name for section in built]
    printed = [item for section in mixed for item in section.features]
    assert len(printed) == len(set(printed)), "an item pours into the mixed stream twice"
    assert printed, printed


def _items(section: Section) -> list[Any]:
    return list(section.items)


@pytest.mark.parametrize("edition", KEYS)
def test_a_feature_s_notes_keep_their_last_lines(edition: str) -> None:
    """§7.3: the last two lines of a feature and its notes stay together, and the notes
    open with 12 px of space (flow.js's `withNotes`).

    The note itself may end a column. The line it belongs to keeps it, and carries the
    `tie` that lets the notes open the second column but never a page.
    """
    for section in build(edition):
        items = _items(section)
        if not any(item.kind == "line" for item in items):
            continue  # a notice or an album prints its notes inside its card, not in a column
        notes = [index for index, item in enumerate(items) if item.note_n is not None]
        if notes and section.name == "lead":
            check_lead_notes(section, notes)
            continue
        for first in notes:
            if first >= 2 and items[first - 2].note_n is not None:
                continue  # the second note of a group: the first one proved the rule
            count = _run_length(items, first)
            assert items[first - 1].kind == "gap", f"{section.name}: a note with no gap above it"
            assert items[first - 1].height_px == 12, section.name
            last = first - 2
            last_item = items[last]
            assert last_item.kind in ("line", "box"), (
                f"{section.name}: a note follows a {last_item.kind}"
            )
            tied = last - 1 if last_item.kind == "line" and last_item.first_line > 0 else last
            assert items[tied].tie is True, (
                f"{section.name}: {items[tied].item_id} does not tie its notes"
            )
            assert items[tied].keep_with == (last - tied) + count, (
                f"{section.name}: keeps {items[tied].keep_with} of {count} notes"
            )


def check_lead_notes(section: Any, notes: list[int]) -> None:
    """§7.2: the lead's notes stand at its head, so they print on the page its head opens."""
    assert notes == list(range(notes[0], notes[0] + 2 * len(notes), 2)), (
        f"lead: notes at {notes}, expected the first items of the stream"
    )
    assert notes[0] == 1, f"lead: the stream opens with a gap, then the first note (at {notes[0]})"


def _run_length(items: list[Any], first: int) -> int:
    """How many notes stand in the group that starts at `first`: a gap, then a note, each."""
    count = 0
    index = first
    while index < len(items) and items[index].note_n is not None:
        count += 1
        index += 2
    return count


@pytest.mark.parametrize("edition", KEYS)
def test_a_mixed_feature_opens_with_its_card(edition: str) -> None:
    """§7.2: a short article or a preview opens with its picture, title, credit and deck.

    `flow.js`'s `featureItems` puts `card` first, keeping the first line of its text with
    it; the words are here because no head spans for them in the mixed stream.
    """
    for section in build(edition):
        if section.name != "mixed":
            continue
        for feature in section.features:
            items = _items(section)
            first = _card_index(section, feature)
            card = items[first]
            assert card.keep_with == _title_block_keep(), feature
            assert any(part.type == "picture" for part in card.parts) or _no_picture(
                edition, feature
            ), f"{feature}: the card prints no picture"
            assert items[first + 1].kind == "gap", f"{feature}: the card is not followed by a gap"


@pytest.mark.parametrize("edition", KEYS)
def test_a_full_article_opens_with_its_picture_at_the_column_width(edition: str) -> None:
    """§7.2: an article printed in full opens its stream with its picture, then 12 px."""
    for section in build(edition):
        if section.name != "article":
            continue
        feature = section.features[0]
        if load_facts()[feature].picture is None:
            continue  # an article with no picture opens at its body, as flow.js does
        items = _items(section)
        card = items[0]
        assert card.group_id == "card", f"{feature}: the stream opens with {card.group_id}"
        assert any(part.type == "picture" for part in card.parts), feature
        assert card.height_px == _column_picture_height(feature), feature
        assert items[1].kind == "gap" and items[1].height_px == 12, feature


def test_a_body_code_block_prints_as_body_text() -> None:
    """A real article's body can hold a `code` block: it prints, it never refuses the paper.

    DK0368's paper failed to compose because `pieces.body_items` poured four kinds and a real
    article carried a fifth. A code block is text: it prints at the measure in the style's own
    `code` role, broken at spaces and never cut.
    """
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    facts = next(iter(load_facts().values()))
    item = facts.model_copy(
        update={
            "body": [
                BodyBlock(kind="paragraph", text="Before the snippet."),
                BodyBlock(
                    kind="code", text="curl -X POST https://example.test/v1/items --data '{}'"
                ),
                BodyBlock(kind="paragraph", text="After the snippet."),
            ]
        }
    )
    poured = body_items(style, item, cuts(), 306)
    first = next(
        one for one in poured if one.lines and one.lines[0].text.startswith("curl -X POST")
    )
    assert first.kind == "line"
    assert first.group_id == "body:1"
    assert first.size_px == style.types["code"].size_px
    assert first.line_px == style.types["code"].line_px


@pytest.mark.parametrize("kind", ["paragraph", "heading", "quote", "list", "image", "code"])
def test_every_body_kind_the_facts_can_build_is_poured(kind: BlockKind) -> None:
    """Every kind the facts contract states pours: a new kind can never refuse a real paper.

    The facts' `BlockKind` is the list the adapters can produce; the flow must print each one
    (or, for a kind the style does not describe, print its words as body text and record a
    structured reason - never raise). This is the test DK0368's failure asked for.
    """
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    facts = next(iter(load_facts().values()))
    block = BodyBlock(
        kind=kind,
        text="some words" if kind != "image" else "",
        level=2 if kind == "heading" else None,
        items=["one", "two"] if kind == "list" else [],
        picture=drawn_picture(url="https://example.test/a.jpg", aspect="3:2", unsized=True)
        if kind == "image"
        else None,
    )
    poured = body_items(style, facts.model_copy(update={"body": [block]}), cuts(), 306)
    assert poured, f"the {kind} block printed nothing"


def test_a_body_kind_the_style_cannot_print_keeps_its_words() -> None:
    """A block kind the style describes no block for prints its words and says why.

    The engine may not lose what a source wrote and may not refuse the paper: the words print
    in the body face and the page records a structured reason (`fit.block_kind_not_poured`),
    so a kind added to the facts tomorrow is visible instead of fatal.
    """
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    facts = next(iter(load_facts().values()))
    unpoured = style.model_copy(
        update={"body_blocks": {**style.body_blocks, "statement": "body-block"}}
    )
    # A kind the style maps to no block at all: drop one mapping and pour that kind.
    del unpoured.body_blocks["code"]
    poured = body_items(
        unpoured,
        facts.model_copy(update={"body": [BodyBlock(kind="code", text="printf hello")]}),
        cuts(),
        306,
    )
    assert poured, "the words print rather than refuse the paper"
    findings = [item.finding for item in poured if item.finding is not None]
    assert findings and findings[0].code == "fit.block_kind_not_poured", findings
    assert findings[0].params["kind"] == "code"


def test_a_body_picture_is_poured_at_the_column_width() -> None:
    """§5a, "In a column": an article's own picture is the column's width, at its aspect.

    A real day's body carries images (28 of 120 stated no size at all), and the pour refused
    the block: the owner cannot judge a design on a refused day. The picture is one column
    item, its height the aspect the facts state (or the pixels, when they state those).
    """
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    facts = next(iter(load_facts().values()))
    body = [
        BodyBlock(kind="paragraph", text="One line of body before the picture." * 3),
        BodyBlock(
            kind="image",
            picture=drawn_picture(url="https://example.test/a.jpg", aspect="3:2", unsized=True),
        ),
        BodyBlock(kind="paragraph", text="And a line after it."),
    ]
    item = facts.model_copy(update={"body": body})
    poured = body_items(style, item, cuts(), 306)
    picture = next(one for one in poured if any(part.type == "picture" for part in one.parts))
    assert picture.height_px == round(306 * 2 / 3), picture.height_px
    assert picture.item_id == item.item_id
    # The picture keeps its block index, but its words are a caption atom, not
    # a body atom: only `body:` prose enters the cut's printed minutes
    # (ADR-0088 amendment 13 §5).
    assert picture.group_id == "caption:1", "the block's own caption"


def test_a_body_picture_with_no_aspect_takes_its_kind_s_style_shape() -> None:
    """§5a, the owner's decision of 16 November: an unsized picture prints at its style shape.

    The facts keep `px_w`/`px_h` when ingest measured the image and no aspect string; a
    picture that states neither takes the shape the style gives its kind, and the row for an
    unstated kind is the last word before the engine's own square. A real day's body holds
    pictures nobody sized, and refusing them is refusing the day.
    """
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    facts = next(iter(load_facts().values()))
    pixels = facts.model_copy(
        update={
            "body": [
                BodyBlock(
                    kind="image",
                    picture=drawn_picture(url="https://example.test/b.jpg", aspect="4:3"),
                )
            ]
        }
    )
    shapeless = drawn_picture(url="https://example.test/c.jpg", unsized=True, aspect=None)
    unsized = facts.model_copy(update={"body": [BodyBlock(kind="image", picture=shapeless)]})
    measured = next(one for one in body_items(style, pixels, cuts(), 306) if one.parts)
    assert measured.height_px == round(306 * 600 / 800)

    # The style states the shape an unstated picture of a kind gets; a row for an unstated
    # kind covers the rest, and a style with no such row prints square.
    from app.curated.contracts.style import PictureStretch

    stated = style.model_copy(
        update={
            "picture_stretch": [
                *style.picture_stretch,
                PictureStretch(picture_kind="unspecified", shrink=0.6, grow=1.6, aspect="3:2"),
            ]
        }
    )
    shaped = next(one for one in body_items(stated, unsized, cuts(), 306) if one.parts)
    bare = style.model_copy(
        update={
            "picture_stretch": [
                one for one in style.picture_stretch if one.picture_kind != "unspecified"
            ]
        }
    )
    square = next(one for one in body_items(bare, unsized, cuts(), 306) if one.parts)
    assert shaped.height_px == round(306 * 2 / 3), "the style's row for an unstated picture"
    assert square.height_px == 306, "a style with no row prints square"


def test_a_body_picture_carries_its_source() -> None:
    """The reader draws the real image, so the plan names where it comes from.

    A picture primitive's `src` is the image's url: the page's box is law and the reader
    fits the picture inside it (`object-fit: cover`), so the plan states the box and the url.
    """
    from app.curated.contracts.facts import BodyBlock
    from app.curated.flow.write import item_primitives

    style = load_style()
    facts = next(iter(load_facts().values()))
    item = facts.model_copy(
        update={
            "body": [
                BodyBlock(
                    kind="image",
                    picture=drawn_picture(url="https://example.test/a.jpg", aspect="3:2"),
                )
            ]
        }
    )
    picture = next(one for one in body_items(style, item, cuts(), 306) if one.parts)
    primitives, _ = item_primitives(picture, 74, 107, 306)
    drawn = next(one for one in primitives if one.type == "picture")
    assert drawn.src == "https://example.test/a.jpg"


def _at(items: Any, prefix: str) -> int:
    """The index of the first item whose line starts with `prefix`."""
    return next(
        index
        for index, one in enumerate(items)
        if one.lines and one.lines[0].text.startswith(prefix)
    )


def test_a_body_list_prints_its_items_as_lines() -> None:
    """§5, `list`: a real day's body holds lists, and the paper prints what a source wrote.

    The reference drops a list (its `bodyItems` reads paragraphs, headings and quotes only);
    the engine may not, because the owner then reads a day with a hole in it. A list prints
    its items one under another at the body size, 6 px apart, under a 12 px gap, and its
    lines can break between columns like a paragraph's.
    """
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    facts = next(iter(load_facts().values()))
    item = facts.model_copy(
        update={
            "body": [
                BodyBlock(kind="paragraph", text="Before the list."),
                BodyBlock(kind="list", items=["The first thing.", "The second thing."]),
                BodyBlock(kind="paragraph", text="After the list."),
            ]
        }
    )
    poured = body_items(style, item, cuts(), 306)
    first = _at(poured, "The first")
    assert poured[first].group_id == "body:1"
    # Re-pinned by the token sheet (D5): a body line is the sheet's 18/27 (was 15/24).
    assert poured[first].kind == "line" and poured[first].height_px == 27
    second = _at(poured, "The second")
    assert poured[second].group_id == "body:1"
    assert poured[second - 1].kind == "gap" and poured[second - 1].height_px == 6


def _card_index(section: Any, feature: str) -> int:
    """Where a mixed feature's card stands: the last card before the feature's first line."""
    items = _items(section)
    first = next(
        index
        for index, item in enumerate(items)
        if item.item_id == feature and item.group_id == "body:0"
    )
    cards = [index for index in range(first) if items[index].group_id == "card"]
    assert cards, f"{feature}: no card opens its stream"
    return cards[-1]


def _title_block_keep() -> int:
    """The keep the style gives a title block in a column (§7.3: its first two lines)."""
    return next(rule.keep_with for rule in load_style().column_items if rule.item == "title_block")


def test_a_body_heading_that_repeats_the_title_is_not_printed_twice() -> None:
    """The same story does not print its title twice on one spread (r9 p15).

    The owner saw 'The Secret ThinkPad Powerbutton Code to Bring Dead Laptops Back to Life'
    twice: once as the preview card's title, and again as the item's own opening body heading
    — the H1 the source's article repeats, with the publication year dropped and the case
    folded. The card already printed the title, so the heading is not set a second time. The
    item's body still prints from its first paragraph, and nothing else is lost.
    """
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    base = next(iter(load_facts().values()))
    item = base.model_copy(
        update={
            "title": "The Secret ThinkPad Powerbutton Code to Bring Dead Laptops (2007)",
            "body": [
                BodyBlock(
                    kind="heading",
                    text="The Secret Thinkpad Powerbutton Code To Bring Dead Laptops",
                    level=1,
                ),
                BodyBlock(kind="paragraph", text="Two months ago, I got a new laptop."),
            ],
        }
    )
    poured = body_items(style, item, cuts(), 306)
    assert not [one for one in poured if one.role == "heading"], (
        "the body heading repeats the title the card already printed"
    )
    printed = [" ".join(line.text for line in one.lines) for one in poured if one.lines]
    assert printed and printed[0].startswith("Two months ago")


def test_a_body_heading_that_says_something_else_still_prints() -> None:
    """Only the repeat goes: a subhead the source wrote is a word the paper prints."""
    from app.curated.contracts.facts import BodyBlock

    style = load_style()
    base = next(iter(load_facts().values()))
    item = base.model_copy(
        update={
            "title": "The Secret ThinkPad Powerbutton Code to Bring Dead Laptops (2007)",
            "body": [
                BodyBlock(kind="heading", text="The power button incantation", level=1),
                BodyBlock(kind="paragraph", text="Two months ago, I got a new laptop."),
            ],
        }
    )
    poured = body_items(style, item, cuts(), 306)
    assert [one for one in poured if one.role == "heading"], "the subhead still prints"


def _no_picture(edition: str, feature: str) -> bool:
    """True when the item has no picture, so its card is words alone."""
    return load_facts()[feature].picture is None


def _column_picture_height(feature: str) -> int:
    """The column width at the picture's own aspect: flow.js measures the box that way."""
    facts = load_facts()[feature]
    picture = facts.picture
    assert picture is not None and picture.aspect is not None, feature
    across, down = (int(side) for side in picture.aspect.split(":"))
    return round(306 * down / across)
