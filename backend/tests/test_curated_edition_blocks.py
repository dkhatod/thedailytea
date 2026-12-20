"""The two blocks that print a signal the mockup does not show yet: previously and pairing.

Page kit §12.7: the reference is good enough to build from and not finished. §5 fixes the
order of both blocks, and the words are the style's own (`words.json`: `episode.of`,
`episode.part`, `pairing.creator`, `pairing.kind_day`) — never English in a block.

`previously` is the episode's place in its series: a row of marks filled to this episode,
`Episode 8 of 12`, and `Part 7 printed Friday 6 November` from the continuity reason the
editor made. `pairing` is what a feature is followed by: `Also from <creator>`, then one line
a paired item (title, kind, length), printed after the whole feature and never inside it.

Where they sit is the pour's (page kit §7.2, lane A). This file pins the data and the words.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.furniture.page_words import previously_words
from app.curated.flow.measure.block_layout import render
from app.curated.flow.column_items import item_words, length_label
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import load_editions, load_facts


@cache
def style() -> Any:
    return load_style()


@cache
def frame() -> Any:
    return next(a_frame for a_frame in style().frames if a_frame.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


def _followed_episodes() -> list[tuple[Any, Any]]:
    """Every episode the fixture follows: its feature (with its reasons) and its facts."""
    facts = load_facts()
    out = []
    for plan in load_editions():
        for feature in plan.features:
            if any(reason.code == "continuity" for reason in feature.reasons):
                out.append((feature, facts[feature.item_id]))
    return out


def test_a_followed_episode_says_which_part_came_before() -> None:
    """§5: `Episode N of M`, and `Part N printed <date>` from the continuity reason."""
    followed = _followed_episodes()
    assert followed, "the fixture follows at least one series, or this proves nothing"
    for feature, item in followed:
        words = previously_words(style(), item, feature.reasons)
        assert words["episode.of"] == f"Episode {item.episode} of {item.of}", feature.item_id
        reason = next(one for one in feature.reasons if one.code == "continuity")
        assert words["episode.part"] == (
            f"Part {reason.params['prev']} printed {reason.params['prev_date']}"
        ), feature.item_id


def test_an_episode_with_no_printed_part_says_only_where_it_stands() -> None:
    """No continuity reason, no second line: the paper never invents the date it printed."""
    _feature, item = _followed_episodes()[0]
    words = previously_words(style(), item, [])
    assert words["episode.of"].startswith("Episode ")
    assert words["episode.part"] == ""


def _previously(feature: Any, item: Any) -> list[Part]:
    return render(
        style(),
        "previously",
        BlockContext(values=previously_words(style(), item, feature.reasons), item=item),
        frame().columns_px[0],
        cuts(),
    )


def test_the_previously_block_prints_the_marks_then_the_two_lines() -> None:
    """§5's order, and 6 px between the parts: marks, `Episode N of M`, `Part N printed`."""
    feature, item = _followed_episodes()[0]
    parts = _previously(feature, item)
    assert [part.type for part in parts] == ["marks", "text", "text"]
    marks, episode, printed = parts
    assert episode.y_px - (marks.y_px + marks.height_px) == 6
    assert printed.y_px - (episode.y_px + episode.height_px) == 6
    assert "Episode " in episode.lines[0].text
    assert printed.lines[0].text.startswith("Part ")


def test_the_marks_are_the_series_length_and_this_episode_is_the_filled_count() -> None:
    """§5: one mark an episode of the series, filled up to this one.

    The counts are the plan's (`Primitive.marks_filled`/`marks_of`), filled from the item's
    own facts, so the reader draws this many filled marks and the rest open and knows
    nothing about series.
    """
    feature, item = _followed_episodes()[0]
    marks = _previously(feature, item)[0]
    assert (marks.marks_filled, marks.marks_of) == (item.episode, item.of)


def test_a_marks_row_with_no_episode_says_nothing() -> None:
    """An item that is not an episode prints no counts: a row of open marks says nothing."""
    feature, _episode = _followed_episodes()[0]
    article = next(one for one in load_facts().values() if one.of is None)
    marks = _previously(feature, article)[0]
    assert (marks.marks_filled, marks.marks_of) == (None, None)


