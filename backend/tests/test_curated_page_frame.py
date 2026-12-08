"""The page's frame that a fetched body still carries (lane Chrome3, extends TASK-DK0463).

The a4-p11 fault printed a whole publisher page as one item's body: the section mega-menus
(one label per list item), the share rail, the footer rails, "Part Of<story>see all
updates", a standalone "Image: <name>", and the shelves behind rail headings. None of it
is a site's name: each shape is judged by what it is and by the page repeating it.

Every rule here has a preserve case where the same shape is the writer's own words: a
poem's stanza, a recipe's ingredients, numbered headings, a code block, a run of
label-shaped headings that is a real listing, a list of names, "iPhone", "YouTube".
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.common import Reason
from app.curated.facts import StoredVersion, build_facts, chrome_vocab
from app.curated.facts.chrome_vocab import UI_VERBS
from app.curated.facts.frame_signals import (
    credit_only,
    label,
    menu_items,
    rail_heading,
    widget_join,
)
from app.curated.facts.page_frame import unrecoverable

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)
STORY = "The council approved the budget after a long debate in the old town hall."
MORE = "The mayor said the vote would be published on Tuesday morning."


def version(body: list[dict], *, summary: str = "A standfirst about the vote.") -> StoredVersion:
    payload: dict[str, object] = {
        "title": "A council vote",
        "url": "https://news.example.test/council-vote",
        "author": "Ana Ruiz",
        "summary": summary,
        "body": body,
    }
    return StoredVersion(
        item_id="frame-1",
        version_id="frame-v1",
        source_id="news",
        plugin_id="rss",
        type="article",
        payload=payload,
        title="A council vote",
        url="https://news.example.test/council-vote",
        published_at=AT,
        outlet="News",
    )


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def listing(*items: str) -> dict:
    return {"kind": "list", "items": list(items)}


def heading(text: str) -> dict:
    return {"kind": "heading", "text": text, "level": 2}


def texts(facts: object) -> list[str]:
    return [block.text or " ".join(block.items) for block in facts.body]  # type: ignore[attr-defined]


def edits_of(facts: object) -> list[str]:
    return [edit.text for edit in facts.body_edits]  # type: ignore[attr-defined]


# --- the shape predicates, read alone ---------------------------------------------


def test_a_menu_label_is_a_short_line_with_no_sentence_and_no_function_word() -> None:
    assert label("SportsExpand")
    assert label("See all sports")
    assert label("GadgetsCloseGadgets")
    assert not label("The council approved the budget after a long debate.")
    assert not label("Whose woods these are I think I know")


def test_the_ui_verb_class_is_one_named_corpus_learned_constant() -> None:
    # The class, not one publisher's phrase list: score.py learned the right-hand side of
    # the weld from 322 open-corpus items (`evidence/chrome3/score.py`).
    assert isinstance(UI_VERBS, frozenset)
    assert {"expand", "close", "follow", "share", "link", "gift"} <= UI_VERBS
    assert "score.py" in (chrome_vocab.__doc__ or "")


def test_a_ui_verb_is_what_convicts_a_weld_not_any_capital() -> None:
    assert widget_join("FollowFollow")
    assert widget_join("GadgetsCloseGadgets")
    assert not widget_join("iPhone sales fell again")
    assert not widget_join("YouTube is a video site.")
    assert not widget_join("McDonald's opened a branch.")


def test_a_menu_is_a_list_of_labels_carrying_one_page_control() -> None:
    assert menu_items(["SportsExpand", "Football", "Tennis", "See all sports"])
    assert menu_items(["Link", "Share", "Gift"])
    assert not menu_items(["Alice", "Bob", "Carol"])
    assert not menu_items(["2 tbsp olive oil", "1 onion", "Salt"])


def test_a_standalone_image_credit_is_a_credit_and_a_captioned_sentence_is_not() -> None:
    assert credit_only("Image: The Verge")
    assert credit_only("Photograph: Ana Ruiz")
    assert not credit_only("Image: The Verge photographers covered the vote on Tuesday.")
    assert not credit_only("The image was taken by a reader.")


def test_a_rail_heading_is_the_page_s_own_title_not_the_article_s_section() -> None:
    assert rail_heading("Related")
    assert rail_heading("Most Popular")
    assert rail_heading("More in: Nvidia")
    assert not rail_heading("Related work")
    assert not rail_heading("What the council did next")


def test_the_floor_states_a_reason_and_is_the_one_rule() -> None:
    reason = unrecoverable(kept_words=12, removed_blocks=8, removed_words=90)
    assert reason == Reason(
        kind="facts",
        code="body.unrecoverable",
        params={"kept_words": 12, "removed_blocks": 8},
    )
    assert unrecoverable(kept_words=12, removed_blocks=0, removed_words=90) is None
    # A short article that lost one label still holds more than it lost: not this rule.
    assert unrecoverable(kept_words=12, removed_blocks=1, removed_words=6) is None


# --- the body rules, through the builder ------------------------------------------


def test_a_menu_list_is_removed_as_one_edit_and_leaves_the_prose() -> None:
    facts = build_facts(
        version(
            [
                listing("SportsExpand", "Football", "Tennis", "See all sports"),
                paragraph(STORY),
                paragraph(MORE),
            ]
        )
    )
    assert texts(facts) == [STORY, MORE]
    assert len(facts.body_edits) == 1
    assert facts.body_edits[0].kind == "chrome"
    assert "SportsExpand" in facts.body_edits[0].text


def test_a_menu_split_into_paragraphs_is_removed_as_one_edit() -> None:
    facts = build_facts(
        version(
            [
                paragraph("See all sports"),
                paragraph("GadgetsCloseGadgets"),
                paragraph("FollowFollow"),
                paragraph("See All Gadgets"),
                paragraph(STORY),
            ]
        )
    )
    assert texts(facts) == [STORY]
    assert len(facts.body_edits) == 1
    assert "FollowFollow" in facts.body_edits[0].text


def test_a_share_rail_is_removed() -> None:
    facts = build_facts(version([listing("Link", "Share", "Gift"), paragraph(STORY)]))
    assert texts(facts) == [STORY]
    assert [edit.kind for edit in facts.body_edits] == ["chrome"]


def test_a_widget_join_never_survives() -> None:
    facts = build_facts(
        version(
            [
                paragraph("Part OfThe mayor resigned. What happens next?see all updates"),
                paragraph(STORY),
            ]
        )
    )
    assert texts(facts) == [STORY]


def test_a_standalone_credit_goes_and_the_sentence_beside_it_stays() -> None:
    facts = build_facts(
        version(
            [
                paragraph("Image: The Verge"),
                paragraph("The council approved the budget. Image: The Verge"),
                paragraph(STORY),
            ]
        )
    )
    assert texts(facts) == ["The council approved the budget. Image: The Verge", STORY]


def test_a_rail_heading_and_its_shelf_are_removed_together() -> None:
    facts = build_facts(
        version(
            [
                heading("Related"),
                listing(
                    "What the budget means for schools",
                    "The mayor's long week",
                    "A council divided",
                    "What happens next",
                ),
                paragraph(STORY),
                paragraph(MORE),
                paragraph("The mayor said the vote would be published on Tuesday morning."),
                paragraph("The council will meet again on Thursday to agree the details."),
                paragraph("Opposition members said they would examine the budget line by line."),
            ]
        )
    )
    assert texts(facts)[0] == STORY
    assert all(edit.kind == "chrome" for edit in facts.body_edits)


def test_the_heading_over_removed_furniture_goes_with_it() -> None:
    facts = build_facts(
        version(
            [
                heading("Our Sites"),
                listing("One", "Two", "Three", "Four", "Five"),
                paragraph(STORY),
            ]
        )
    )
    assert texts(facts) == [STORY]


# --- the preserve cases: the writer's own short lines -----------------------------


def test_a_poem_stanza_keeps_every_word() -> None:
    lines = [
        "The harbour at dusk",
        "a gull on the rail",
        "the tide going out",
        "and no one to tell",
    ]
    facts = build_facts(version([paragraph(line) for line in lines]))
    assert texts(facts) == lines
    assert facts.body_edits == []


def test_an_ingredient_list_keeps_every_word() -> None:
    facts = build_facts(
        version(
            [
                paragraph("Ingredients"),
                listing("2 tbsp olive oil", "1 onion", "400 g tomatoes", "Salt"),
                paragraph("Heat the oil and soften the onion."),
            ]
        )
    )
    assert "2 tbsp olive oil" in texts(facts)[1]


def test_numbered_headings_are_kept() -> None:
    lines = ["1. Introduction", "2. The budget", "3. What happens next"]
    facts = build_facts(version([heading(line) for line in lines] + [paragraph(STORY)]))
    assert texts(facts)[:3] == lines


def test_a_run_of_label_shaped_headings_is_a_real_listing_and_stays() -> None:
    # A real article's IRL meetup listing: country, city, host, over and over. Heading
    # shape alone would delete it, so heading runs are never judged by run shape.
    lines = ["Qatar", "DOHA", "Location: Park", "Japan", "NAKAMEGURO", "Location: Cafe"]
    facts = build_facts(version([heading(line) for line in lines]))
    assert texts(facts) == lines
    assert facts.body_edits == []


def test_a_real_list_of_names_is_kept() -> None:
    facts = build_facts(version([listing("Alice", "Bob", "Carol"), paragraph(STORY)]))
    assert "Alice" in " ".join(texts(facts))


def test_a_prose_line_about_a_phone_is_kept() -> None:
    line = "The iPhone is the only phone the shop sells."
    facts = build_facts(version([paragraph(line), paragraph(STORY)]))
    assert line in texts(facts)


def test_a_sentence_that_uses_a_menu_word_is_kept() -> None:
    line = "She asked him to share the report with the committee."
    facts = build_facts(version([paragraph(line), paragraph(STORY)]))
    assert line in texts(facts)


# --- the owner's floor: short entry, never dropped, never minutes ------------------


def test_a_body_below_the_floor_keeps_its_sentence_and_states_unrecoverable() -> None:
    body = [
        paragraph("SportsExpand"),
        paragraph("GadgetsCloseGadgets"),
        paragraph("FollowFollow"),
        paragraph("See All Gadgets"),
        paragraph("The mayor resigned on Tuesday."),
    ]
    facts = build_facts(version(body, summary=""))
    assert facts.title == "A council vote", "a below-floor body is not dropped"
    assert facts.body == [], "a short entry is never a full page"
    assert "The mayor resigned on Tuesday." in (facts.deck or "")
    assert "Read it at News." in (facts.deck or "")
    assert facts.length is None, "a short entry prints no minutes"
    removed = len(facts.body_edits)
    kept = sum(block.words or 0 for block in facts.body)
    reason = unrecoverable(
        kept_words=kept,
        removed_blocks=removed,
        removed_words=sum(len(edit.text.split()) for edit in facts.body_edits),
    )
    assert reason is not None and reason.code == "body.unrecoverable"


def test_a_code_block_is_untouched() -> None:
    code = {"kind": "code", "text": "def share(x):\n    return x << 2\n"}
    facts = build_facts(version([code, paragraph(STORY)]))
    assert any(block.kind == "code" for block in facts.body)
    assert not any(edit.text.startswith("def share") for edit in facts.body_edits)


def test_a_listing_row_with_a_field_and_its_value_is_kept() -> None:
    # A real article's IRL meetup listing prints one field per line; a control prints no
    # colon inside it, so a row is never a label.
    rows = [
        "Time: Saturday, November 14th, 3:00 PM",
        "Location: The park at the bottom of the valley",
        "Contact: Ana Ruiz",
    ]
    facts = build_facts(version([paragraph(row) for row in rows]))
    assert texts(facts) == rows
    assert facts.body_edits == []


def test_a_field_the_page_prints_alone_is_not_a_menu() -> None:
    assert not label("Contact: Ana Ruiz")
    assert not label("Time: Saturday, 3:00 PM")
    assert menu_items(["Contact: Ana", "Contact: Bo", "Contact: Cy"]) is False
