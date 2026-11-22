"""Source furniture in a body: each removal must be a recorded BodyEdit.

The shapes are synthetic, taken from the classes mined over every stored corpus
version; no source text is copied here. Each rule has a preserve case where the
same words are the writer's prose.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.facts import BodyEdit
from app.curated.facts import StoredVersion, build_facts

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)
STORY = "The council approved the budget after a long debate in the old town hall."
MORE = "The mayor said the vote would be published on Tuesday morning."


def version(
    body: list[dict],
    *,
    summary: str = STORY,
    source_name: str | None = None,
    url: str = "https://news.example.test/council-vote",
) -> StoredVersion:
    payload: dict[str, object] = {
        "title": "A council vote",
        "url": url,
        "author": "Ana Ruiz",
        "summary": summary,
        "body": body,
    }
    if source_name is not None:
        payload["source_name"] = source_name
    return StoredVersion(
        item_id="clean-1",
        version_id="clean-v1",
        source_id="news",
        plugin_id="rss",
        type="article",
        payload=payload,
        title="A council vote",
        url=url,
        published_at=AT,
        outlet="News",
    )


def text_of(facts: object) -> list[str]:
    return [
        block.text or " ".join(block.items)
        for block in facts.body  # type: ignore[attr-defined]
    ]


# --- logo alt and navigation crumbs ----------------------------------------------


def test_a_logo_alt_line_in_the_body_is_removed_with_an_edit() -> None:
    logo = "HarbourHarbour logo."
    facts = build_facts(
        version(
            [
                {"kind": "paragraph", "text": logo},
                {"kind": "paragraph", "text": STORY},
                {"kind": "paragraph", "text": MORE},
            ],
            summary="A different standfirst about the vote.",
            source_name="Harbour",
        )
    )
    assert logo not in text_of(facts)
    assert BodyEdit(kind="chrome", text=logo) in facts.body_edits


def test_a_logo_line_is_removed_when_only_the_domain_names_its_brand() -> None:
    logo = "HarbourHarbour logo."
    facts = build_facts(
        version(
            [{"kind": "paragraph", "text": logo}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
            url="https://www.harbour.test/council-vote",
        )
    )
    assert logo not in text_of(facts)
    assert BodyEdit(kind="chrome", text=logo) in facts.body_edits


def test_an_unnamed_logo_line_is_kept_when_no_source_evidence_names_it() -> None:
    logo = "HarbourHarbour logo."
    facts = build_facts(
        version(
            [{"kind": "paragraph", "text": logo}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
        )
    )
    assert logo in text_of(facts)
    assert not facts.body_edits


def test_a_sentence_about_a_logo_is_kept() -> None:
    line = "The museum keeps the old harbour logo in its archive."
    facts = build_facts(
        version(
            [{"kind": "paragraph", "text": line}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
        )
    )
    assert line in text_of(facts)
    assert not facts.body_edits


def test_a_crumb_row_in_the_body_is_removed_with_an_edit() -> None:
    crumbs = "About//Portfolio//Blog//Contact"
    facts = build_facts(
        version(
            [
                {"kind": "paragraph", "text": crumbs},
                {"kind": "paragraph", "text": STORY},
            ],
            summary="A different standfirst about the vote.",
        )
    )
    assert crumbs not in text_of(facts)
    assert BodyEdit(kind="chrome", text=crumbs) in facts.body_edits


def test_a_spaced_editorial_separator_is_kept() -> None:
    line = "The map prints North // South along the faded margin."
    facts = build_facts(
        version(
            [{"kind": "paragraph", "text": line}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
        )
    )
    assert line in text_of(facts)
    assert not facts.body_edits


# --- footnote backrefs -----------------------------------------------------------


def test_trailing_footnote_backrefs_are_removed_with_one_edit_each() -> None:
    first = "The council met in April. \u21a9"
    second = "The vote was delayed. \u21a9\ufe0e"
    facts = build_facts(
        version(
            [{"kind": "list", "items": [first, second]}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
        )
    )
    printed = text_of(facts)
    assert any("council met in April" in item and "\u21a9" not in item for item in printed)
    assert any("vote was delayed" in item and "\u21a9\ufe0e" not in item for item in printed)
    assert any(edit.kind == "chrome" and "\u21a9" in edit.text for edit in facts.body_edits)
    assert any(edit.kind == "chrome" and "\u21a9\ufe0e" in edit.text for edit in facts.body_edits)


def test_a_single_editors_arrow_is_kept() -> None:
    item = "Readers may return to the first page \u21a9 when the index is clear."
    facts = build_facts(
        version(
            [{"kind": "list", "items": [item, STORY]}, {"kind": "paragraph", "text": MORE}],
            summary="A different standfirst about the vote.",
        )
    )
    assert any(item in printed for printed in text_of(facts))
    assert not facts.body_edits


def test_an_arrow_inside_code_is_kept() -> None:
    snippet = "const next = value; // <- keep this token"
    facts = build_facts(
        version(
            [{"kind": "code", "text": snippet}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
        )
    )
    assert snippet in text_of(facts)
    assert not facts.body_edits


# --- doubled author, navigation as prose -----------------------------------------


def test_a_doubled_author_line_is_removed_with_an_edit() -> None:
    byline = "By Ana Ruiz By Ana Ruiz"
    facts = build_facts(
        version(
            [
                {"kind": "paragraph", "text": byline},
                {"kind": "paragraph", "text": STORY},
                {"kind": "paragraph", "text": MORE},
            ],
            summary="A different standfirst about the vote.",
        )
    )
    assert byline not in text_of(facts)
    assert BodyEdit(kind="chrome", text=byline) in facts.body_edits


def test_a_writer_who_interviews_herself_is_kept() -> None:
    line = "Ana Ruiz interviewed Ana Ruiz about the vote."
    facts = build_facts(
        version(
            [{"kind": "paragraph", "text": line}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
        )
    )
    assert line in text_of(facts)
    assert not facts.body_edits


def test_a_navigation_row_printed_as_body_is_removed_with_an_edit() -> None:
    row = "Politics Watch Listen Subscribe Sign in My Account"
    facts = build_facts(
        version(
            [
                {"kind": "paragraph", "text": row},
                {"kind": "paragraph", "text": STORY},
                {"kind": "paragraph", "text": MORE},
            ],
            summary="A different standfirst about the vote.",
        )
    )
    assert row not in text_of(facts)
    assert BodyEdit(kind="chrome", text=row) in facts.body_edits


def test_an_editorial_sentence_using_those_words_is_kept() -> None:
    line = "Politics watchers listen closely as the mayor signs the account bill."
    facts = build_facts(
        version(
            [{"kind": "paragraph", "text": line}, {"kind": "paragraph", "text": STORY}],
            summary="A different standfirst about the vote.",
        )
    )
    assert line in text_of(facts)
    assert not facts.body_edits


# --- a deck that repeats a non-paragraph first block -----------------------------


def test_a_deck_repeating_a_quote_first_block_removes_the_block_with_an_edit() -> None:
    facts = build_facts(
        version(
            [
                {"kind": "quote", "text": STORY},
                {"kind": "paragraph", "text": MORE},
            ]
        )
    )
    printed = text_of(facts)
    assert printed == [MORE]
    assert any(edit.kind == "chrome" and STORY in edit.text for edit in facts.body_edits)


def test_a_deck_repeating_a_heading_first_block_removes_the_block_with_an_edit() -> None:
    facts = build_facts(
        version(
            [
                {"kind": "heading", "text": STORY},
                {"kind": "paragraph", "text": MORE},
            ]
        )
    )
    assert text_of(facts) == [MORE]
    assert any(edit.kind == "chrome" and STORY in edit.text for edit in facts.body_edits)


def test_a_deck_that_does_not_repeat_the_first_block_is_kept() -> None:
    facts = build_facts(
        version(
            [
                {"kind": "quote", "text": "A different opening for the article."},
                {"kind": "paragraph", "text": MORE},
            ]
        )
    )
    assert text_of(facts) == ["A different opening for the article.", MORE]
    assert not facts.body_edits
