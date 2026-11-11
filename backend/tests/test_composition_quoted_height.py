"""DK0282: a paragraph that carries a pull quote is measured by its own row.

A device is a second row on the same source block id, so a map keyed by block id could answer a
question about a paragraph with the paragraph's *quote*: the quote's height (40) where the reader
gets 200, and one line where the paragraph has eight. These tests ask the paginator's own lookup
(`_rows_by_block`, `_text_lines`) and its own findings, not a re-derivation of either.
"""

from __future__ import annotations

from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Item, _rows_by_block, _text_lines, paginate

QUOTE_PX = 40.0
PARAGRAPH_PX = 200.0
PARAGRAPH_LINES = 8
SENTENCE = "A sentence the paper repeats, quoted whole on the page that carries it."


def quoted(**overrides) -> list[Item]:
    """One paragraph and the pull quote that repeats it, as `_with_devices` appends them."""
    row = {
        "block": 0,
        "kind": "paragraph",
        "height": PARAGRAPH_PX,
        "lines": PARAGRAPH_LINES,
        "text": SENTENCE,
    }
    row.update(overrides)
    return [
        Item(**row),
        Item(row["block"], "device", QUOTE_PX, device="pull_quote"),
    ]


def test_the_block_is_measured_by_its_own_row_and_not_by_its_quote():
    rows = _rows_by_block(quoted())
    assert rows[0].kind == "paragraph", f"the lookup answered with {rows[0].kind}"
    assert rows[0].height == PARAGRAPH_PX, f"the block is {rows[0].height}px tall, not its quote"
    assert _text_lines((0,), rows, A4) == PARAGRAPH_LINES, "eight lines, not the quote's one"


def test_a_page_that_ends_on_a_quoted_paragraph_is_not_called_short():
    lead = Item(0, "paragraph", A4.capacity(1) - 10.0, lines=20, text="Lead " * 60)
    fit = paginate([lead, *quoted(block=1)], A4, max_pages=10)

    assert [page.blocks for page in fit.pages] == [(0,), (1,)], fit.pages
    short = [finding.params for finding in fit.findings if finding.code == "pagination.short-page"]
    assert short == [], f"the last page was called short: {short}"


def test_a_front_page_of_a_quoted_paragraph_holds_a_reader_start():
    fit = paginate(quoted(), A4, max_pages=10)

    assert [page.blocks for page in fit.pages] == [(0,)], fit.pages
    assert [f for f in fit.findings if f.code == "pagination.front-short"] == [], (
        "eight readable lines are a start"
    )
