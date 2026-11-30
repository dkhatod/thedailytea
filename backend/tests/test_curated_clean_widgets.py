"""Widget furniture in a fetched body: removal by shape, with the prose kept.

The real blocks are a minimal extract of one CNN story (`fixtures/body_clean`); every
other case is a neighbouring shape from the all-corpus survivor sweep. Each removal
has a preserve case: an editorial line that shares the shape must still print.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.body import cleaned
from app.curated.facts.body_chrome import page_chrome

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures/body_clean/cnn-2026-11-15-furniture.json").read_text()
)
RAW = FIXTURE["payload"]["body"]
AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)

PROSE_ONE = "One of the US Army soldiers that survived an Iranian strike"
PROSE_TWO = "The six US Army Reserve soldiers killed in the strike"
CAPTION = "US Army Maj. Stephen Ramsbottom, who was injured in an Iranian drone strike"
FOOTER = "Terms of Use Privacy Policy Ad Choices"
CARD_TITLE = "Iran\u2019s pursuit of nuclear knowledge and America\u2019s quest to stop it"


def printed(body: object) -> list[str]:
    """The words a cleaned body would print, block by block."""
    result = cleaned(body)
    return [
        block.text or " ".join(block.items)
        for block in result.blocks
        if block.kind != "image"
    ]


def version(body: list[dict]) -> StoredVersion:
    """The real item's payload with a chosen body, as the builder receives it."""
    payload = {**FIXTURE["payload"], "body": body}
    return StoredVersion(
        item_id=FIXTURE["provenance"]["item_id"],
        version_id=FIXTURE["provenance"]["version_id"],
        source_id="cnn",
        plugin_id="rss",
        type="article",
        payload=payload,
        title=str(payload["title"]),
        url=str(payload["url"]),
        published_at=AT,
        outlet="CNN",
    )


# --- the real furniture and its guards -------------------------------------------


def test_feedback_heading_and_its_form_go_together() -> None:
    result = cleaned(RAW)
    texts = [block.text or "" for block in result.blocks]
    assert "CNN values your feedback" not in texts
    assert not any("How relevant is this ad" in text for text in texts)
    assert any(
        kind == "chrome" and "How relevant is this ad" in text for kind, text in result.edits
    )


def test_ad_feedback_line_at_the_head_is_not_printed() -> None:
    result = cleaned(RAW)
    texts = [block.text or "" for block in result.blocks]
    assert not any("deadly Iranian strike | CNN Politics Ad Feedback" in t for t in texts)
    assert any(kind == "links" and "Ad Feedback" in text for kind, text in result.edits)


def test_topic_link_line_under_the_feedback_form_is_not_printed() -> None:
    assert not any("Elections 2026 Trump Facts First" in text for text in printed(RAW))


def test_share_tail_goes_but_the_photo_caption_stays() -> None:
    result = cleaned(RAW)
    texts = [block.text or "" for block in result.blocks]
    caption = [text for text in texts if text.startswith(CAPTION)]
    assert len(caption) == 1
    assert "Thomas Peipert/AP/File" in caption[0]
    assert "See all topics" not in caption[0]
    assert any(
        kind == "links" and text.startswith("US military Federal agencies")
        for kind, text in result.edits
    )


def test_topic_and_share_run_goes_as_links() -> None:
    result = cleaned(RAW)
    assert not any("Threads Link Copied!" in text for text in printed(RAW))
    assert any(kind == "links" and "See all topics" in text for kind, text in result.edits)


def test_footer_link_list_goes_as_links() -> None:
    result = cleaned(RAW)
    assert not any(FOOTER in text for text in printed(RAW))
    assert any(kind == "links" and FOOTER in text for kind, text in result.edits)


def test_promo_card_run_goes_with_its_label_picture_and_title() -> None:
    result = cleaned(RAW)
    texts = [block.text or "" for block in result.blocks]
    assert not any("STREAMING NOW" in text for text in texts)
    assert CARD_TITLE not in texts
    assert not any(
        block.picture is not None and "svodiatb" in (block.picture.url or "")
        for block in result.blocks
    )
    assert any(kind == "promo" and CARD_TITLE in text for kind, text in result.edits)


def test_the_two_article_paragraphs_survive_the_clean() -> None:
    texts = printed(RAW)
    assert any(text.startswith(PROSE_ONE) for text in texts)
    assert any(text.startswith(PROSE_TWO) for text in texts)


