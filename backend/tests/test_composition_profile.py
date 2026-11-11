"""The profile is a claim about a document, not a summary of it.

Three falsifiers, each of which fails for a defect the engine could have, and each of which a
reviewer can run without trusting the module:

1. every figure is a slice of the item's prose at its recorded offsets, and its value occurs
   inside its own clause — a computed percentage has no offset and cannot pass;
2. every quotation is a contiguous slice of the item's prose *and* occurs verbatim in the block
   it names — a paraphrase cannot pass;
3. an item with nothing to print refuses with its `{kind, code, params}`, and does not arrive
   at a page carrying a quotation.

The calibration is the fourth check: 20 real items, the sentence this file's author would pull,
and the disagreements written down. It is a record, not a score — a rule that agrees with one
reader is not more true, it is more like that reader.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent.profile import (
    QUOTATION,
    MaterialProfile,
    profile_item,
    quotable_sentence,
)
from app.composition.intent.quotation import QUOTE_WINDOW

#: Invented material, tracked in the repository: the twin of the frozen slice
#: (`docs/studies/slice-s1.md`).
FIXTURE = (
    Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures" / "synthetic.json"
)

#: The real frozen corpus. Git-ignored (`harness-local/`), so the calibration runs where it is
#: present and says so where it is not.
FROZEN = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"


def item(ident: str, *, title: str, blocks, image=None, deck="", kind="article"):
    return {
        "id": ident,
        "title": title,
        "source": "A Source",
        "byline": "A Source",
        "deck": deck,
        "kind": kind,
        "url": f"https://example.invalid/{ident}",
        "body": list(blocks),
        "image": image,
    }


def paragraph(text: str):
    return {"kind": "paragraph", "text": text}


def heading(text: str):
    return {"kind": "heading", "text": text}


def numbered(entries):
    return {"kind": "list", "ordered": False, "items": list(entries)}


def picture(url: str, alt: str | None = None):
    block = {"kind": "image", "url": url}
    if alt is not None:
        block["alt"] = alt
    return block


OPENING = (
    "The harbour clock is wrong on purpose, and the town has stopped minding what it says."
)
STORM = (
    "The harbour clock lost 128 minutes in the storm, and nobody has agreed on the number since."
)
COUNCIL = (
    "Our council counted 412 states and 1,800 boats in the harbour over the last three years."
)
#: The paragraph the pull quote comes from: long enough for the window, and it states no number,
#: so the statistic does not claim its block (`figure-block` in `quotation.QUOTE_NEVER`).
CLOSING = (
    "The keeper of the clock keeps his own record in pencil, in a drawer that nobody has opened "
    "since the tower was closed, and he has never once been asked to explain the difference."
)


def story(**overrides) -> dict:
    """One item with a paragraph that states two figures and a paragraph that states none."""
    fields = {
        "title": "The clock that is wrong",
        "blocks": [paragraph(OPENING), paragraph(STORM), paragraph(COUNCIL), paragraph(CLOSING)],
    }
    fields.update(overrides)
    return item("item-00", **fields)


# 1. A figure is a slice of the text at its offset ---------------------------


def test_every_figure_is_a_slice_of_the_prose_at_its_offsets():
    """The falsifier for a computed number: a derived value has no offset to point at."""
    profile = profile_item(story())
    assert profile.figures, "the item states 412 states and 1,800 boats"

    for figure in profile.figures:
        assert profile.prose[figure.start : figure.end] == figure.value
        assert figure.value in figure.clause
        assert profile.prose[figure.clause_start : figure.clause_end] == figure.clause
        block = profile_item(story()).prose  # same prose, read once more
        assert block.count(figure.clause) >= 1


def test_a_figure_occurs_in_the_block_it_names():
    """The block index is a second statement of the same fact, so the two must agree."""
    source = story()
    profile = profile_item(source)

    for figure in profile.figures:
        assert figure.clause in source["body"][figure.block]["text"]
        assert figure.value in source["body"][figure.block]["text"]


def test_a_number_the_item_does_not_justify_is_not_a_figure():
    """A year in a parenthesis and a one-digit list number are numbers, not statistics."""
    source = item(
        "item-00",
        title="A note",
        blocks=[
            paragraph(
                "The proceedings were published long afterwards, in the autumn of that year "
                "(2026), with the usual delays of a small office and no press attention."
            ),
            paragraph("1 — the first remark, and it is not a quantity anybody counted."),
            paragraph(CLOSING),
        ],
    )
    profile = profile_item(source)

    assert profile.figures == ()
    reasons = {reason.code for reason in profile.withheld}
    assert "no-stated-figure" in reasons


def test_a_derived_percentage_cannot_be_a_figure():
    """`412 of 5,000 is 8.2%` is arithmetic the engine did; the item states no such number."""
    profile = profile_item(story())
    values = {figure.value for figure in profile.figures}

    assert "8.2%" not in values
    for value in values:
        assert value in profile.prose  # every value is somewhere the reader can point at


# 2. A quotation is a contiguous slice --------------------------------------


def test_every_quotation_is_a_contiguous_slice_of_the_prose():
    """The falsifier for a paraphrase: offsets that do not reproduce the text fail here."""
    source = story()
    profile = profile_item(source)
    quotation = profile.quotation

    assert quotation is not None
    assert profile.prose[quotation.start : quotation.end] == quotation.text
    assert quotation.text in source["body"][quotation.block]["text"]


def test_a_paraphrase_cannot_pass_the_slice_test():
    """The assertion above is only worth writing if a rewritten sentence fails it."""
    profile = profile_item(story())
    quotation = profile.quotation
    assert quotation is not None

    paraphrase = quotation.text.replace("pencil", "pen")
    assert paraphrase != quotation.text
    assert profile.prose[quotation.start : quotation.end] != paraphrase
    # and an off-by-one span does not reproduce it either
    assert profile.prose[quotation.start - 1 : quotation.end] != quotation.text


def test_the_first_sentence_is_never_pulled():
    """The opener is the standfirst; pulling it prints the same words twice on one page."""
    sentence = (
        "The clock in the harbour tower has been wrong by exactly one hour for eleven years, "
        "and the town has learned to read it that way."
    )
    source = item(
        "item-00",
        title="A clock",
        blocks=[
            paragraph(sentence + " " + COUNCIL),
            paragraph(CLOSING),
        ],
    )
    profile = profile_item(source)

    assert profile.quotation is not None
    assert profile.quotation.text != sentence
    assert profile.quotation.text in source["body"][profile.quotation.block]["text"]


def test_the_first_sentence_alone_still_refuses_the_device():
    """When the opener is the only sentence in the window, there is no quote — not a weaker one."""
    opener_only = item(
        "item-00",
        title="A clock",
        blocks=[
            paragraph(
                "The clock in the harbour tower has been wrong by exactly one hour for eleven "
                "years, and the town has learned to read it that way."
            ),
            paragraph("Short."),
        ],
    )
    profile = profile_item(opener_only)

    quote_refusal = next(
        row for row in profile.withheld if row.code == "no-quotable-sentence"
    )
    assert profile.quotation is None
    assert quote_refusal.params["refused"]["first-sentence"] == 1


def test_two_sentences_joined_by_a_closing_quote_are_not_one_sentence():
    """A question that closes on a quote mark, then the sentence after it, is one span."""
    source = item(
        "item-00",
        title="A question",
        blocks=[
            paragraph(OPENING),
            paragraph(
                "Should you \u2018dress your age?\u2019 I (Jonah) once dove into this semiotic "
                "hornet\u2019s nest in a profound, provocative and instantly classic essay."
            ),
            paragraph("Short."),
        ],
    )
    profile = profile_item(source)

    assert profile.quotation is None, "the only candidate holds two sentences"
    quote_refusal = next(row for row in profile.withheld if row.code == "no-quotable-sentence")
    assert quote_refusal.params["refused"]["two-sentences"] == 1


@pytest.mark.parametrize("length,refused", [(89, "short"), (191, "long")])
def test_the_window_is_the_bar_and_nothing_is_trimmed_to_fit(length, refused):
    """A sentence one character outside the window is refused, not cut down to size."""
    sentence = "T" + "h" * (length - 2) + "."
    assert len(sentence) == length
    source = item(
        "item-00", title="A sentence", blocks=[paragraph(OPENING), paragraph(sentence)]
    )
    profile = profile_item(source)

    refusal = next(row for row in profile.withheld if row.code == "no-quotable-sentence")
    assert profile.quotation is None
    assert refusal.params["refused"][refused] == 1
    assert refusal.params["window"] == list(QUOTE_WINDOW)


def test_the_window_and_the_preference_order_are_stated_once():
    """A test asserts the bar, so the bar cannot drift as a number inside a function."""
    assert QUOTE_WINDOW == (90, 190)
    assert QUOTATION["window"] == QUOTE_WINDOW
    assert QUOTATION["never"] == ("first-sentence", "fragment", "figure-block")
    assert QUOTATION["preference"] == (
        "declarative",
        "no-list-or-colon",
        "not-navigation",
        "not-the-deck",
    )


def test_quotable_sentence_takes_the_bar_as_a_parameter():
    """A study that wants another window passes it; it does not copy the rule."""
    text = OPENING + " " + STORM
    default = quotable_sentence(text)
    assert default is not None
    assert quotable_sentence(text, window=QUOTE_WINDOW) == default
    # a window nothing reaches refuses the device; the rule was not widened to fit a sentence
    assert quotable_sentence(text, window=(200, 300)) is None
    assert quotable_sentence(text, window=(20, 40)) is None


# 3. Refusals ---------------------------------------------------------------


def test_an_item_with_nothing_to_print_refuses_with_its_reason():
    """No words and no picture is the only refusal that decides an item."""
    source = item("item-00", title="A headline with nothing under it", blocks=[], deck="A deck")
    profile = profile_item(source)

    assert profile.refusal is not None
    assert (profile.refusal.kind, profile.refusal.code) == ("item", "nothing-to-print")
    assert profile.refusal.params["why"] == "no-text-no-picture"
    assert profile.quotation is None
    assert profile.figures == ()


def test_a_title_is_furniture_and_does_not_rescue_an_empty_item():
    source = item("item-00", title="Only a headline, and no body at all", blocks=[])
    assert profile_item(source).refusal is not None


def test_an_item_with_only_a_heading_or_only_a_picture_is_not_refused():
    """A heading prints, and a picture prints: neither is furniture."""
    heading_only = profile_item(item("item-00", title="A", blocks=[heading("A section mark")]))
    picture_only = profile_item(
        story(blocks=[], image={"url": "https://example.invalid/plates/1500x1000.png"})
    )

    assert heading_only.refusal is None
    assert picture_only.refusal is None


def test_a_picture_without_readable_dimensions_still_prints():
    """An unreadable aspect is an absence of our knowledge, not evidence about the picture."""
    source = item(
        "item-00",
        title="A photo with no stated size",
        blocks=[
            paragraph(OPENING),
            picture("https://example.invalid/shots/Screenshot-2026-10-14-at-5.42.10---PM.png"),
            paragraph(STORM),
        ],
    )
    profile = profile_item(source)

    assert profile.refusal is None
    assert len(profile.printable_pictures) == 1, "the picture the item carries is printed"
    printed = profile.printable_pictures[0]
    assert printed.aspect is None
    assert printed.aspect_source == "unmeasured"
    assert printed.block == 1
    assert profile.refused_pictures == ()


def test_a_size_in_the_filename_is_a_hint_and_never_a_measurement():
    """`1500x1000` in an asset's name is a hint: the record may not call it measured."""
    source = item(
        "item-00",
        title="A photo with a size in its name",
        blocks=[paragraph(OPENING), picture("https://example.invalid/plates/1500x1000.png")],
    )
    printed = profile_item(source).printable_pictures[0]

    assert printed.aspect == 1.5
    assert printed.aspect_source == "filename-hint"


