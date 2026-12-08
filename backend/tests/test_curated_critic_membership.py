"""The membership rules, one at a time: a plan that must fail and one that must pass.

Whether the edition printed what it said it would: each item once, a page number that is the
page, a full article's blocks once and in order, one note for each reason of its own item,
the three counted facts from the pool, no tint with the colour off, and a picture that fills
its column unless it is beside words.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BodyBlock
from app.curated.contracts.style import Style
from app.curated.critic.reading import computed_numbers
from tests.test_curated_critic_fixture import (
    COLS,
    FRAME,
    LEFT,
    STYLE,
    TOP,
    editorial_of,
    facts_document,
    page,
    palette_of,
    picture,
    plenty,
    rule,
    text,
    world_of,
)


def test_once_reports_an_item_printed_twice() -> None:
    """An item is a feature, a pairing line or a rundown row, once (page kit §9)."""
    twice = [
        page(1, [text(LEFT, TOP, item_id="a1", group_id="rundown:read")], feats=["a1"]),
        page(2, [text(LEFT, TOP, item_id="r1", group_id="rundown:read")]),
    ]
    assert world_of(twice).codes("once") == ["once.twice"]


def test_once_reports_an_item_no_page_prints() -> None:
    """An item in the edition that no page prints is a silent omission."""
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1")], feats=["a1"]),
        plenty(2),
    ]
    assert world_of(pages).codes("once") == ["once.missing"]


def test_once_passes_when_every_item_prints_once() -> None:
    """The edition's own partition, satisfied on the page."""
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1")], feats=["a1"]),
        page(
            2,
            [
                text(LEFT, TOP, item_id="r1", group_id="rundown:read"),
                text(LEFT, TOP + 60, item_id="p1", group_id="pairing:a1"),
            ],
        ),
    ]
    edition = editorial_of(pairings=[("a1", ["p1"])])
    world = world_of(pages, editorial=edition, facts=facts_document(edition))
    assert world.codes("once") == []


def test_once_reports_an_item_the_edition_does_not_name() -> None:
    """A page printing an item outside the plan is a foreign body."""
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1")], feats=["a1"]),
        page(2, [text(LEFT, TOP, item_id="zz", group_id="rundown:read")]),
    ]
    assert "once.foreign" in world_of(pages).codes("once")


def test_refs_reports_a_page_number_that_names_the_wrong_page() -> None:
    """A printed page number must be where the item is (page kit §9)."""
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1")], feats=["a1"], refs={"r1": 1}),
        page(2, [text(LEFT, TOP, item_id="r1", group_id="rundown:read")]),
    ]
    assert world_of(pages).codes("refs") == ["refs.wrong_page"]
    pages[0] = page(1, [text(LEFT, TOP, item_id="a1")], feats=["a1"], refs={"r1": 2})
    assert world_of(pages).codes("refs") == []


def test_refs_reports_a_page_number_for_an_item_no_page_prints() -> None:
    """A number for an item the edition does not print points at nothing."""
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1")], feats=["a1"], refs={"zz": 2}),
        page(2, [text(LEFT, TOP, item_id="r1", group_id="rundown:read")]),
    ]
    assert world_of(pages).codes("refs") == ["refs.unknown_item"]


def test_whole_reports_a_full_article_missing_a_block() -> None:
    """Every block of a full article prints once, in order (page kit §9)."""
    body = [
        BodyBlock(kind="paragraph", text="one"),
        BodyBlock(kind="heading", text="two", level=2),
        BodyBlock(kind="paragraph", text="three"),
    ]
    edition = editorial_of()
    facts = facts_document(edition, a1={"body": body})
    missing = [page(1, [text(LEFT, TOP, item_id="a1", block_index=0)], feats=["a1"]), plenty(2)]
    assert world_of(missing, editorial=edition, facts=facts).codes("whole") == [
        "whole.missing_block",
        "whole.out_of_order",
    ]
    ordered = [
        page(
            1,
            [
                text(LEFT, TOP, item_id="a1", block_index=0),
                text(COLS[1], TOP, item_id="a1", block_index=1),
            ],
            feats=["a1"],
        ),
        page(2, [text(LEFT, TOP, item_id="a1", block_index=2)]),
    ]
    assert world_of(ordered, editorial=edition, facts=facts).codes("whole") == []