def test_the_builder_records_the_new_removals_with_existing_kinds() -> None:
    facts = build_facts(version(RAW))
    edits = facts.body_edits
    assert any(edit.kind == "links" and FOOTER in edit.text for edit in edits)
    assert any(edit.kind == "links" and "See all topics" in edit.text for edit in edits)
    assert any(edit.kind == "promo" and CARD_TITLE in edit.text for edit in edits)
    assert any(PROSE_ONE in (block.text or "") for block in facts.body)


# --- neighbouring shapes from the corpus sweep -----------------------------------


def test_numeric_social_stats_list_is_kept() -> None:
    stats = (
        "1 facebook.com 2,177,943 673 2 youtube.com 421,041 31 "
        "3 instagram.com 392,625 92 4 linkedin.com 353,504 27"
    )
    assert stats in printed([{"kind": "paragraph", "text": stats}])


def test_editorial_note_mentioning_two_networks_is_kept() -> None:
    note = (
        "Notes: The Facebook group contains a link for the Whatsapp group "
        "where updates will be sent if required"
    )
    assert note in printed([{"kind": "paragraph", "text": note}])


def test_an_editorial_title_case_line_without_a_control_is_kept() -> None:
    line = "Elections 2026 Trump Facts First Redistricting Tracker"
    assert line in printed([{"kind": "paragraph", "text": line}])


# --- the shared vocabulary root cause --------------------------------------------


def test_page_chrome_reads_the_fetched_page_phrase_table() -> None:
    assert page_chrome("Terms of Use") is True


def test_a_read_more_control_goes_but_the_source_sentence_stays() -> None:
    """The phrase finds the control; a sentence that names something else is the source's."""
    assert page_chrome("Read more About Us") is True
    assert page_chrome("Read more about the harbour board's plan") is False


def test_prose_that_happens_to_say_part_of_or_cookie_is_kept() -> None:
    first = (
        "Someone registers its ending again. The part of a Bitly link after the slash "
        "is called the back-half. Bitly generates one at random, or the user types a "
        "custom one. If an old link stops existing and its back-half can be claimed, "
        "whoever claims it decides where every tweet, email, PDF and printed QR code "
        "carrying that link now leads. No password is stolen and no account is touched, "
        "so the brand that posted the link sees nothing wrong."
    )
    second = (
        "Run the same forty passive checks against your own domain: TLS and "
        "certificates, security headers, SPF and DMARC, cookies before consent, and "
        "what your stack quietly reveals. A grade out of 100 in about fifteen seconds."
    )
    facts = build_facts(version([{"kind": "paragraph", "text": text} for text in (first, second)]))
    assert all(text in [block.text for block in facts.body] for text in (first, second))
    assert not any(edit.kind == "chrome" for edit in facts.body_edits)


def test_a_long_prose_paragraph_opening_with_part_of_is_kept() -> None:
    prose = (
        "Part of what makes friendship drift, I think, is the gradual loss of shared "
        "context. As we age, new characters enter, new storylines unfold, and it becomes "
        "harder to translate them to someone no longer embedded into your everyday world. "
        "The simple question is how we find our way back to one another."
    )
    facts = build_facts(version([{"kind": "paragraph", "text": prose}]))
    assert [block.text for block in facts.body] == [prose]
    assert not any(edit.kind in ("chrome", "links", "promo") for edit in facts.body_edits)


def test_a_footer_label_paragraph_goes_through_the_builder() -> None:
    facts = build_facts(
        version(
            [
                {"kind": "paragraph", "text": "Terms of Use"},
                {"kind": "paragraph", "text": PROSE_ONE},
            ]
        )
    )
    assert not any("Terms of Use" in (block.text or "") for block in facts.body)
    assert any(edit.kind == "chrome" and edit.text == "Terms of Use" for edit in facts.body_edits)


def test_a_repo_readme_about_widget_goes_but_an_editors_about_heading_stays() -> None:
    """Two facts remove the nav widget; the same word in prose is the writer's."""
    images = [{"kind": "image", "url": "https://example.com/a.jpg"}] * 3
    breadcrumbs = {
        "kind": "list",
        "items": ["ShinMegamiBoson", "lookatmyquant"],
    }
    body = [
        {"kind": "heading", "text": "About", "level": 2},
        breadcrumbs,
        *images,
        {"kind": "heading", "text": "About the town", "level": 2},
        {"kind": "paragraph", "text": "About the town, the council voted at eight."},
    ]
    texts = printed(body)
    assert "About" not in texts
    assert any("About the town, the council voted at eight." in one for one in texts)
    assert any(one == "About the town" for one in texts)