def test_an_unsized_picture_gets_the_owner_s_3_2() -> None:
    """§5a, the owner's decision of 16 November: a picture with no stated shape prints 3:2.

    A real day's body pictures often state no size at all. The style names the shape an
    unstated picture of a kind gets, and the row for an unstated *kind* is the last word; a
    stated shape always wins.
    """
    from app.curated.contracts.style import UNSPECIFIED_PICTURE

    row = style().stretch_for(UNSPECIFIED_PICTURE)
    assert row is not None, "the style names the shape an unstated picture gets"
    assert row.aspect == "3:2", row.aspect
    assert style().aspect_for(None, None) == "3:2"
    assert style().aspect_for("photograph", None) == "3:2", "no row for the kind states a shape"
    assert style().aspect_for("photograph", "16:9") == "16:9", "a stated shape always wins"


#: The style block a notice of each kind prints in, and the picture width flow.js's `wideHead`
#: gives it: 306 px for a wide picture, 230 for a square one, 200 for a tall one (§5a). The
#: kinds' pictures have one shape each (an episode's key art 2:3, a sleeve 1:1, a still 16:9),
#: so the kind is the shape.
NOTICES = {
    "episode": ("notice-episode", 200),
    "video": ("notice-video", 306),
    "album": ("notice-album", 230),
}


def _notice(kind: str, scale: float = 0.0) -> tuple[list[Part], int]:
    block, base = NOTICES[kind]
    item = next(
        one for one in load_facts().values() if one.kind == kind and one.picture is not None
    )
    parts = render(
        style(),
        block,
        BlockContext(
            values={**item_words(style(), item), **previously_words(style(), item, ())},
            item=item,
            rows=tuple(item.tracks or ()),
            scale=scale,
        ),
        frame().content_px,
        cuts(),
    )
    return parts, base


@pytest.mark.parametrize("kind", NOTICES)
def test_a_notice_s_picture_is_the_width_its_shape_gives_it(kind: str) -> None:
    """§5a, `wideHead`: 306 wide, 230 square, 200 tall — not one number for every kind."""
    parts, base = _notice(kind)
    picture = next(part for part in parts if part.type == "picture")
    assert picture.w_px == base, kind


@pytest.mark.parametrize("kind", NOTICES)
def test_a_notice_s_words_stand_beside_its_picture_not_under_it(kind: str) -> None:
    """flow.js's `wideHead`: `grid-template-columns:<w>px minmax(0,1fr);gap:34px`.

    The words are the left column and the picture the right one (the owner's title-first rule,
    16 November: a title is read first, so a picture never sits left of it in the same row),
    never under it, with the reference's 34 px gutter between them. A row with no shares and a
    34 px gap is that grid on this frame: 646 - 34 = two 306 px columns, which is `.cd-wide`.
    """
    parts, _base = _notice(kind)
    picture = next(part for part in parts if part.type == "picture")
    words = next(part for part in parts if part.type == "text")
    assert words.y_px == picture.y_px, f"{kind}: the words are under the picture, not beside it"
    assert picture.x_px >= words.x_px + words.w_px + 34, kind
    block, _base = NOTICES[kind]
    row = style().blocks[block].primitives[0]
    assert row.gap_px == 34, f"{kind}: {row.gap_px}"


@pytest.mark.parametrize("kind", NOTICES)
def test_a_notice_s_picture_grows_a_step_with_the_edition(kind: str) -> None:
    """flow.js's `wideHead`: the base carries `(1 + 0.15 g)`, inside its own column.

    The row's columns are fixed (646 - 34 = two of 306), so a picture can follow the scale
    only as far as its column allows; a wider one would print over the words.
    """
    column = 306
    _, base = _notice(kind)
    for scale, share in ((1.0, 1.15), (-1.0, 0.85)):
        parts, _base = _notice(kind, scale)
        picture = next(part for part in parts if part.type == "picture")
        assert picture.w_px == min(round(base * share), column), (kind, scale)