def test_a_size_in_the_metadata_is_a_measurement():
    block = {
        "kind": "image",
        "url": "https://example.invalid/plates/a.png",
        "width": 1600,
        "height": 900,
    }
    source = item(
        "item-00", title="A photo that states its size", blocks=[paragraph(OPENING), block]
    )
    printed = profile_item(source).printable_pictures[0]

    assert printed.aspect == 1600 / 900
    assert printed.aspect_source == "metadata"


@pytest.mark.parametrize(
    "block,why",
    [
        ({"kind": "image", "url": "https://example.invalid/b.png", "width": 123, "height": 0},
         "zero in the metadata"),
        ({"kind": "image", "url": "https://example.invalid/123x00.png"}, "zero in the name"),
    ],
)
def test_a_zero_dimension_is_unknown_and_not_a_crash(block, why):
    """`123x00.png` parses to a zero height. A broken name is not a dimension."""
    source = item("item-00", title="A broken size", blocks=[paragraph(OPENING), block])
    profile = profile_item(source)

    printed = profile.printable_pictures[0]
    assert printed.aspect is None, why
    assert printed.aspect_source == "unmeasured", why
    assert len(profile.source_pictures) == 1


def test_a_named_divider_is_refused_and_the_audit_keeps_every_occurrence():
    """A name decides that an asset is a rule; a shape never does (`docs/adr/0075`).

    The earlier version of this test expected a named divider to be *printable* with the kind
    `rule`. That encoded the rule ADR-0075 replaced: a divider is excluded by the source's own
    words, and the audit keeps the occurrence so a ledger can say which picture went where.
    """
    source = item(
        "item-00",
        title="A divider",
        blocks=[
            paragraph(OPENING),
            picture("https://example.invalid/assets/floating_linebreak_600px-1.png"),
            paragraph(STORM),
        ],
    )
    profile = profile_item(source)

    assert len(profile.source_pictures) == 1, "the occurrence is still in the audit"
    assert profile.printable_pictures == ()
    assert [reason.code for reason in profile.refused_pictures] == ["separator.divider"]
    assert profile.refused_pictures[0].params["block"] == 1
    assert profile.refused_pictures[0].params["signal"] in {"alt", "role", "name"}


