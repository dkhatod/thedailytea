"""The main article's facts-layer falsifiers: clean prose, honest deck, legal start."""

from __future__ import annotations

from app.curated.contracts.facts import BodyBlock
from app.curated.facts.body_summary import deck_with_edits
from app.curated.facts.body_text import honest_deck, legal_start, strip_citations


def block(text: str) -> BodyBlock:
    return BodyBlock(kind="paragraph", text=text, words=None, by=None, level=None, items=[])


def test_citations_are_stripped_without_touching_technical_names() -> None:
    raw = (
        "“Next-token prediction” models existed in the 1940s[1] and took effete[2] "
        "forms[3,4]. The novelty Pump1 to onboard the web. GPT-2 and Q4_K_M stayed. "
        "It was 1.5°C. [sic] remains."
    )
    cleaned = strip_citations(raw)
    assert "[1]" not in cleaned and "[3,4]" not in cleaned
    assert "Pump1" not in cleaned and "Pump " in cleaned
    assert "GPT-2" in cleaned and "Q4_K_M" in cleaned and "1.5°C" in cleaned
    assert "[sic]" in cleaned


def test_a_label_is_not_a_deck() -> None:
    raw = (
        "TL;DR: Robot Learning is falling to the bitter lesson and will go the way of "
        "large language models."
    )
    text, edits = deck_with_edits(raw, [])
    assert text == (
        "Robot Learning is falling to the bitter lesson and will go the way of "
        "large language models."
    )
    assert edits == (("chrome", "TL;DR: "),)


def test_a_junk_sentence_is_no_deck() -> None:
    assert honest_deck("This isn't uncommon.") is None
    assert honest_deck("Mach 3+ city intel for traveling the entire planet is here.") is None
    assert honest_deck(
        "Robot Learning is falling to the bitter lesson and will go the way of large models."
    )


def test_legal_start_skips_newsletter_preamble_after_the_byline_close() -> None:
    blocks = [
        block("Our newly revamped, comprehensive guide is here."),
        block("We don't run ads, and we don't use affiliate links."),
        block("— Jonah & Erin"),
        block("Blackbird Spyplane coming to you today with a special bulletin."),
        block("Here is a gift link to read it."),
        block(
            "They'd noticed that over the past year all kinds of people have gotten very "
            "interested in taste, what it is, how it works and whether it will remain the "
            "exclusive property of a small group of people forever and ever."
        ),
    ]
    assert legal_start(blocks) == 5


def test_a_normal_article_starts_at_zero() -> None:
    assert legal_start([block("Two months ago, I got a new laptop."), block("It broke.")]) == 0


#: The addresses the five real days print, and the one shape that must keep its digit.
ADDRESSES = (
    (
        "/api/v1/openapi.json",
        "Every server describes its API at /api/v1/openapi.json (OpenAPI 3.1).",
    ),
    ("docs/v2/schema.json", "The same file is docs/v2/schema.json and an asset of every release."),
    (
        "https://example.com/v3/posts",
        "Read it at https://example.com/v3/posts before the change lands.",
    ),
    ("opentodo-data:/data", "It keeps its data in opentodo-data:/data on the host."),
)


def test_a_digit_inside_an_address_is_never_a_footnote() -> None:
    """`/api/v1/openapi.json` is one token, not `api/v` and a welded footnote `1` (FX5).

    The rule exists for "Pump1", where a page welds its footnote digit to a lower-case word.
    An address, a path and a code token are not words: a digit inside one is part of it, and
    losing it prints a URL the reader cannot follow.
    """
    for address, raw in ADDRESSES:
        assert address in strip_citations(raw), raw


def test_a_welded_footnote_digit_is_still_stripped() -> None:
    """The rule keeps its own case: a digit welded to a word is the page's, and goes."""
    assert strip_citations("The novelty Pump1 to onboard the web.") == (
        "The novelty Pump to onboard the web."
    )
    assert strip_citations("Two forms2 of it.") == "Two forms of it."


def test_a_version_number_keeps_its_digit_too() -> None:
    """`Qwen3.8-27B`, not `Qwen.8-27B`: a digit before a point is part of the number (FX5).

    Found at 100 % on day-2026-11-28 A4 p3: the subhead printed `Qwen.8-27B in 7.2 GB` for
    `Qwen3.8-27B in 7.2 GB`, because `\\b` falls between `3` and `.`.
    """
    for raw, kept in (
        ("Qwen3.8-27B in 7.2 GB", "Qwen3.8-27B"),
        ("released as v1.2 of the tool", "v1.2"),
        ("a 3.11 kernel and a 1.5°C target", "3.11"),
    ):
        assert kept in strip_citations(raw), raw
    assert strip_citations("The novelty Pump1 to onboard the web.") == (
        "The novelty Pump to onboard the web."
    )
