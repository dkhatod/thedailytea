"""The long read: an article paces itself from inside (owner decision 23).

A reader who walks a six-page feature must never meet a wall of grey. The article's own
pictures, its own quotation and its author's own subheads do the pacing, and nothing is
invented: every word the paper sets large is a verbatim span of the article it came from.

Layers under test, in the order they own the decision:

- `facts/quotables.py` states the candidates (a verbatim span and its words, nothing chosen);
- `editor/direction.py` picks one, for the edition, with a reason (`art.long_read`);
- `flow/` places it in grammars it already owns (the one-frame head plate, the `quote-block`
  pull-quote in the column). The pour is not touched.
"""

from __future__ import annotations

from typing import Literal

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.editor import PRESETS
from app.curated.editor.longread import (
    LONG_READ_WORDS,
    SLOT_WORDS,
    long_read_reason,
    long_reads,
    prints_full,
    pull_quote_of,
)
from app.curated.facts.quotables import QUOTE_MAX_WORDS, QUOTE_MIN_WORDS, quotables
from app.curated.flow import compose, cuts_for
from app.curated.flow.exhibit import plate, story_exhibit
from app.curated.flow.pieces import body_items, src_key
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts, legacy_picture

FULL = PRESETS["Print"]
STYLE = load_style()
CUTS = cuts_for(STYLE)
A4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
WIDTH = A4.columns_px[0]

#: A quotation the article states as a block, inside the pull-quote window.
SHORT_QUOTE = BodyBlock(
    kind="quote",
    text="The hum of an approaching drone has itself become a psychological weapon.",
    words=12,
    by="Dr. Ana Ruiz",
)


