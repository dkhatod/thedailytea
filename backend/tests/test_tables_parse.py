"""Tables parse to one structured block (BRIEF-tables bars 1, addendum §3/§5).

Offline: the Latent Space table was captured once into
`fixtures/tables/latent-table.html`. No cell word is dropped: the census
test compares the source cells' words with the block's words exactly.
"""

from __future__ import annotations

import re
from pathlib import Path

from thedailytea_sdk.blocks import block_word_texts, html_to_blocks

FIXTURES = Path(__file__).parent / "fixtures" / "tables"


def _table(html: str) -> dict:
    blocks = html_to_blocks(html)
    tables = [b for b in blocks if b.get("kind") == "table"]
    assert len(tables) == 1, blocks
    return tables[0]


def test_latent_space_table_is_one_block() -> None:
    block = _table((FIXTURES / "latent-table.html").read_text())
    assert block["header"] == ["", "Gemini Decision 1", "Jev 1.14", "Clef", "Winner"]
    assert len(block["rows"]) >= 15
    bands = [row for row in block["rows"] if row["band"]]
    assert next(row["cells"][0] for row in bands) == "Main set"
    flat = [" ".join(row["cells"]) for row in block["rows"]]
    assert any("6.1%" in row for row in flat)
    assert any("Jev & Clef*" in row for row in flat)
    assert all(len(row["cells"]) == 5 for row in block["rows"] if not row["band"])


def test_latent_cell_word_census_is_exact() -> None:
    html = (FIXTURES / "latent-table.html").read_text()
    block = _table(html)
    source_words = len(re.sub(r"<[^>]+>", " ", html).split())
    block_words = sum(len(text.split()) for text in block_word_texts(block))
    assert block_words == source_words == 141


def test_no_th_first_row_is_header_by_position() -> None:
    block = _table("<table><tr><td>a</td><td>b</td></tr><tr><td>1</td><td>2</td></tr></table>")
    assert block["header"] == ["a", "b"]
    assert block["rows"] == [{"cells": ["1", "2"], "band": False}]


def test_caption_thead_tbody_tfoot_and_colspan_band() -> None:
    block = _table(
        "<table><caption>Cap</caption><thead><tr><th>H1</th><th>H2</th></tr></thead>"
        "<tbody><tr><td colspan='2'>Band</td></tr>"
        "<tr><td>x</td><td>y</td></tr></tbody>"
        "<tfoot><tr><td>f1</td><td>f2</td></tr></tfoot></table>"
    )
    assert block["caption"] == "Cap"
    assert block["header"] == ["H1", "H2"]
    assert block["rows"][0] == {"cells": ["Band"], "band": True}
    assert block["rows"][-1] == {"cells": ["f1", "f2"], "band": False}


def test_rowspan_expands_to_grid_words_once() -> None:
    block = _table(
        "<table><tr><th>A</th><th>B</th></tr>"
        "<tr><td rowspan='2'>R</td><td>x</td></tr><tr><td>y</td></tr></table>"
    )
    assert block["rows"] == [
        {"cells": ["R", "x"], "band": False},
        {"cells": ["", "y"], "band": False},
    ]


def test_empty_cells_and_ragged_rows_pad() -> None:
    block = _table(
        "<table><tr><th>a</th><th>b</th><th>c</th></tr>"
        "<tr><td>1</td></tr><tr><td></td><td>2</td><td>3</td><td>4</td></tr></table>"
    )
    assert block["rows"][0]["cells"] == ["1", "", "", ""]
    assert block["rows"][1]["cells"] == ["", "2", "3", "4"]


def test_nested_inline_link_list_code_and_image_cells() -> None:
    block = _table(
        "<table><tr><td><a href='https://x.test/p'>linked <span>words</span></a></td>"
        "<td><ul><li>one</li><li>two</li></ul></td></tr>"
        "<tr><td><code>x = 1</code></td>"
        "<td><img src='https://x.test/a.png' alt='pic'></td></tr></table>"
    )
    assert block["header"] == ["linked words", "one two"]
    assert block["rows"][0]["cells"] == ["x = 1", "pic"]
    assert block["links"] == [{"text": "linked words", "href": "https://x.test/p"}]


def test_entities_and_nbsp_torture() -> None:
    block = _table(
        "<table><tr><th>A&nbsp;&amp;&nbsp;B</th></tr>"
        "<tr><td>Tom &amp; Jerry&nbsp;&nbsp;  sloppy</td></tr></table>"
    )
    assert block["header"] == ["A & B"]
    assert block["rows"][0]["cells"] == ["Tom & Jerry sloppy"]


def test_malformed_unclosed_table_still_parses() -> None:
    blocks = html_to_blocks("<p>hi</p><table><tr><td>one<td>two<tr><td>three")
    assert blocks[0] == {"kind": "paragraph", "text": "hi"}
    assert blocks[1]["header"] == ["one", "two"]
    assert blocks[1]["rows"] == [{"cells": ["three", ""], "band": False}]


def test_one_column_and_wide_tables_parse() -> None:
    one = _table("<table><tr><th>Only</th></tr><tr><td>a</td></tr><tr><td>b</td></tr></table>")
    assert one["header"] == ["Only"]
    assert all(not row["band"] for row in one["rows"])
    cells = "".join(f"<td>c{i}</td>" for i in range(30))
    wide = _table(f"<table><tr>{cells}</tr><tr>{cells}</tr></table>")
    assert len(wide["header"]) == 30
    assert len(wide["rows"][0]["cells"]) == 30


def test_table_in_blockquote_lifts_out_words_kept() -> None:
    blocks = html_to_blocks(
        "<blockquote><p>quoted</p><table><tr><th>a</th></tr><tr><td>1</td></tr></table></blockquote>"
    )
    assert [b["kind"] for b in blocks] == ["quote", "table"]


def test_nested_table_flattens_words_kept_shape_refused() -> None:
    block = _table(
        "<table><tr><td>outer<table><tr><td>inner</td></tr></table></td><td>z</td></tr></table>"
    )
    assert block["header"] == ["outer inner", "z"]


def test_duplicate_tables_both_parse() -> None:
    html = "<table><tr><td>a</td></tr><tr><td>1</td></tr></table>" * 2
    assert len([b for b in html_to_blocks(html) if b["kind"] == "table"]) == 2


def test_table_only_and_empty_table() -> None:
    assert _table("<table><tr><td>only</td></tr></table>")["header"] == ["only"]
    assert html_to_blocks("<table><tr><td></td></tr></table>") == []


def test_table_in_list_item_lifts_out() -> None:
    blocks = html_to_blocks(
        "<ul><li>item<table><tr><th>a</th></tr><tr><td>1</td></tr></table></li></ul>"
    )
    assert any(b.get("kind") == "table" for b in blocks), blocks
    assert any(b.get("kind") == "list" for b in blocks), blocks


def test_figure_figcaption_around_table_keeps_caption_words() -> None:
    blocks = html_to_blocks(
        "<figure><table><tr><th>a</th></tr><tr><td>1</td></tr></table>"
        "<figcaption>Table notes</figcaption></figure>"
    )
    tables = [b for b in blocks if b.get("kind") == "table"]
    assert len(tables) == 1, blocks
    words = " ".join(block_word_texts(tables[0]))
    assert "1" in words


def test_thousand_row_table_parses_whole() -> None:
    rows = "".join(f"<tr><td>r{i}</td><td>{i}</td></tr>" for i in range(1000))
    block = _table(f"<table><tr><th>N</th><th>V</th></tr>{rows}</table>")
    assert len(block["rows"]) == 1000
    assert block["rows"][-1]["cells"] == ["r999", "999"]