def test_a_rundown_s_remainder_prints_one_line_a_source() -> None:
    """The owner's decision (plan §8.0): after the rows, one line a source, `BBC News, 24 more`.

    The line stands in the rundown's own row style — the title face over a rule — so a reader
    reads it as one more row, and it opens the items it counts.
    """
    parts = render(
        style(),
        "rundown-more",
        BlockContext(values={"source.name": "BBC News", "source.count": "24"}),
        frame().columns_px[0],
        cuts(),
    )
    text = " ".join(line.text for part in parts for line in part.lines)
    assert "BBC News, 24 more" in text, text
    assert [part.type for part in parts] == ["text", "rule"]
    rule = parts[1]
    assert rule.y_px - (parts[0].y_px + parts[0].height_px) == 9, "a rule under it, as a row has"


def test_a_video_prints_as_a_watch_block_not_an_article() -> None:
    """Plan §8.0, 16 Nov: an item with no text of its own is a watch, never an article.

    The still large, its length beside the title, the source, one line of the source's own
    description, and the way out — no body columns of description text. The words are passed
    the way the flow passes them; a source's description is its body's first paragraph, which
    `item_words` must carry (asked of A: `item.description`).
    """
    item = next(one for one in load_facts().values() if one.kind == "video")
    description = "SpaceX catches part of Starship rocket on the launch tower"
    parts = render(
        style(),
        "watch",
        BlockContext(
            values={
                **item_words(style(), item),
                "item.description": description,
            },
            item=item,
        ),
        frame().content_px,
        cuts(),
    )
    text = " ".join(line.text for part in parts for line in part.lines)
    assert item.title[:30] in text
    assert item.creator.name in text
    assert "Watch on YouTube" in text
    picture = next(part for part in parts if part.type == "picture")
    assert picture.w_px >= frame().columns_px[0], "the still is large, not a column thumbnail"
    shown = [
        part
        for part in parts
        if part.type == "text" and any(description[:20] in line.text for line in part.lines)
    ]
    assert len(shown) == 1, "one description part, not a body"
    assert len(shown[0].lines) <= 2, "one line of it at most, two on a wide measure"


def test_a_video_lead_prints_on_the_cover_alone() -> None:
    """§8.0, the owner's decision of 16 Nov: a video lead is the cover's, and no body page.

    The cover names it — its title and its source — and the body prints no watch page for it;
    what is left of that lead is its reasons' notes and its pairing line. The `watch` block
    still serves a video that is not the lead, which the style names per section.
    """
    from app.curated.flow import book
    from app.curated.flow.book import cuts_for
    from app.curated.flow.desk_words import head_name
    from app.curated.flow.section_types import SECTION_LEAD
    from app.curated.probes.review import CORPUS, _real_days

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")
    style = load_style()
    watching = next((day for day in _real_days() if day[0].startswith("watching")), None)
    if watching is None:
        pytest.skip("no watching day in the private corpus")
    _name, plan, pool = watching
    facts = {item.item_id: item for item in pool}
    lead_id = plan.lead
    assert lead_id is not None, "the watching day has a lead"
    lead = facts[lead_id]
    assert lead.kind == "video", "watching's lead is the video"
    composed = book.compose(
        style=style, plan=plan, facts=facts, cuts=cuts_for(style), frame_id="a4"
    )
    cover_text = " ".join(line.text for part in composed.pages[0].primitives for line in part.lines)
    assert lead.title[:30] in cover_text, "the cover names the video lead"
    assert lead.creator.name in cover_text, "and its source"
    body = [page for page in composed.pages if page.role == "body"]
    body_text = " ".join(
        line.text for page in body for part in page.primitives for line in part.lines
    )
    assert "Watch on YouTube" not in body_text, "no body page prints a watch page for the lead"
    # A reason is not printed on a page any more (the owner's decision, 16 November): the
    # editorial plan still states the lead's reasons, which is what the reader shows on a tap.
    lead_feature = next(one for one in plan.features if one.item_id == plan.lead)
    assert [reason.code for reason in lead_feature.reasons], "the lead states its reasons"
    assert "Set by" not in body_text, "no page prints a reason note"
    assert head_name(style, style.sections[SECTION_LEAD], lead) == "watch", (
        "the style still names the watch head for the lead"
    )
    notices = style.sections["notices"]
    video = next(one for one in facts.values() if one.kind == "video" and one.item_id != plan.lead)
    assert head_name(style, notices, video) == "watch", "a video that is not the lead is a watch"