def test_whole_reports_a_full_article_out_of_order() -> None:
    """A quote may wait for the next column; the text may not be shuffled."""
    body = [BodyBlock(kind="paragraph", text="one"), BodyBlock(kind="paragraph", text="two")]
    edition = editorial_of()
    facts = facts_document(edition, a1={"body": body})
    swapped = [
        page(1, [text(LEFT, TOP, item_id="a1", block_index=1)], feats=["a1"]),
        page(2, [text(LEFT, TOP, item_id="a1", block_index=0)]),
    ]
    assert world_of(swapped, editorial=edition, facts=facts).codes("whole") == [
        "whole.out_of_order"
    ]


def test_whole_lets_a_quote_wait_for_the_next_column() -> None:
    """Page kit §7.3: a quote that does not fit opens the next column; the text runs on."""
    body = [
        BodyBlock(kind="paragraph", text="one"),
        BodyBlock(kind="quote", text="two"),
        BodyBlock(kind="paragraph", text="three"),
    ]
    edition = editorial_of()
    facts = facts_document(edition, a1={"body": body})
    pages = [
        page(
            1,
            [
                text(LEFT, TOP, item_id="a1", block_index=0),
                text(LEFT, TOP + 400, item_id="a1", block_index=2),
            ],
            feats=["a1"],
        ),
        page(2, [text(LEFT, TOP, item_id="a1", block_index=1)]),
    ]
    assert world_of(pages, editorial=edition, facts=facts).codes("whole") == []


def test_reasons_reports_a_note_that_does_not_say_its_own_item_s_sentence() -> None:
    """Page kit §9: one note for each reason, and only its item's reasons."""
    sentence = "You marked A Creator as a favourite."
    bad = world_of(
        [page(1, [text(LEFT, TOP, item_id="a1", note_n=1, words="Something else.")], feats=["a1"])]
    )
    assert bad.codes("reasons") == ["reasons.wrong_owner"]
    good = world_of(
        [page(1, [text(LEFT, TOP, item_id="a1", note_n=1, words=sentence)], feats=["a1"])]
    )
    assert good.codes("reasons") == []


def test_reasons_reports_a_feature_with_the_wrong_number_of_notes() -> None:
    """One note for each reason: two reasons and one note is a lost explanation."""
    edition = editorial_of()
    facts = facts_document(edition)
    edition = edition.model_copy(
        update={
            "features": [
                edition.features[0].model_copy(
                    update={
                        "reasons": [
                            Reason(kind="signal", code="favourite", params={"who": "A Creator"}),
                            Reason(kind="signal", code="freshness", params={"when": "today"}),
                        ]
                    }
                )
            ]
        }
    )
    pages = [
        page(
            1,
            [text(LEFT, TOP, item_id="a1", note_n=1, words="You marked A Creator as a favourite.")],
            feats=["a1"],
        )
    ]
    assert world_of(pages, editorial=edition, facts=facts).codes("reasons") == ["reasons.count"]


def test_reasons_passes_one_note_for_each_reason() -> None:
    """Two reasons, two notes, each saying its own sentence."""
    edition = editorial_of()
    facts = facts_document(edition)
    edition = edition.model_copy(
        update={
            "features": [
                edition.features[0].model_copy(
                    update={
                        "reasons": [
                            Reason(kind="signal", code="favourite", params={"who": "A Creator"}),
                            Reason(kind="signal", code="freshness", params={"when": "today"}),
                        ]
                    }
                )
            ]
        }
    )
    pages = [
        page(
            1,
            [
                text(
                    LEFT, TOP, item_id="a1", note_n=1, words="You marked A Creator as a favourite."
                ),
                text(LEFT, TOP + 60, item_id="a1", note_n=2, words="Published today."),
            ],
            feats=["a1"],
        )
    ]
    assert world_of(pages, editorial=edition, facts=facts).codes("reasons") == []