def test_an_unnamed_wide_strip_is_a_picture_and_prints():
    """1600x100 is a shape, and a shape is not evidence of intent: the picture prints."""
    block = picture("https://example.invalid/plates/1600x100.png")
    source = item(
        "item-00", title="An unnamed strip", blocks=[paragraph(OPENING), block]
    )
    profile = profile_item(source)

    assert len(profile.printable_pictures) == 1
    assert profile.printable_pictures[0].aspect == 16.0
    assert profile.refused_pictures == ()


def test_the_same_picture_twice_prints_once_and_the_later_occurrence_is_named():
    """A repeat is content that prints once, and it is not a divider: two codes, never one."""
    url = "https://example.invalid/plates/1500x1000.png"
    source = item(
        "item-00",
        title="The same photo twice",
        blocks=[paragraph(OPENING), picture(url), paragraph(COUNCIL), picture(url)],
    )
    profile = profile_item(source)

    assert len(profile.source_pictures) == 2
    assert [picture.block for picture in profile.printable_pictures] == [1]
    assert [reason.code for reason in profile.refused_pictures] == ["picture.repeat"]
    assert profile.refused_pictures[0].params == {
        "block": 3,
        "after_block": 2,
        "first_block": 1,
    }


def test_the_headline_repeated_in_alt_is_not_a_caption():
    """A publisher that repeats the headline in `alt` labels the picture; it does not caption it."""
    titled = profile_item(
        story(
            blocks=[
                paragraph(OPENING),
                picture(
                    "https://example.invalid/plates/1500x1000.png",
                    alt="The clock that is wrong",
                ),
            ]
        )
    )
    captioned = profile_item(
        story(
            blocks=[
                paragraph(OPENING),
                picture(
                    "https://example.invalid/plates/1500x1000.png",
                    alt="The tower clock, photographed the morning after the storm.",
                ),
            ]
        )
    )

    assert titled.printable_pictures[0].caption is None
    assert captioned.printable_pictures[0].caption is not None


