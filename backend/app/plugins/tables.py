"""The table kind: parse a `<table>` to one compound block, and lay out its grid.

Split out of `app.plugins.blocks`, which walks prose. A table is a kind with its own
state machine (open table, rows, cells, spans, bands) and its own materialisation onto
the grid, so the prose walk should not carry it: `blocks.py` mixes `TableParse` in and
hands it the three parser callbacks (`_table_data`, `_table_start`, `_table_end`), each
of which answers "a table owns this" or "pass it on". The plugin SDK surface is
unchanged (`docs/plugins.md` §2, `html_to_blocks`).

Nested tables flatten: an inner table's cell words join the outer cell (with their words
kept, never dropped) — the nested shape is the stated refusal, the words are not.

The words a table holds travel under `header`/`rows`/`cells`, never flattened into a
paragraph, so `block_word_texts` in `app.plugins.words` (the traversal `feedparse` filtering
and `fullstory` counting use) sees them.
"""

from __future__ import annotations

from collections.abc import Callable


class TableParse:
    """The table half of the HTML walk, mixed into the walker that owns prose.

    A table and a paragraph are two states of **one** walk: the same `handle_*`
    callbacks, the same bold and anchor counters. So this is a mixin, not a
    collaborator: the walk's four inline counters (`_bold`, `_bold_chars`, `_href`,
    `_link_text` — the last two owned by `app.plugins.links`) are read and moved by
    both states, and a separate object would need a host protocol to hand each of them
    over. Every attribute below is table-scoped, so mixing it in cannot collide with a
    counter that belongs to the walk or to the anchors.
    """

    # --- what this mixin asks of the prose walk (declared, so the seam is typed) ---
    blocks: list[dict[str, object]]
    _bold: int
    _bold_chars: int
    _href: str | None
    _link_text: list[str]
    _quote: bool
    _flush: Callable[[], None]
    _close_list_now: Callable[[], None]
    _close_anchor: Callable[[], None]

    # --- the table's own state ---
    _table: dict[str, object] | None
    _table_depth: int
    _thead_depth: int
    _tfoot_depth: int
    _trows: list[dict[str, object]]
    _trow: list[dict[str, object]] | None
    _trow_header: bool
    _cell: list[str] | None
    _cell_bold0: int
    _cell_colspan: int
    _cell_rowspan: int
    _cell_header: bool
    _caption_table: list[str] | None
    _table_links: list[dict[str, object]]
    _span_pending: dict[int, int]

    def _reset_tables(self) -> None:
        """No table open: the walker starts, and every later table starts here."""
        self._table: dict[str, object] | None = None
        self._table_depth = 0
        self._thead_depth = 0
        self._tfoot_depth = 0
        self._trows: list[dict[str, object]] = []
        self._trow: list[dict[str, object]] | None = None
        self._trow_header = False
        self._cell: list[str] | None = None
        self._cell_colspan = 1
        self._cell_rowspan = 1
        self._cell_header = False
        self._caption_table: list[str] | None = None
        self._table_links: list[dict[str, object]] = []
        self._span_pending: dict[int, int] = {}

    def _table_data(self, data: str) -> bool:
        """One run of text, when a table owns it; False leaves it to the prose walk."""
        if self._table is None:
            return False
        if self._table_depth == 1:
            if self._caption_table is not None:
                self._caption_table.append(data)
                return True
            if self._cell is not None:
                self._cell.append(data)
                if self._bold:
                    self._bold_chars += len(data)
                if self._href is not None:
                    self._link_text.append(data)
                return True
            if data.strip():
                # Words between rows/cells belong to no cell: keep them with
                # the next cell by holding them in the row-less buffer is
                # wrong, so they join the table caption-less limbo and are
                # appended to the following cell via `_cell` when it opens
                # is not possible; instead stash on the table frame.
                limbo = self._table.setdefault("limbo", [])
                if isinstance(limbo, list):
                    limbo.append(data)
            return True
        # nested table: words join the outer cell
        if self._cell is not None:
            self._cell.append(f" {data} " if data.strip() else data)
        return True

    def _table_start(self, tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        """One start tag, when a table owns it; False hands it to the prose walk."""
        if tag == "table":
            if self._table is None:
                self._open_table()
            else:
                self._table_depth += 1
                if self._cell is not None:
                    self._cell.append(" ")
            return True
        if self._table is None:
            return False
        if tag == "table":
            if self._table is None:
                self._open_table()
            else:
                self._table_depth += 1
                if self._cell is not None:
                    self._cell.append(" ")
            return True
        if self._table_depth > 1:
            return True  # nested table structure flattens; its words kept in the cell
        if tag == "caption":
            self._close_cell()
            self._caption_table = []
            return True
        if tag in ("thead", "tbody", "tfoot"):
            self._close_row()
            if tag == "thead":
                self._thead_depth += 1
            elif tag == "tfoot":
                self._tfoot_depth += 1
            return True
        if tag == "tr":
            self._close_row()
            self._trow = []
            self._trow_header = bool(self._thead_depth)
            return True
        if tag in ("td", "th"):
            if self._trow is None:
                self._trow = []
                self._trow_header = bool(self._thead_depth)
            self._open_cell(tag == "th", dict(attrs))
            return True
        # Inline inside a cell: text (and link text) is the payload.
        # Lists/code/paragraphs inside a cell flatten to words with a
        # space, stated; a picture becomes its alt words or a marker.
        if tag == "img":
            values = dict(attrs)
            alt = (values.get("alt") or "").strip()
            if self._cell is not None:
                self._cell.append(f" {alt} " if alt else " [image] ")
            return True
        if tag == "a":
            self._close_anchor()
            href = dict(attrs).get("href")
            self._href = href.strip() if href and href.strip() else None
            self._link_text = []
            return True
        if tag in ("strong", "b"):
            self._bold += 1
            return True
        if tag in ("p", "br", "li", "pre", "div") and self._cell is not None:
            self._cell.append(" ")
        return True

    def _table_end(self, tag: str) -> bool:
        """One end tag, when a table owns it; False hands it to the prose walk."""
        if tag == "table":
            if self._table is not None:
                if self._table_depth > 1:
                    self._table_depth -= 1
                    if self._cell is not None:
                        self._cell.append(" ")
                else:
                    self._close_anchor()
                    self._href = None
                    self._close_table()
            return True
        if self._table is None:
            return False
        if tag == "table":
            if self._table is not None:
                if self._table_depth > 1:
                    self._table_depth -= 1
                    if self._cell is not None:
                        self._cell.append(" ")
                else:
                    self._close_anchor()
                    self._href = None
                    self._close_table()
            return True
        if self._table_depth > 1:
            return True
        if tag == "caption":
            if self._caption_table is not None:
                self._table["caption_text"] = " ".join("".join(self._caption_table).split())
                self._caption_table = None
            return True
        if tag in ("thead", "tbody", "tfoot"):
            self._close_row()
            if tag == "thead":
                self._thead_depth = max(0, self._thead_depth - 1)
            elif tag == "tfoot":
                self._tfoot_depth = max(0, self._tfoot_depth - 1)
            return True
        if tag == "tr":
            self._close_row()
            return True
        if tag in ("td", "th"):
            self._close_cell()
            return True
        if tag == "a":
            self._close_anchor()
            self._href = None
        elif tag in ("strong", "b"):
            self._bold = max(0, self._bold - 1)
        elif tag in ("p", "li") and self._cell is not None:
            self._cell.append(" ")
        return True

    def _open_table(self) -> None:
        self._close_list_now()
        self._flush()
        self._quote = False
        self._table = {}
        self._table_depth = 1
        self._trows = []
        self._thead_depth = 0
        self._tfoot_depth = 0
        self._span_pending = {}
        self._table_links = []

    def _open_cell(self, header: bool, attrs: dict[str, str | None]) -> None:
        self._close_cell()
        self._cell = []
        if self._table is not None:
            limbo = self._table.get("limbo")
            if isinstance(limbo, list) and limbo:
                self._cell.append("".join(str(p) for p in limbo))
                self._table["limbo"] = []
        self._cell_header = header
        self._cell_bold0 = self._bold_chars
        self._cell_colspan = _span_count(attrs.get("colspan"))
        self._cell_rowspan = _span_count(attrs.get("rowspan"))

    def _close_cell(self) -> None:
        if self._cell is None:
            return
        text = " ".join("".join(self._cell).split())
        if self._trow is None:
            self._trow = []
        letters = sum(1 for char in text if not char.isspace())
        bold_only = letters > 0 and (self._bold_chars - getattr(self, "_cell_bold0", 0)) >= letters
        self._trow.append(
            {
                "text": text,
                "colspan": self._cell_colspan,
                "rowspan": self._cell_rowspan,
                "header": self._cell_header or self._trow_header,
                "bold": bold_only,
            }
        )
        self._cell = None

    def _close_row(self) -> None:
        self._close_cell()
        if self._trow is None:
            return
        row, self._trow = self._trow, None
        self._trows.append({"cells": row, "foot": bool(self._tfoot_depth)})

    def _close_table(self) -> None:
        """The open table becomes one block: its caption, its stray words, its links."""
        if self._table is None:
            return
        self._close_row()
        frame, self._table = self._table, None
        self._table_depth = 0
        caption = ""
        if isinstance(frame.get("caption_text"), str):
            caption = str(frame["caption_text"])
        elif self._caption_table is not None:
            caption = " ".join("".join(self._caption_table).split())
            self._caption_table = None
        block = _table_block(self._trows, caption)
        self._trows = []
        if block is None:
            return
        limbo = frame.get("limbo")
        stray = " ".join("".join(str(p) for p in limbo).split()) if isinstance(limbo, list) else ""
        if stray:
            # Words after the last cell print as a final band row: counted
            # and drawn, never flattened into a paragraph.
            self._trows.append(
                {
                    "cells": [{"text": stray, "colspan": 1, "rowspan": 1, "header": False}],
                    "foot": False,
                }
            )
            block = _table_block(self._trows, caption)
            if block is None:
                return
        if self._table_links:
            block["links"] = self._table_links
        self.blocks.append(block)


def _span_count(value: object) -> int:
    """A `colspan`/`rowspan` as a cell count: 1 when absent, malformed, or below 1."""
    try:
        return max(1, int(str(value if value is not None else 1)))
    except ValueError:
        return 1


def _expand_row(
    sources: list[dict[str, object]], pending: dict[int, int]
) -> tuple[list[str], dict[int, int], bool]:
    """One raw row onto the grid; returns (cells, next pending, all-header)."""
    grid: list[str] = []
    following: dict[int, int] = {}
    col = 0
    index = 0
    active = {c: n for c, n in pending.items() if n > 0}
    while index < len(sources):
        if col in active:
            grid.append("")
            col += 1
            continue
        source = sources[index]
        index += 1
        span = _span_count(source.get("colspan"))
        rows_down = _span_count(source.get("rowspan"))
        for part in range(span):
            grid.append(str(source.get("text") or "") if part == 0 else "")
            if rows_down > 1:
                following[col] = rows_down - 1
            col += 1
    while active and col <= max(active):
        grid.append("")
        col += 1
    carried = {c: n - 1 for c, n in active.items() if n > 1}
    for col_no, left in following.items():
        carried[col_no] = max(carried.get(col_no, 0), left)
    header = bool(sources) and all(bool(s.get("header")) for s in sources)
    return grid, carried, header


def _table_block(raw_rows: list[dict[str, object]], caption: str) -> dict[str, object] | None:
    """Raw rows to one table block, or None when it carries no words.

    <tfoot> rows print last. A single-cell row in a wider table is a band
    row. The header is the first <thead>/<th> row, else the first non-band
    row by position (stated); extra header rows demote to body rows.
    """
    ordered = [r for r in raw_rows if not r.get("foot")] + [r for r in raw_rows if r.get("foot")]
    pending: dict[int, int] = {}
    grids: list[tuple[list[str], bool, list[dict[str, object]]]] = []
    width = 0
    for raw in ordered:
        sources = raw.get("cells")
        if not isinstance(sources, list):
            continue
        grid, pending, _ = _expand_row(sources, pending)
        width = max(width, len(grid))
        grids.append((grid, len(sources) == 1, sources))
    if width == 0:
        return None

    def is_band(entry: tuple[list[str], bool, list[dict[str, object]]]) -> bool:
        grid, single, sources = entry
        if width <= 1 or not single:
            return False
        if sources and any(bool(s.get("header")) for s in sources):
            return False  # an explicit header row is never a band
        if _span_count(sources[0].get("colspan")) > 1:
            return True  # an explicit span over a wider table is a band
        if len(grid) != 1:
            return False
        # A lone all-bold cell over a wider table is a section band (the
        # Latent Space bands); a lone plain cell is a ragged row, padded.
        return bool(sources[0].get("bold"))

    header_at: int | None = None
    for at, entry in enumerate(grids):
        if is_band(entry):
            continue
        sources = entry[2]
        if sources and any(bool(s.get("header")) for s in sources):
            header_at = at
            break
    if header_at is None:
        for at, entry in enumerate(grids):
            if not is_band(entry):
                header_at = at
                break
    header: list[str] = []
    rows: list[dict[str, object]] = []
    any_words = bool(caption)
    for at, entry in enumerate(grids):
        grid, _, _sources = entry
        if at == header_at:
            header = (grid + [""] * width)[:width]
            any_words = any_words or any(header)
            continue
        if is_band(entry):
            text = next((c for c in grid if c), "")
            rows.append({"cells": [text], "band": True})
            any_words = any_words or bool(text)
        else:
            cells = (grid + [""] * width)[:width]
            rows.append({"cells": cells, "band": False})
            any_words = any_words or any(cells)
    if not any_words:
        return None
    block: dict[str, object] = {"kind": "table", "header": header, "rows": rows}
    if caption:
        block["caption"] = caption
    return block
