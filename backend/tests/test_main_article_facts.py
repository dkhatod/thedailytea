"""The main article's facts-layer falsifiers: clean prose, honest deck, legal start."""

from __future__ import annotations

from app.curated.contracts.facts import BodyBlock
from app.curated.facts.body_chrome import legal_start, strip_citations
from app.curated.facts.body_summary import deck_with_edits
from app.curated.flow.main_article import honest_deck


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