def test_an_image_block_that_states_no_url_is_refused_and_keeps_its_block():
    source = item(
        "item-00",
        title="An empty image block",
        blocks=[paragraph(OPENING), {"kind": "image"}, paragraph(STORM)],
    )
    profile = profile_item(source)

    assert [reason.code for reason in profile.refused_pictures] == ["no-url"]
    assert profile.refused_pictures[0].params == {"block": 1, "after_block": 0}
    assert profile.refusal is None


def test_the_item_image_is_the_plate_and_is_listed_once():
    url = "https://example.invalid/plates/1500x1000.png"
    source = story(blocks=[paragraph(OPENING), picture(url), paragraph(STORM)], image={"url": url})
    profile = profile_item(source)

    assert len(profile.printable_pictures) == 1
    assert profile.printable_pictures[0].plate is True
    assert profile.printable_pictures[0].block == 1


def test_a_cover_the_body_does_not_repeat_has_no_block():
    source = story(image={"url": "https://example.invalid/plates/1500x1000.png"})
    profile = profile_item(source)

    assert profile.printable_pictures[0].block is None
    assert profile.printable_pictures[0].plate is True


# The facts the later passes read -------------------------------------------


def test_a_deck_the_body_prints_is_withheld_with_its_block():
    """The same words printed twice under one headline is the collapse, not the deck."""
    source = story(deck=COUNCIL)
    profile = profile_item(source)

    assert profile.deck is None
    assert [reason.code for reason in profile.withheld] == ["repeated-in-note"]
    assert profile.withheld[0].params == {"block": 2}


