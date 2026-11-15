"""The critic's rules, one at a time: a plan that must fail and one that must pass.

A rule that never fires and a rule that always fires look the same from a green suite, so
each rule here is proved twice. The builders and the probe world are in
`test_curated_critic_fixture.py`; the mapping from `check.mjs`'s rows to these rules is in
`test_curated_critic_mapping.py`.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BodyBlock
from app.curated.contracts.style import Style
from tests.test_curated_critic_fixture import (
    BOTTOM,
    COLS,
    FRAME,
    LEFT,
    PLENTY,
    STYLE,
    TOP,
    editorial_of,
    facts_document,
    filled,
    page,
    palette_of,
    picture,
    plenty,
    rule,
    text,
    world_of,
)


def test_frame_reports_a_box_outside_the_content_area() -> None:
    """A box past the margin is off the page's content."""
    bad = world_of([page(1, [text(10, TOP)]), plenty(2)])
    assert bad.codes("frame") == ["frame.outside"]
    good = world_of(PLENTY)
    assert good.codes("frame") == []


def test_overlap_reports_two_texts_that_collide() -> None:
    """Two boxes occupying the same pixels cannot both be read."""
    bad = world_of([page(1, [text(LEFT, TOP), text(LEFT, TOP, w=200)]), plenty(2)])
    assert bad.codes("overlap") == ["overlap.two_boxes"]
    good = world_of(PLENTY)
    assert good.codes("overlap") == []


def test_touch_reports_two_texts_under_eight_pixels_apart_on_one_line() -> None:
    """Page kit §9: two texts on one line closer than 8 px read as one word."""
    apart = [text(LEFT, TOP, w=100), text(LEFT + 104, TOP, w=100)]
    bad = world_of([page(1, apart), plenty(2)])
    assert bad.codes("touch") == ["touch.too_close"]
    roomy = [text(LEFT, TOP, w=100), text(LEFT + 120, TOP, w=100)]
    assert world_of([page(1, roomy), plenty(2)]).codes("touch") == []


def test_rule_reports_a_text_that_sits_on_a_rule() -> None:
    """A rule through a line of text is not a rule."""
    bad = world_of([page(1, [text(LEFT, TOP, w=306), rule(LEFT, TOP + 10)]), plenty(2)])
    assert bad.codes("rule") == ["rule.under_text"]
    good = world_of([page(1, [text(LEFT, TOP, w=306), rule(LEFT, TOP + 40)]), plenty(2)])
    assert good.codes("rule") == []


def test_type_reports_text_under_the_floor() -> None:
    """Nothing a reader reads is smaller than the style's floor (page kit §9)."""
    bad = world_of([page(1, [text(LEFT, TOP, size=STYLE.tokens.floor_px - 1)]), plenty(2)])
    assert bad.codes("type") == ["type.below_floor"]
    good = world_of([page(1, [text(LEFT, TOP, size=STYLE.tokens.floor_px)]), plenty(2)])
    assert good.codes("type") == []


def test_junk_reports_a_stray_value_printed_as_text() -> None:
    """`undefined` on a page is a builder's mistake, not a word."""
    bad = world_of([page(1, [text(LEFT, TOP, words="undefined")]), plenty(2)])
    assert bad.codes("junk") == ["junk.stray_value"]
    good = world_of([page(1, [text(LEFT, TOP, words="a plain sentence")]), plenty(2)])
    assert good.codes("junk") == []


def test_dup_reports_a_name_printed_twice() -> None:
    """Page kit §9: a name printed twice in a row reads as a fault."""
    bad = world_of([page(1, [text(LEFT, TOP, words="Paris, Paris")]), plenty(2)])
    assert bad.codes("dup") == ["dup.repeat"]
    good = world_of([page(1, [text(LEFT, TOP, words="Paris and France")]), plenty(2)])
    assert good.codes("dup") == []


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


def test_refs_reports_a_continuation_that_does_not_pair_up() -> None:
    """`Continued on page 3` needs page 3 to say `Continued from page 1`."""
    pages = [page(1, continued_on=2), page(2, continued_from=2)]
    assert world_of(pages).codes("refs") == ["refs.continuation"]
    good = [page(1, continued_on=2), page(2, continued_from=1)]
    assert world_of(good).codes("refs") == []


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


def test_orphan_reports_a_heading_at_the_foot_of_its_column() -> None:
    """Page kit §7.3: a heading keeps the lines after it."""
    head = text(LEFT, BOTTOM - 24, role="heading", w=306)
    bad = world_of([page(1, [*plenty(1).primitives[:37], head]), plenty(2)])
    assert bad.codes("orphan") == ["orphan.heading"]
    kept = [
        *plenty(1).primitives[:36],
        text(LEFT, BOTTOM - 48, role="heading", w=306),
        text(LEFT, BOTTOM - 24, w=306),
    ]
    assert world_of([page(1, kept), plenty(2)]).codes("orphan") == []


def test_leadrepeat_reports_the_lead_in_the_cover_s_list() -> None:
    """Page kit §5: the lead appears once on the cover, never again in the list."""
    cover = page(
        1,
        [text(LEFT, TOP, item_id="a1", group_id="cover:lead")],
        role="cover",
        air=True,
        refs={"a1": 2},
    )
    assert world_of([cover, plenty(2)]).codes("leadrepeat") == ["leadrepeat.listed"]
    fine = page(
        1,
        [text(LEFT, TOP, item_id="a1", group_id="cover:lead")],
        role="cover",
        air=True,
        refs={"r1": 2},
    )
    assert world_of([fine, plenty(2)]).codes("leadrepeat") == []