def test_numbers_reports_a_counted_fact_that_disagrees_with_the_pool() -> None:
    """Page kit §5: the numbers are computed from the whole pool, never typed."""
    correct = {
        "numbers:longest": "Longest: The a2 title, 30 min",
        "numbers:shortest": "Shortest: The r1 title, 4 min",
        "numbers:in_all": "In all: 46 to read",
    }
    wrong = dict(correct)
    wrong["numbers:longest"] = "Longest: The a1 title, 12 min"
    pages_for = lambda values: [  # noqa: E731 - one assertion, two plans
        page(
            1,
            [text(LEFT, TOP, group_id=group_id, words=words) for group_id, words in values.items()],
            section="end",
        ),
        plenty(2, section="end"),
    ]
    edition = editorial_of(features={"a1": "full", "a2": "full"})
    facts = facts_document(edition, a2={"minutes": 30}, r1={"minutes": 4})
    assert world_of(pages_for(wrong), editorial=edition, facts=facts).codes("numbers") == [
        "numbers.wrong"
    ]
    assert world_of(pages_for(correct), editorial=edition, facts=facts).codes("numbers") == []


def test_in_all_leaves_a_zero_cell_out() -> None:
    """The owner's D1, 15 November: `0 to listen` is not printed, as the cover leaves it out.
    The oracle is the critic's copy of the line the end panel prints; `words.py` is the
    other copy, and the two must agree word for word or the rule reports a real mismatch.
    """
    edition = editorial_of(read=31, watch=71, listen=0, coming_up=["c1"])
    facts = facts_document(edition, a2={"minutes": 30}, r1={"minutes": 4})
    assert computed_numbers(edition, facts)["in_all"] == ("31 to read, 71 to watch, 1 coming up")


def test_in_all_keeps_every_cell_that_is_not_zero() -> None:
    """Nothing is dropped but a zero: the three kinds and the items still to come all print."""
    edition = editorial_of(read=46, watch=8, listen=180, coming_up=["c1"])
    facts = facts_document(edition, a2={"minutes": 30}, r1={"minutes": 4})
    assert computed_numbers(edition, facts)["in_all"] == (
        "46 to read, 8 to watch, 180 to listen, 1 coming up"
    )


def test_in_all_is_empty_when_every_cell_is_zero() -> None:
    """An edition with nothing counted prints no line, and the rule stays quiet about it."""
    edition = editorial_of(read=0)
    facts = facts_document(edition, a2={"minutes": 30}, r1={"minutes": 4})
    assert computed_numbers(edition, facts)["in_all"] == ""


def test_numbers_reports_an_end_panel_that_prints_no_numbers() -> None:
    """An end section without the three lines cannot be checked and is incomplete."""
    edition = editorial_of(features={"a1": "full", "a2": "full"})
    facts = facts_document(edition, a2={"minutes": 30}, r1={"minutes": 4})
    pages = [page(1, [text(LEFT, TOP)]), page(2, section="end")]
    assert sorted(world_of(pages, editorial=edition, facts=facts).codes("numbers")) == [
        "numbers.missing",
        "numbers.missing",
        "numbers.missing",
    ]


def test_colour_reports_a_tint_under_the_none_option() -> None:
    """Page kit §6: with the colour off a page prints white, black or a grey."""
    tinted = palette_of(accent="#9c7538")
    pages = [page(1, [text(LEFT, TOP, tone="accent")])]
    world = world_of(pages, palette=tinted)
    world.style = _none_colour_style()
    assert world.codes("colour") == ["colour.tinted"]


def test_colour_reports_a_print_palette_that_is_not_neutral() -> None:
    """Page kit §6: print always uses None, whatever the reader chose."""
    pages = [page(1, [text(LEFT, TOP, tone="accent")])]
    world = world_of(
        pages, palette=palette_of(accent="#9c7538"), print_palette=palette_of(accent="#9c7538")
    )
    assert world.codes("colour") == ["colour.print_not_neutral"]