def test_a_sentence_the_deck_already_says_is_not_the_one_pulled():
    """`not-the-deck` is a preference in the right direction: the deck's own sentence loses.

    Two otherwise-eligible sentences, one deck. Without the negation on the rule this test
    picks the deck's sentence — the reviewer's reproduction — so the test is the proof that the
    tie-break points the way its name says.
    """
    said = (
        "The tower clock has been wrong by one hour since the storm, and the keeper has never "
        "explained the difference to anybody."
    )
    other = (
        "The town has kept its own time by the tide instead, and no visitor has ever been able "
        "to tell which hour it is."
    )
    source = item(
        "item-00",
        title="A clock",
        blocks=[paragraph(OPENING), paragraph(said), paragraph(other)],
        deck=said,
    )
    profile = profile_item(source)

    assert profile.deck is None, "the body prints the deck, so the deck is withheld"
    assert profile.quotation is not None
    assert profile.quotation.text == other


def test_a_stated_deck_prints():
    assert profile_item(story(deck="Two clocks, one right")).deck == "Two clocks, one right"


def test_the_counts_are_the_materials_own():
    profile = profile_item(story())

    assert profile.blocks == 4
    assert profile.words > 0
    assert profile.headings == ()
    assert profile.kind == "article"


def test_a_directory_is_many_one_line_headings():
    """290 headings over 8-word paragraphs in the corpus; five over eight words here."""
    blocks = []
    for index in range(6):
        blocks.append(heading(f"Harbour number {index}"))
        blocks.append(paragraph("A short line naming a place and a time."))
    profile = profile_item(item("item-00", title="Places", blocks=blocks))

    assert profile.shape.kind == "directory"
    assert profile.shape.evidence["headings"] == 6
    assert len(profile.headings) == 6