def test_leadrepeat_reports_a_cover_that_does_not_mark_the_lead() -> None:
    """The cover names the lead as the lead, not as one of the others."""
    cover = page(1, [text(LEFT, TOP, words="The lead")], role="cover", air=True)
    assert world_of([cover, plenty(2)]).codes("leadrepeat") == ["leadrepeat.not_marked"]


def test_numbers_reports_a_counted_fact_that_disagrees_with_the_pool() -> None:
    """Page kit §5: the numbers are computed from the whole pool, never typed."""
    correct = {
        "numbers:longest": "Longest: The a2 title, 30 min",
        "numbers:shortest": "Shortest: The r1 title, 4 min",
        "numbers:in_all": "In all: 46 to read, 0 to watch, 0 to listen, 0 coming up",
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
    """The magazine style with the reader's colour option set to None."""
    options = [
        option.model_copy(update={"default": "None"}) if option.option_id == "colour" else option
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


def test_hole_reports_an_empty_rectangle_over_160_by_120() -> None:
    """Page kit §8: any other empty rectangle inside the content area is a defect."""
    sparse = [page(1, [text(LEFT, TOP)]), plenty(2)]
    rows = world_of(sparse).rows("hole")
    assert [row.code for row in rows] == ["hole.too_large"]
    assert rows[0].page == 1
    assert world_of(PLENTY).codes("hole") == []


def test_hole_excuses_a_page_that_breaches_and_says_so() -> None:
    """`Page.finding` is a recorded limit, not a pass (page kit §9)."""
    sparse = [
        page(1, [text(LEFT, TOP)], finding=Reason(kind="limit", code="fit.quiet_day")),
        plenty(2),
    ]
    assert world_of(sparse).codes("hole") == []


def test_hole_excuses_an_air_page_and_the_last_page() -> None:
    """The cover may breathe, and the end panel fills the last page."""
    cover = page(1, [text(LEFT, TOP)], role="cover", air=True)
    assert world_of([cover, plenty(2)]).codes("hole") == []
    short_last = [plenty(1), page(2, [text(LEFT, TOP)])]
    assert world_of(short_last).codes("hole") == []


def test_slack_reports_a_foot_over_one_sixth_of_the_page() -> None:
    """Page kit §8: slack is lawful up to one sixth of a page and no more."""
    shallow = filled(1, left=TOP + 24 * 25, right=TOP + 24 * 25)
    assert world_of([shallow, plenty(2)]).codes("slack") == ["slack.over_limit"]


def test_slack_passes_a_lawful_foot() -> None:
    """A sixth of a page, in one piece, recorded: lawful."""
    lawful = filled(1, left=TOP + 24 * 37, right=TOP + 24 * 37)
    assert lawful.slack_px == 24
    assert world_of([lawful, plenty(2)]).codes("slack") == []


def test_slack_reports_a_record_that_disagrees_with_the_page() -> None:
    """`check.mjs`'s `fit`: the record and the page must say the same thing."""
    page_one = filled(1, left=TOP + 24 * 37, right=TOP + 24 * 37).model_copy(update={"slack_px": 0})
    world = world_of([page_one, plenty(2)])
    assert world.codes("slack") == ["slack.record"]


def test_slack_leaves_a_breathing_page_to_the_air_rule() -> None:
    """A breathing page's foot is `air`'s business, so the one-sixth limit is not its."""
    cover = page(1, [text(LEFT, TOP)], role="cover", air=True, slack_px=BOTTOM - TOP - 24)
    assert world_of([cover, plenty(2)]).codes("slack") == []


def test_slack_reports_a_short_last_page() -> None:
    """Page kit §8: slack is never lawful on the last page; the panel fills it."""
    assert world_of([plenty(1), filled(2, left=TOP + 24 * 30, right=TOP + 24 * 30)]).codes(
        "slack"
    ) == ["slack.last_page"]


def test_balance_reports_two_columns_that_end_far_apart() -> None:
    """Page kit §11.1: a column that ends early beside a full one leaves a hole."""
    lopsided = filled(1, right=TOP + 24 * 25)
    rows = world_of([lopsided, plenty(2)]).rows("balance")
    assert [row.code for row in rows] == ["balance.columns"]
    assert rows[0].params["differ"] == 13 * 24
    assert world_of(PLENTY).codes("balance") == []


def test_balance_lets_a_column_differ_by_one_line() -> None:
    """The line the pour holds for `Continued on page N` is not an imbalance."""
    held = filled(2, left=BOTTOM - 24)
    held = held.model_copy(update={"continued_on": 3, "slack_px": BOTTOM - (BOTTOM - 24) - 24})
    assert world_of([plenty(1), held, plenty(3)]).codes("balance") == []


def test_air_reports_more_than_two_breathing_pages() -> None:
    """Page kit §9: only the cover and the lead opener may breathe."""
    pages = [
        plenty(1, air=True, section="lead"),
        plenty(2, air=True, section="lead"),
        plenty(3, air=True, section="lead"),
    ]
    assert world_of(pages).codes("air") == ["air.too_many"]


def test_air_reports_a_void_at_the_foot_of_a_breathing_page() -> None:
    """Page kit §9: air is never a gap left at the foot."""
    cover = page(1, [text(LEFT, TOP)], role="cover", air=True)
    assert world_of([cover, plenty(2)]).codes("air") == ["air.void_at_foot"]


def test_air_reports_a_body_page_that_breathes() -> None:
    """`air` is the cover and the lead opener, not a page that ran short."""
    assert world_of([plenty(1, air=True, section="article"), plenty(2)]).codes("air") == [
        "air.not_allowed"
    ]