def test_colour_passes_a_house_palette_the_reader_chose() -> None:
    """A colour the reader chose is lawful: the rule polices None, not colour."""
    pages = [page(1, [text(LEFT, TOP, tone="accent")])]
    world = world_of(pages, palette=palette_of(accent="#9c7538"))
    assert world.codes("colour") == []


def _none_colour_style() -> Style:
    """The magazine style with the reader's look option set to None."""
    options = [
        option.model_copy(update={"default": "None"}) if option.option_id == "look" else option
        for option in STYLE.options
    ]
    return STYLE.model_copy(update={"options": options})


def test_picfill_reports_a_column_picture_narrower_than_its_column() -> None:
    """Page kit §5a: in a column a picture is the column's width."""
    narrow = [page(1, [picture(COLS[0], TOP, 200, 300)]), plenty(2)]
    assert world_of(narrow).codes("picfill") == ["picfill.narrow"]
    full = [page(1, [picture(COLS[0], TOP, FRAME.columns_px[0], 300)]), plenty(2)]
    assert world_of(full).codes("picfill") == []


def test_picfill_lets_a_picture_beside_its_words_be_narrow() -> None:
    """Page kit §5a: beside the words in a pair, a picture is its own width."""
    beside = [
        page(1, [picture(COLS[0], TOP, 104, 156), text(COLS[0] + 120, TOP, w=186, h=156)]),
        plenty(2),
    ]
    assert world_of(beside).codes("picfill") == []


def test_picfill_does_not_let_a_placeholder_label_excuse_a_narrow_picture() -> None:
    """A label says what the picture is; page kit §9 wants the reason it may be small."""
    labelled = [page(1, [picture(COLS[0], TOP, 200, 300, alt="a still")]), plenty(2)]
    assert world_of(labelled).codes("picfill") == ["picfill.narrow"]


def test_refs_ignores_a_sentinel_key_that_names_furniture() -> None:
    """The contents prints a page number for the rundown, which is a section, not an item."""
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1")], feats=["a1"], refs={"_rundown": 2}),
        page(2, [text(LEFT, TOP, item_id="r1", group_id="rundown:read")]),
    ]
    assert world_of(pages).codes("refs") == []


def test_reasons_reads_a_note_by_its_group_when_its_words_do_not_carry_the_number() -> None:
    """A note's parts name it by `note:<n>`, as a body names its blocks by `body:<i>`."""
    sentence = "You marked A Creator as a favourite."
    pages = [
        page(
            1,
            [
                rule(LEFT, TOP, item_id="a1", group_id="note:1", note_n=1),
                text(LEFT, TOP + 1, item_id="a1", group_id="note:1", words=sentence),
            ],
            feats=["a1"],
        )
    ]
    assert world_of(pages).codes("reasons") == []


def test_reasons_reports_a_note_that_prints_no_words() -> None:
    """A note whose parts do not carry its words is a note the reader never reads."""
    blank = page(1, [text(LEFT, TOP, item_id="a1", note_n=1, words="")], feats=["a1"])
    assert world_of([blank]).codes("reasons") == ["reasons.blank"]


def test_a_more_row_stated_as_a_cut_continuation_is_not_a_second_print() -> None:
    """ADR-0117: a story the paper cut is named once in More; that row is its continuation."""
    row = text(LEFT, TOP, item_id="a1", group_id="more:desk:news")
    bare = [page(1, [], feats=["a1"]), page(2, [row])]
    assert "once.twice" in world_of(bare).codes("once"), "unstated, it is a second print"
    stated = page(2, [row]).model_copy(
        update={"reasons": [Reason(kind="editor", code="article.cut", params={"item": "a1"})]}
    )
    assert "once.twice" not in world_of([page(1, [], feats=["a1"]), stated]).codes("once")