def test_a_digest_hands_over_several_things():
    blocks = [
        paragraph("A short opening line that names nothing in particular today."),
        numbered(["one", "two", "three", "four"]),
        paragraph("Another short line, and this one closes the roundup for the week."),
    ]
    profile = profile_item(item("item-00", title="A roundup", blocks=blocks))

    assert profile.shape.kind == "digest"
    assert profile.shape.evidence["list_entries"] == 4


def test_a_single_subject_is_the_default():
    assert profile_item(story()).shape.kind == "single-subject"


def test_the_profile_serialises_the_offsets_it_promises():
    """The artifact carries what the tests here check, so a critic reads the same numbers."""
    profile = profile_item(story())
    artifact = profile.as_dict()

    assert artifact["quotation"]["text"] == profile.prose[
        artifact["quotation"]["start"] : artifact["quotation"]["end"]
    ]
    for row in artifact["figures"]:
        assert profile.prose[row["start"] : row["end"]] == row["value"]


# The tracked fixture, whole ------------------------------------------------


def test_every_item_in_the_tracked_fixture_keeps_its_slices():
    """The same falsifiers, run over the material the repository ships."""
    material = json.loads(FIXTURE.read_text(encoding="utf-8"))

    for source in material["items"]:
        profile = profile_item(source)
        assert profile.refusal is None
        if profile.quotation is not None:
            quotation = profile.quotation
            assert profile.prose[quotation.start : quotation.end] == quotation.text
            assert quotation.text in source["body"][quotation.block]["text"]
        for figure in profile.figures:
            assert profile.prose[figure.start : figure.end] == figure.value


# The calibration: 20 real items, and where I disagree ----------------------

#: `(edition, id, shape, the quotation's first 44 characters or None, figures kept)`. The
#: quotation prefix is enough to catch a different sentence being chosen and short enough to
#: read: a change here is a change of pick, and the next reader has to justify it.
RECORDED = [
    ('directory', 'item-00', 'single-subject', 'These vital facilities transform crude oil, ', 0),
    ('directory', 'item-01', 'single-subject', 'True successionism says that AIs should take', 3),
    ('directory', 'item-02', 'single-subject', 'The first place I (Jonah) like to hit up whe', 3),
    ('directory', 'item-03', 'single-subject', 'ACX has an unofficial subreddit, Discord, an', 0),
    ('directory', 'item-04', 'single-subject', 'Jünger fought throughout World War I in the ', 3),
    ('directory', 'item-05', 'directory', 'Twice a year, Scott advertises upcoming meet', 3),
    ('directory', 'item-06', 'digest', 'Since I (Jonah) am magnanimous and love Fath', 0),
    ('directory', 'item-07', 'single-subject', 'In response, cynical commentators have sugge', 3),
    ('directory', 'item-08', 'single-subject', 'On Wednesday, state attorneys general sued O', 3),
    ('image-heavy', 'item-00', 'digest', 'First off, I gotta say, embrace your twentie', 0),
    ('image-heavy', 'item-01', 'digest', None, 0),
    ('image-heavy', 'item-02', 'single-subject', 'In the final weeks of 2025, such financial w', 3),
    ('image-heavy', 'item-03', 'single-subject', 'After a series of delays in new model releas', 3),
    ('image-heavy', 'item-04', 'digest', 'Blackbird Spyplane back once again, kicking ', 1),
    ('long-read', 'item-00', 'single-subject', 'The first place I (Jonah) like to hit up whe', 3),
    ('long-read', 'item-09', 'digest', 'Since I (Jonah) am magnanimous and love Fath', 0),
    ('long-read', 'item-12', 'single-subject', 'On Wednesday, state attorneys general sued O', 3),
    ('long-read', 'item-26', 'single-subject', 'In perusing the hyperbolic coverage that has', 1),
    ('sparse', 'item-00', 'single-subject', 'These vital facilities transform crude oil, ', 0),
    ('fixture', 'item-00', 'single-subject', 'We walked the length of the seawall before d', 1),
]