def test_a_rundown_row_with_an_excerpt_prints_the_source_s_words_under_the_title() -> None:
    """The rundown edition's row (§8.0): the source's own words, one line, in the deck face.

    The words are the fact's deck — the source's own sentence — never a summary the engine
    wrote. An item whose source stated no deck prints the row without the line.
    """
    item = next(one for one in load_facts().values() if one.deck)
    deck_text = item.deck
    assert deck_text is not None, "the item was chosen for its deck"
    plain = render(
        style(),
        "rundown-row",
        BlockContext(values=item_words(style(), item), item=item),
        frame().columns_px[0],
        cuts(),
    )
    excerpt = render(
        style(),
        "rundown-row-excerpt",
        BlockContext(values=item_words(style(), item), item=item),
        frame().columns_px[0],
        cuts(),
    )
    plain_text = " ".join(line.text for part in plain for line in part.lines)
    excerpt_text = " ".join(line.text for part in excerpt for line in part.lines)
    assert deck_text[:40] in excerpt_text
    assert deck_text[:40] not in plain_text
    title = next(part for part in excerpt if part.type == "text")
    deck = next(part for part in excerpt if any(deck_text[:20] in line.text for line in part.lines))
    assert deck.y_px - (title.y_px + title.height_px) == 6, "6 px under the title"
    bare = next(one for one in load_facts().values() if not one.deck)
    bare_parts = render(
        style(),
        "rundown-row-excerpt",
        BlockContext(values=item_words(style(), bare), item=bare),
        frame().columns_px[0],
        cuts(),
    )
    plain_bare = render(
        style(),
        "rundown-row",
        BlockContext(values=item_words(style(), bare), item=bare),
        frame().columns_px[0],
        cuts(),
    )
    assert len([part for part in bare_parts if part.type == "text"]) == len(
        [part for part in plain_bare if part.type == "text"]
    ), "no deck, no extra line"


#: The heading and one line a paired item, as the pour builds them (sections._pairing_values).
def _pairing_values(feature: Any, paired: list[Any]) -> dict[str, str]:
    creator = load_facts()[feature.item_id].creator.name
    values = {
        "pairing.heading": style().labels["pairing.creator"].replace("{creator}", creator),
    }
    for index, item in enumerate(paired):
        values[f"pairing.{index}.title"] = item.title
        values[f"pairing.{index}.kind"] = item.kind
        values[f"pairing.{index}.length"] = length_label(style(), item)
    return values


def _pairings() -> list[tuple[Any, list[Any], Any]]:
    """Every pairing in the fixture: its feature, the paired items' facts, and the plan."""
    facts = load_facts()
    out = []
    for plan in load_editions():
        features = {feature.item_id: feature for feature in plan.features}
        for pairing in plan.pairings:
            feature = features.get(pairing.feature_id)
            if feature is None:
                continue
            out.append((feature, [facts[item_id] for item_id in pairing.item_ids], pairing))
    return out


#: The counts the fixture's pairings carry: `flow.js` caps a pairing at three lines.
PAIRING_COUNTS = sorted({len(paired) for _feature, paired, _pairing in _pairings()})


@pytest.mark.parametrize("count", PAIRING_COUNTS)
def test_a_pairing_prints_its_heading_and_one_line_a_paired_item(count: int) -> None:
    """§5: the heading, then one line a paired item: title, kind, length — and nothing else."""
    block = {1: "pairing", 2: "pairing-two", 3: "pairing-three"}[count]
    found = next(
        (feature, paired, pairing)
        for feature, paired, pairing in _pairings()
        if len(paired) == count
    )
    feature, paired, _pairing = found
    parts = render(
        style(),
        block,
        BlockContext(values=_pairing_values(feature, paired)),
        frame().columns_px[0],
        cuts(),
    )
    text = [part for part in parts if part.type == "text"]
    assert text[0].lines[0].text.startswith("Also ")
    assert len(text) == 1 + count * 3, "a heading and three words a line"
    lines = " ".join(line.text for part in text[1:] for line in part.lines)
    for item in paired:
        assert item.title in lines
        assert item.kind in lines


def test_a_pairing_of_one_kind_says_also_out_today() -> None:
    """§5: `Also out today` when the pair is the same kind on the same day, not a creator."""
    assert style().labels["pairing.kind_day"] == "Also out today"
    assert style().labels["pairing.creator"] == "Also from {creator}"