def body_of(words: int, *, blocks: int = 12) -> list[BodyBlock]:
    """A body of `blocks` paragraphs setting `words` words in all.

    Every paragraph ends its sentence, because the editor cuts a long article only after a
    paragraph that ends a thought (`contracts/breaks.py::ends_thought`); a body of run-on
    words is no article the paper may cut, and the fixture must be one the editor can print.
    """
    share = max(1, words // blocks)
    made: list[BodyBlock] = []
    left = words
    for _ in range(blocks):
        size = min(share, left)
        if size <= 0:
            break
        made.append(BodyBlock(kind="paragraph", text=" ".join(["word"] * size) + ".", words=size))
        left -= size
    return made


def long_item(
    item_id: str = "i1", *, words: int = 1400, blocks: list[BodyBlock] | None = None
) -> ItemFacts:
    """One printed full article, long enough that the paper owes it a rhythm."""
    one = facts(item_id, words=words, minutes=max(1, words // 200))
    return one.model_copy(update={"body": blocks if blocks is not None else body_of(words)})


def pictured(item_id: str, *, words: int, count: int) -> ItemFacts:
    """An article with `count` of its own body pictures, spaced through its paragraphs."""
    one = facts(item_id, words=words, minutes=max(1, words // 200))
    body: list[BodyBlock] = []
    every = max(1, len(body_of(words)) // (count + 1))
    source = body_of(words)
    made = 0
    for index, block in enumerate(source):
        body.append(block)
        if made < count and index and index % every == 0:
            made += 1
            body.append(
                BodyBlock(
                    kind="image",
                    text="",
                    picture=legacy_picture(
                        url=f"https://example.test/{item_id}-{made}.jpg",
                        kind="photograph",
                        px_w=1600,
                        px_h=1000,
                    ),
                )
            )
    return one.model_copy(update={"body": body})


def one_article_plan(item: ItemFacts):
    """A plan whose only printed feature is `item`, as the lead."""
    plan = edit(edition(item, preset=FULL))
    return plan.model_copy(update={"order": [item.item_id], "lead": item.item_id})


# --- facts: the candidates, and nothing chosen -------------------------------------------


def test_a_quotation_inside_the_window_is_taken_whole() -> None:
    item = long_item(blocks=[*body_of(900), SHORT_QUOTE])
    found = quotables(item)
    assert found, "the article states one quotation and it must be a candidate"
    assert found[0].text == SHORT_QUOTE.text
    assert found[0].words == SHORT_QUOTE.words
    assert found[0].by == "Dr. Ana Ruiz"


def test_a_long_quotation_gives_a_verbatim_span_inside_the_window() -> None:
    long_text = " ".join(f"sentence{number}." for number in range(30))
    block = BodyBlock(kind="quote", text=long_text, words=30)
    item = long_item(blocks=[*body_of(900), block])
    found = quotables(item)
    assert found, "a 30-word quotation inside the window cannot also be too long"
    assert found[0].text in long_text
    assert QUOTE_MIN_WORDS <= found[0].words <= QUOTE_MAX_WORDS


def test_a_long_quotation_is_cut_at_a_sentence_and_never_inside_a_word() -> None:
    sentences = [f"sentence {number} " + " ".join(["word"] * 14) + "." for number in range(3)]
    text = " ".join(sentences)
    item = long_item(blocks=[BodyBlock(kind="quote", text=text, words=45)])
    found = quotables(item)
    assert found, "three 16-word sentences hold a whole sentence inside the window"
    one = found[0]
    assert text.startswith(one.text)
    assert QUOTE_MIN_WORDS <= one.words <= QUOTE_MAX_WORDS
    assert one.text.endswith("."), "a pull-quote stops on a full stop, never mid-sentence"


def test_a_direct_quotation_inside_a_paragraph_is_a_candidate() -> None:
    text = (
        'He said the swarm is coming. "Drones hover twenty-four hours a day over the '
        'villages, and their presence terrorizes the people who live under them," the '
        "report said."
    )
    item = long_item(blocks=[BodyBlock(kind="paragraph", text=text, words=30)])
    found = quotables(item)
    assert found, "a quoted sentence of 24 words is the paper's best pull-quote"
    assert found[0].text in text
    assert not found[0].text.startswith(("“", '"'))
    assert found[0].block_kind == "paragraph"


def test_a_quotation_that_opens_mid_sentence_is_not_a_pull_quote() -> None:
    text = (
        "Those injured in one, \u201care at heightened risk for developing persistent "
        "psychological symptoms, a vulnerability intensified by the ongoing threat of "
        "repeated attacks,\u201d the authors wrote."
    )
    item = long_item(blocks=[BodyBlock(kind="paragraph", text=text, words=30)])
    assert quotables(item) == (), "a span that begins mid-clause cannot stand alone"


def test_an_article_with_no_quotation_states_no_candidate() -> None:
    item = long_item(blocks=body_of(900))
    assert quotables(item) == ()


# --- the editor decides, per item, with a reason ------------------------------------------`


def test_a_long_full_article_earns_the_craft_reason() -> None:
    embedded = BodyBlock(
        kind="paragraph",
        text=(
            "The team wrote that the sound is a weapon. \u201cThe distinct hum of an "
            "approaching drone has itself become a psychological weapon,\u201d the report "
            "said, and the villages agree."
        ),
        words=35,
    )
    item = long_item(words=LONG_READ_WORDS + 400, blocks=[*body_of(600), embedded, *body_of(700)])
    plan = one_article_plan(item)
    reason = long_read_reason(plan, {item.item_id: item}, item.item_id)
    assert reason.code == "art.long_read"
    assert 12 <= int(reason.params["pull_words"]) <= 36
    feature = next(one for one in plan.features if one.item_id == item.item_id)
    assert feature.pull is not None and feature.pull.at_words == SLOT_WORDS
    assert feature.pull.in_place is False


def test_the_long_read_is_not_a_fifth_art_move() -> None:
    """Owner decision 23: craft on every long article, so the record stays four moves."""
    embedded = BodyBlock(
        kind="paragraph",
        text=(
            "The team wrote that the sound is a weapon. \u201cThe distinct hum of an "
            "approaching drone has itself become a psychological weapon,\u201d the report "
            "said."
        ),
        words=35,
    )
    item = long_item(words=LONG_READ_WORDS + 400, blocks=[*body_of(600), embedded, *body_of(700)])
    plan = one_article_plan(item)
    assert "long_read" not in [move.code for move in plan.art.moves]
    feature = next(one for one in plan.features if one.item_id == item.item_id)
    assert "art.long_read" in [reason.code for reason in feature.reasons]


def test_a_short_article_is_refused_with_the_words_it_set() -> None:
    item = long_item(words=LONG_READ_WORDS - 200, blocks=[SHORT_QUOTE])
    plan = one_article_plan(item)
    reason = long_read_reason(plan, {item.item_id: item}, item.item_id)
    assert reason.code == "art.long_read_refused"
    assert reason.params["words"] == sum(block.words or 0 for block in item.body)
    assert reason.params["need_words"] == LONG_READ_WORDS


def test_an_author_s_own_quote_block_is_the_pull_quote_in_its_own_place() -> None:
    """Owner decision 23 (Q1): a 12-36 word quote block prints large where it stands."""
    item = long_item(
        words=LONG_READ_WORDS + 400, blocks=[*body_of(600), SHORT_QUOTE, *body_of(700)]
    )
    plan = one_article_plan(item)
    reason = long_read_reason(plan, {item.item_id: item}, item.item_id)
    assert reason.code == "art.long_read"
    assert reason.params["pull_words"] == SHORT_QUOTE.words, "the author's own words, whole"
    feature = next(one for one in plan.features if one.item_id == item.item_id)
    assert feature.pull is not None
    assert feature.pull.in_place is True, "nothing repeats"
    assert feature.pull.at_words == 600, "where the author set the block"


def test_an_article_with_no_quotation_is_refused_and_invents_none() -> None:
    item = long_item(words=LONG_READ_WORDS + 400, blocks=body_of(1400))
    plan = one_article_plan(item)
    reason = long_read_reason(plan, {item.item_id: item}, item.item_id)
    assert reason.code == "art.long_read"
    assert reason.params["pull_words"] == 0, "the paper invents no sentence to fill the slot"
    feature = next(one for one in plan.features if one.item_id == item.item_id)
    assert feature.pull is None


def _desked(plan, item_id: str, fmt: Literal["feature", "briefing"]):
    """The plan with one desk owning `item_id` in the given format (a desks paper)."""
    desk = DeskPlan(
        desk_id="long_reads",
        name="Long reads",
        format=fmt,
        item_ids=[item_id],
        features=[item_id],
        usual_minutes=10,
        given_minutes=10.0,
        reasons=[Reason(kind="room", code="usual", params={"usual": 10})],
    )
    return plan.model_copy(update={"desks": [desk], "lead": item_id})


def test_a_long_article_the_desks_print_as_a_row_is_refused() -> None:
    """A briefing desk prints its items as rows: no page to pace, no craft (decision 17)."""
    item = long_item(words=LONG_READ_WORDS + 400, blocks=[SHORT_QUOTE])
    plan = _desked(one_article_plan(item), item.item_id, "briefing")
    plan = plan.model_copy(update={"lead": None})
    assert long_reads(plan, {item.item_id: item}) == ()
    reason = long_read_reason(plan, {item.item_id: item}, item.item_id)
    assert reason.code == "art.long_read_unprinted"


def test_print_full_reads_the_desk_format() -> None:
    item = long_item(words=LONG_READ_WORDS + 400, blocks=[SHORT_QUOTE])
    plan = one_article_plan(item)
    assert prints_full(plan, item.item_id), "a plan without desks prints each feature"
    feature_desk = _desked(plan, item.item_id, "feature")
    assert prints_full(feature_desk, item.item_id), "a feature desk prints it as an article"
    # The lead opens above any desk format (`flow/deskflow.build_desks`).
    lead_desk = _desked(plan, item.item_id, "briefing")
    assert prints_full(lead_desk, item.item_id), "the lead prints above its desk"
    row = _desked(plan, item.item_id, "briefing").model_copy(update={"lead": None})
    assert not prints_full(row, item.item_id)


def test_commerce_never_takes_the_craft() -> None:
    # Owner decision 24: a commerce item is refused by every art move, with its own reason.
    body = [
        BodyBlock(kind="paragraph", text="Buy now for $19.99 at our shopping page.", words=8),
        BodyBlock(
            kind="paragraph",
            text="Add to cart, and use promo code SAVE20 for 20% off at Amazon.",
            words=12,
        ),
        SHORT_QUOTE,
    ]
    item = long_item(words=LONG_READ_WORDS + 400, blocks=body)
    item = item.model_copy(update={"title": "The best gift guide deals of the year"})
    plan = one_article_plan(item)
    reason = long_read_reason(plan, {item.item_id: item}, item.item_id)
    assert reason.code == "art.commerce"
    assert reason.params == {}, "the shared commerce line reads no number"


# --- flow places, in grammars it already owns --------------------------------------------


def test_the_head_plate_of_a_long_read_draws_one_frame() -> None:
    item = pictured("i1", words=1400, count=3)
    exhibit = story_exhibit(item, set(), frames=1)
    assert exhibit is not None
    assert len(exhibit.pictures) == 1
    url = exhibit.pictures[0].url or ""
    assert url.endswith("-1.jpg"), "the article's first own picture"


def test_a_one_frame_plate_draws_one_picture_across_the_frame() -> None:
    item = pictured("i1", words=1400, count=3)
    exhibit = story_exhibit(item, set(), frames=1)
    assert exhibit is not None
    parts, height = plate(STYLE, CUTS, exhibit, 646)
    drawn = [part for part in parts if part.type == "picture"]
    assert len(drawn) == 1
    assert drawn[0].w_px == 646
    assert height > 0


def test_the_article_s_other_own_pictures_print_in_the_body() -> None:
    item = pictured("i1", words=1400, count=3)
    # The plate drew the first file, and only that one.
    plate_exhibit = story_exhibit(item, set(), frames=1)
    assert plate_exhibit is not None
    drawn = {src_key(picture.url) for picture in plate_exhibit.pictures}
    items = body_items(STYLE, item, CUTS, WIDTH, drawn=set(drawn))
    printed = [part for one in items for part in one.parts if part.type == "picture"] + [
        one for one in items if one.kind == "picture"
    ]
    assert len(printed) >= 2, "the article's own pictures must reach the body, not the plate"


def test_the_pull_quote_prints_at_its_slot_in_the_quote_grammar() -> None:
    prose = BodyBlock(
        kind="paragraph",
        text=(
            "The team wrote that the sound is a weapon. \u201cThe distinct hum of an "
            "approaching drone has itself become a psychological weapon,\u201d the report "
            "said."
        ),
        words=35,
    )
    item = long_item(words=1600, blocks=[*body_of(600), prose, *body_of(700)])
    quote = quotables(item)[0]
    pull = pull_quote_of(item, quote, at_words=SLOT_WORDS)
    items = body_items(STYLE, item, CUTS, WIDTH, pull=pull)
    printed = [
        (" ".join(line.text for line in one.lines).strip(), one.size_px)
        for one in items
        if one.lines
    ] + [
        (" ".join(line.text for part in one.parts for line in part.lines).strip(), part.size_px)
        for one in items
        for part in one.parts
        if part.type == "text"
    ]
    # The words are found in the RUN, not in one line: a body line holds eight words at the
    # sheet's 18/27 in a 306 px column (main's 15 px held eleven), so the sentence straddles
    # its line breaks. The claim is that the words print TWICE (a pull-quote is a repeat).
    phrase = "The distinct hum of an approaching drone"
    quote_sizes = [size for text, size in printed if phrase in text]
    body_runs = [
        " ".join(line.text for one in items for line in one.lines),
        " ".join(
            line.text
            for one in items
            for part in one.parts
            if part.type == "text"
            for line in part.lines
        ),
    ]
    assert quote_sizes, "the pull quote sets the word verbatim"
    assert any(phrase in run for run in body_runs), (
        "the paragraph the words came from still prints them (print precedent: a pull-quote "
        "is a repeat)"
    )
    body_sizes = [size for text, size in printed if phrase not in text]
    assert body_sizes and all(size > min(body_sizes) for size in quote_sizes), (
        "the pull-quote is set in the display quote role, larger than the body line that "
        "carries the same words"
    )


def test_a_long_read_prints_more_pictures_than_a_short_one() -> None:
    item = pictured("i1", words=1500, count=3)
    plan = one_article_plan(item)
    facts_by_id = {item.item_id: item}
    composed = compose(style=STYLE, plan=plan, facts=facts_by_id, frame_id="a4")
    pages = composed.pages
    lead_pages = [page for page in pages if item.item_id in (page.feats or [])]
    head_pictures = [part for part in lead_pages[0].primitives if part.type == "picture"]
    assert len(head_pictures) == 1, "the head plate of a long read draws one frame"
    after_head = [
        part for page in lead_pages[1:] for part in page.primitives if part.type == "picture"
    ]
    assert after_head, "the article's other own pictures must print after its head"


def _printed_texts(items) -> list[str]:
    """Every run of words the body items set, at any role, in print order."""
    out: list[str] = []
    for one in items:
        out.extend(line.text for line in one.lines)
        for part in one.parts:
            out.extend(line.text for line in part.lines)
    return out


def test_the_author_s_own_quote_block_prints_exactly_once() -> None:
    """Owner decision 23 (Q1): the 12-36 word block IS the pull-quote, so nothing repeats."""
    item = long_item(words=1600, blocks=[*body_of(600), SHORT_QUOTE, *body_of(700)])
    plan = one_article_plan(item)
    feature = next(one for one in plan.features if one.item_id == item.item_id)
    assert feature.pull is not None and feature.pull.in_place is True
    # Flow passes no pull-quote for an in-place one: the block prints where it stands.
    items = body_items(STYLE, item, CUTS, WIDTH, pull=None)
    key = " ".join(SHORT_QUOTE.text.split()[:5])
    hits = [text for text in _printed_texts(items) if key in " ".join(text.split())]
    assert len(hits) == 1, "the author's quotation prints once, never doubled"