#: Where my own read disagrees with the rule. Recorded, because a rule that agrees with one
#: reader is not more true — it is more like that reader. None of these was tuned away: the only
#: changes made after this read were `two-sentences` (a slice holding two sentences is not a
#: sentence) and `figure-block` (a statistic and a pull quote do not come from one paragraph).
DISAGREEMENTS = {
    ("directory", "item-02"): "a newsletter aside from the interview list; I would pull from "
    "the stillness passage, or not at all",
    ("directory", "item-03"): "housekeeping in an open thread; I would have no pull quote",
    ("directory", "item-04"): "the figure claimed the paragraph with the better sentence, so the "
    "pick moved to a biographical line; I preferred the book's",
    ("directory", "item-07"): "opens on 'In response', whose referent is the previous sentence",
    ("image-heavy", "item-00"): "a greeting ('First off, I gotta say'); I would not pull it",
    ("image-heavy", "item-04"): "a masthead greeting, not a statement the story makes",
}


def _calibration_rows() -> list[tuple[str, str, str, str | None, int]]:
    """The 20 real items, in a fixed order: the four frozen editions, then the tracked fixture."""
    sources: list[tuple[str, dict]] = []
    if FROZEN.is_dir():
        for edition in sorted(FROZEN.iterdir()):
            material = edition / "material.json"
            if not material.is_file():
                continue
            for source in json.loads(material.read_text(encoding="utf-8"))["items"]:
                sources.append((edition.name, source))
    for source in json.loads(FIXTURE.read_text(encoding="utf-8"))["items"]:
        sources.append(("fixture", source))

    rows = []
    for edition, source in sources[: len(RECORDED)]:
        profile: MaterialProfile = profile_item(source)
        quotation = profile.quotation
        rows.append(
            (
                edition,
                profile.id,
                profile.shape.kind,
                None if quotation is None else quotation.text[:44],
                min(len(profile.figures), 3),
            )
        )
    return rows


@pytest.mark.skipif(not FROZEN.is_dir(), reason="the frozen corpus is git-ignored")
def test_twenty_real_items_keep_the_recorded_picks():
    """The calibration record: a moved pick is a diff the next reader has to justify."""
    assert _calibration_rows() == RECORDED


@pytest.mark.skipif(not FROZEN.is_dir(), reason="the frozen corpus is git-ignored")
def test_every_recorded_disagreement_still_names_a_profile():
    """A disagreement about an item that no longer exists is a stale note, not a record."""
    known = {(edition, ident) for edition, ident, _, _, _ in RECORDED}

    for key in DISAGREEMENTS:
        assert key in known


@pytest.mark.skipif(not FROZEN.is_dir(), reason="the frozen corpus is git-ignored")
def test_the_slices_composed_quotation_is_the_profiles_for_one_real_item():
    """The handshake: `intent/profile.py` is the only author of "quotable" (`Q79.3`).

    The slice composes its pull quote through the contract's device table. For the `sparse`
    edition that device and this profile must name the same sentence — the day they differ, one
    of the two has grown a second rule, and this test says so before a reader does.
    """
    from app.composition.intent.contract import build_intent

    material = json.loads((FROZEN / "sparse" / "material.json").read_text(encoding="utf-8"))
    contract = build_intent(material)
    device = contract.devices["pull_quote"]
    assert device.used and device.payload is not None

    profile = profile_item(material["items"][0])
    assert profile.quotation is not None
    assert getattr(device.payload, "text", None) == profile.quotation.text
