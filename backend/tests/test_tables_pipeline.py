"""A table survives the pipeline: filter, storage, facts, counting (bar 2)."""

from __future__ import annotations

import json
from pathlib import Path

from thedailytea_sdk.blocks import block_word_texts, html_to_blocks
from thedailytea_sdk.feedparse import article_blocks
from thedailytea_sdk.fullstory import _body_words, _clean_block

FIXTURES = Path(__file__).parent / "fixtures" / "tables"
LATENT_WORDS = 141  # stated fixture number: header + cells, counted below


def test_feed_fragment_keeps_table() -> None:
    html = "<p>Intro words here for the story.</p>" + (FIXTURES / "latent-table.html").read_text()
    blocks = article_blocks(html, page=False)
    tables = [b for b in blocks if b.get("kind") == "table"]
    assert len(tables) == 1
    header = tables[0]["header"]
    assert isinstance(header, list)
    assert header[:2] == ["", "Gemini Decision 1"]


def test_fetched_page_keeps_table() -> None:
    page = (FIXTURES / "latent-page.html").read_text()
    blocks = article_blocks(page, url="https://latent.space/p/decision-models-security/", page=True)
    tables = [b for b in blocks if b.get("kind") == "table"]
    assert len(tables) == 1, [b.get("kind") for b in blocks]
    header = tables[0]["header"]
    assert isinstance(header, list)
    assert header == ["", "Gemini Decision 1", "Jev 1.14", "Clef", "Winner"]
    rows = tables[0]["rows"]
    assert isinstance(rows, list)
    assert any(isinstance(row, dict) and row.get("band") for row in rows)


def test_synthetic_page_fragment_keeps_table_through_extraction_guard() -> None:
    body = "".join(
        f"<p>Paragraph {i} with enough ordinary prose words to read as an article body here.</p>"
        for i in range(12)
    )
    html = (
        f"<html><head><title>T</title></head><body><nav>Menu Home Subscribe</nav>"
        f"<article><h1>Heading</h1>{body}"
        "<table><tr><th>Name</th><th>Score</th></tr>"
        "<tr><td>Alpha</td><td>6.1%</td></tr></table></article></body></html>"
    )
    blocks = article_blocks(html, page=True)
    assert any(b.get("kind") == "table" for b in blocks), [b.get("kind") for b in blocks]


def test_fullstory_roundtrip_and_word_count_exactly_once() -> None:
    table = html_to_blocks((FIXTURES / "latent-table.html").read_text())[0]
    stored = json.loads(json.dumps(_clean_block(table)))
    assert stored["kind"] == "table"
    assert stored["header"] == table["header"]
    assert stored["rows"] == table["rows"]
    counted = _body_words([stored])
    direct = sum(len(text.split()) for text in block_word_texts(table))
    assert counted == direct == LATENT_WORDS


def test_facts_cleaned_carries_table_with_its_words() -> None:
    from app.curated.facts.body import cleaned

    table = html_to_blocks((FIXTURES / "latent-table.html").read_text())[0]
    body = cleaned([{"kind": "paragraph", "text": "Lead in."}, table])
    tables = [b for b in body.blocks if b.kind == "table"]
    assert len(tables) == 1
    assert tables[0].header == ["", "Gemini Decision 1", "Jev 1.14", "Clef", "Winner"]
    assert tables[0].words == LATENT_WORDS
    assert sum(len(t.split()) for t in tables[0].word_texts()) == LATENT_WORDS


def test_table_only_article_survives_facts() -> None:
    from app.curated.facts.body import cleaned

    table = html_to_blocks((FIXTURES / "latent-table.html").read_text())[0]
    body = cleaned([table])
    assert [b.kind for b in body.blocks] == ["table"]
