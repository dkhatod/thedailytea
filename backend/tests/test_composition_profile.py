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

from app.composition.intent import devices
from app.composition.intent.profile import (
    QUOTATION,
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



def _spans(source: dict) -> tuple:
    """Every block of the item as the paginator would hand it: one span per block."""
    from app.composition.intent.devices import BlockRange

    return tuple(BlockRange(index, index + 1) for index in range(len(source["body"])))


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

    paraphrase = quotation.text.replace("harbour", "port")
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
    assert QUOTATION["never"] == ("first-sentence", "fragment")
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


# The chooser: a quote is refused for the figure the page selected, never for a candidate

TWO_QUOTES = item(
    "item-00",
    title="A clock and a count",
    blocks=[
        paragraph(OPENING),
        # The selected statistic: the first justified number in reading order, in a sentence too
        # short to be pulled.
        paragraph("The council counted 128 boats in the harbour."),
        # A figure candidate the page never selects, inside the best pull quote.
        paragraph(
            "The harbour clock lost 412 minutes in the storm, and nobody has agreed on the "
            "number since."
        ),
        # A second, numbers-free sentence that may be pulled instead.
        paragraph(CLOSING),
    ],
)


def test_an_unselected_figure_inside_the_best_sentence_does_not_refuse_the_quote():
    """`412` sits in the best sentence; the statistic the page chose is `128` in another block."""
    profile = profile_item(TWO_QUOTES)
    assert profile.figures[0].block == 1, "the selected statistic is the first justified number"
    best = profile.quotations[0]
    assert best.block == 2, "the best sentence is the one that states 412, which nobody selected"
    assert [row.block for row in profile.figures] == [1, 2], "412 is a candidate, not a selection"

    device = devices.quote(
        profile,
        item="item-00",
        body=TWO_QUOTES["body"],
        spans=_spans(TWO_QUOTES),
        claimed={profile.figures[0].block},
    )

    assert device.used is True, "a candidate nobody selected must not cost the page its quote"
    assert device.reason.params["block"] == 2


def test_a_claimed_sentence_is_skipped_and_the_next_one_prints():
    """The preferred candidate shares the selected statistic's paragraph; the second one prints."""
    profile = profile_item(TWO_QUOTES)
    best = profile.quotations[0]
    assert len(profile.quotations) > 1, "the fixture offers more than one sentence"

    device = devices.quote(
        profile,
        item="item-00",
        body=TWO_QUOTES["body"],
        spans=_spans(TWO_QUOTES),
        claimed={best.block},
    )

    assert device.used is True
    assert device.reason.params["block"] == 3
    assert device.reason.params["skipped_claimed"] == [2]


def test_every_candidate_claimed_is_its_own_refusal():
    """A sentence existed and the page says why it did not print — not "nothing to pull"."""
    profile = profile_item(TWO_QUOTES)

    device = devices.quote(
        profile,
        item="item-00",
        body=TWO_QUOTES["body"],
        spans=_spans(TWO_QUOTES),
        claimed={row.block for row in profile.quotations},
    )

    assert device.used is False
    assert device.reason.code == "quote-block-claimed"
    assert device.reason.params["block"] == profile.quotations[0].block
    assert device.reason.params["figure"] == "figure"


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
