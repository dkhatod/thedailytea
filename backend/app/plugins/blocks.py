"""The body block set and its converter: feed HTML to structured blocks.

Split out of `app.plugins.feedparse` for its own reason (one responsibility per
module: XML/feed parsing, extraction and the ad policy stay there; the block set and
the HTML walk are here). `feedparse` imports `html_to_blocks` back, so the plugin SDK
surface is unchanged (`docs/plugins.md` §2).

The block set is closed (ADR-0010): paragraph, heading, image, list, quote, code, table.
A table is a compound block (rows + header + caption), in the same system as a list:
its cells' words travel under `header`/`rows`, never flattened into a paragraph.
Inline formatting flattens to text, except that an anchor's target is kept beside the
text as evidence: `links: [{text, href, standalone, at}]` (ADR-0010 amendment 01). A
link is not a verdict, so nothing here scores or excludes a block.

`html.parser` is lenient: real feed bodies are not well-formed XML (a live Substack
post fails ElementTree on a bare `&`). No network, no database, stdlib only.

A `<figure>` keeps its own picture and its own words: the first `<img>` inside it carries the
first `<figcaption>`'s text as `figcaption`, and that text is not a paragraph. The SDK decides
nothing about what the words are (a credit is the facts layer's rule), and `figcaption` is not
the burned-in band a decode measures (`caption` on a picture).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from html.parser import HTMLParser

_HEADING_TAGS = {f"h{i}": i for i in range(1, 7)}

#: The elements that end one piece of prose and start the next. A page that writes its
#: paragraphs as `<div>` runs (theverge.com does) welds them into one block with no space
#: otherwise: "…public trust.Posts from this author…your homepage feed.Thirty minutes
#: outside Atlanta…". A list item is one item whatever divs it holds, so a flush waits.
_BLOCK_TAGS = frozenset({"div", "section", "article", "aside", "header", "footer", "main"})

# A paragraph set entirely in bold and this short is a section title, not copy.
_SUBHEAD_MAX_CHARS = 90
_SUBHEAD_LEVEL = 3


class _BlockBuilder(HTMLParser):
    """Walks feed-body HTML and emits structured blocks in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict[str, object]] = []
        self._text: list[str] = []
        self._heading: int | None = None
        self._quote = False
        self._code = False
        self._list: dict[str, object] | None = None
        self._list_depth = 0
        self._in_item = False
        self._skip = 0
        # Bold runs tell a subhead from a paragraph: newsletters write section
        # titles as a paragraph that is entirely bold (ADR-0010 block set has
        # headings, so the page can set them apart).
        self._bold = 0
        self._bold_chars = 0
        # Anchors seen since the last flush, the one still open, and the text it
        # wraps. The link text is already in `_text`; the target is kept beside it.
        self._links: list[dict[str, object]] = []
        self._href: str | None = None
        self._link_text: list[str] = []
        self._list_links: list[dict[str, object]] = []
        # A figure keeps its own picture and its own words: the first image inside it and the
        # first figcaption's text. The text is the figure's caption, not the burned-in band a
        # decode measures (`caption` on a picture), so it travels under its own name. A page
        # may write the figcaption and its `<cite>` credit as siblings, with no figure at all
        # (theverge.com does), so a caption with no figure belongs to the picture just above it.
        self._figures: list[dict[str, object]] = []
        self._caption: list[str] | None = None
        self._caption_block: dict[str, object] | None = None
        self._cite: list[str] | None = None
        # Table state: one open table, its current row and cell. `_table_depth`
        # counts nested tables: an inner table's cell words join the outer cell
        # (flattened with their words kept, never dropped; the nested shape is
        # the stated refusal, the words are not).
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

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._table is not None and self._table_depth == 1:
            if self._caption_table is not None:
                self._caption_table.append(data)
                return
            if self._cell is not None:
                self._cell.append(data)
                if self._bold:
                    self._bold_chars += len(data)
                if self._href is not None:
                    self._link_text.append(data)
                return
            if data.strip():
                # Words between rows/cells belong to no cell: keep them with
                # the next cell by holding them in the row-less buffer is
                # wrong, so they join the table caption-less limbo and are
                # appended to the following cell via `_cell` when it opens
                # is not possible; instead stash on the table frame.
                limbo = self._table.setdefault("limbo", [])
                if isinstance(limbo, list):
                    limbo.append(data)
            return
        if self._table is not None:  # nested table: words join the outer cell
            if self._cell is not None:
                self._cell.append(f" {data} " if data.strip() else data)
            return
        if self._caption is not None:
            self._caption.append(data)
            return
        if self._cite is not None:
            self._cite.append(data)
            return
        if data.strip():
            # The words that follow a caption are prose again: a later `<cite>` is a title, not
            # this picture's credit.
            self._caption_block = None
        self._text.append(data)
        if self._href is not None:
            self._link_text.append(data)
        if self._bold:
            self._bold_chars += len(data)

    def _close_anchor(self) -> None:
        """Record the open anchor, if any, as evidence for the block being built.

        An anchor that a `<br>` or a picture splits mid-way is recorded on both
        sides of the split: each block keeps the part of the link it carried.
        """
        if self._href is None:
            return
        wrapped = " ".join("".join(self._link_text).split())
        self._link_text = []
        if wrapped:
            record = {"text": wrapped, "href": self._href}
            if self._table is not None:
                self._table_links.append(record)
            else:
                self._links.append(record)

    def _anchor(self, text: str) -> list[dict[str, object]]:
        """The anchors seen since the last flush, as evidence beside the text.

        One record per anchor: `text` is the text it wrapped, `href` is the target
        **as captured** (no query string is stripped, no target is rewritten),
        `standalone` is true when the text the link sits in — the block's own text,
        or the one list item it sits in — is nothing but that link, and `at` is the
        anchor's character offset in that text (`None` when the anchor was split by
        a picture or a line break, so its text is not contiguous here).

        This is an observation, not a judgment, and `standalone` is not a verdict
        either: a citation at the end of a sentence, a link to another article and a
        sponsor's link line can all print `standalone: true`, because at this layer
        they *are* the same fact. Only a reader of the block can tell them apart, so
        nothing here scores, excludes or labels a block.

        Two omissions are deliberate: an anchor wrapping nothing but a picture has
        no text to compare, and an anchor inside a `<script>` is not a link on the
        page.
        """
        self._close_anchor()
        links: list[dict[str, object]] = []
        cursor = 0
        for link in self._links:
            wrapped = str(link["text"])
            at = text.find(wrapped, cursor)
            if at >= 0:
                cursor = at + len(wrapped)
            links.append(
                {
                    **link,
                    "standalone": wrapped == text,
                    "at": at if at >= 0 else None,
                }
            )
        self._links = []
        return links

    def _linked(self, block: dict[str, object]) -> dict[str, object]:
        """The block with the anchors it carried; unchanged when it carried none."""
        links = self._anchor(str(block["text"]))
        if links:
            block["links"] = links
        return block

    def _flush(self) -> None:
        raw = "".join(self._text)
        bold_chars = self._bold_chars
        self._text = []
        self._bold_chars = 0
        heading = self._heading
        self._heading = None
        if self._code:
            self._code = False
            if raw.strip():
                self.blocks.append(self._linked({"kind": "code", "text": raw.strip()}))
            return
        text = " ".join(raw.split())
        if not text:
            return
        if self._list is not None and self._in_item:
            items = self._list["items"]
            if isinstance(items, list):
                items.append(text)
                # A list prints its items, so a link's carrier is the one item it
                # sits in; the list block carries them together.
                self._list_links.extend(self._anchor(text))
            return
        if self._quote:
            self.blocks.append(self._linked({"kind": "quote", "text": text}))
            return
        if heading is not None:
            block: dict[str, object] = {"kind": "heading", "level": heading, "text": text}
            self.blocks.append(self._linked(block))
            return
        if self._is_subhead(text, bold_chars):
            subhead: dict[str, object] = {
                "kind": "heading",
                "level": _SUBHEAD_LEVEL,
                "text": text,
            }
            self.blocks.append(self._linked(subhead))
            return
        self.blocks.append(self._linked({"kind": "paragraph", "text": text}))

    def _close_caption(self) -> None:
        """Keep the figcaption's words on its picture; they are not a paragraph."""
        if self._caption is None:
            return
        text = " ".join("".join(self._caption).split())
        self._caption = None
        if not text:
            return
        if self._figures:
            if self._figures[-1]["caption"] is None:
                self._figures[-1]["caption"] = text
            return
        target = self.blocks[-1] if self.blocks else None
        if target is not None and target.get("kind") == "image" and "figcaption" not in target:
            target["figcaption"] = text
            self._caption_block = target

    def _close_cite(self) -> None:
        """A credit written beside a caption belongs to the same picture, after the words."""
        if self._cite is None:
            return
        text = " ".join("".join(self._cite).split())
        self._cite = None
        block = self._caption_block
        if not text or block is None:
            return
        words = block.get("figcaption")
        block["figcaption"] = f"{words} | {text}" if isinstance(words, str) else text

    def _close_figure(self) -> None:
        """Give the figure's first picture its caption, whichever came first."""
        frame = self._figures.pop()
        image = frame["image"]
        caption = frame["caption"]
        if isinstance(image, dict) and isinstance(caption, str):
            image["figcaption"] = caption
            self._caption_block = image

    # -- tables -------------------------------------------------------------
    # A table parses to one compound block. Rowspan expands onto the grid
    # (the spanning cell's words print once, on its first row; later rows
    # carry "" in that column). A one-cell row in a wider table, or a cell
    # with colspan > 1, is a band row. The first row is the header when no
    # <thead>/<th> says otherwise (stated rule). <tfoot> rows print last.

    def _close_list_now(self) -> None:
        if self._list is None:
            return
        self._flush()
        if self._list["items"]:
            if self._list_links:
                self._list["links"] = self._list_links
            self.blocks.append(self._list)
        self._list = None
        self._list_depth = 0
        self._in_item = False
        self._list_links = []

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
        limbo = self._table.get("limbo") if self._table else None
        if isinstance(limbo, list) and limbo:
            self._cell.append("".join(str(p) for p in limbo))
            self._table["limbo"] = []
        self._cell_header = header
        self._cell_bold0 = self._bold_chars
        try:
            self._cell_colspan = max(1, int(attrs.get("colspan") or 1))
        except ValueError:
            self._cell_colspan = 1
        try:
            self._cell_rowspan = max(1, int(attrs.get("rowspan") or 1))
        except ValueError:
            self._cell_rowspan = 1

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

    @staticmethod
    def _is_subhead(text: str, bold_chars: int) -> bool:
        """Whether a paragraph is really a section title.

        Only the whole paragraph being bold counts — a sentence with a bold
        lead-in stays a paragraph — and a title ends without a full stop.
        """
        letters = sum(1 for char in text if not char.isspace())
        if letters == 0 or bold_chars < letters:
            return False
        if len(text) > _SUBHEAD_MAX_CHARS:
            return False
        return not text.endswith((".", "!", "?", ":", ";", ","))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "table":
            if self._table is None:
                self._open_table()
            else:
                self._table_depth += 1
                if self._cell is not None:
                    self._cell.append(" ")
            return
        if self._table is not None and self._table_depth > 1:
            return  # nested table structure flattens; its words kept in the cell
        if tag == "caption" and self._table is not None:
            self._close_cell()
            self._caption_table = []
            return
        if tag in ("thead", "tbody", "tfoot"):
            if self._table is not None:
                self._close_row()
                if tag == "thead":
                    self._thead_depth += 1
                elif tag == "tfoot":
                    self._tfoot_depth += 1
            return
        if tag == "tr" and self._table is not None:
            self._close_row()
            self._trow = []
            self._trow_header = bool(self._thead_depth)
            return
        if tag in ("td", "th") and self._table is not None:
            if self._trow is None:
                self._trow = []
                self._trow_header = bool(self._thead_depth)
            self._open_cell(tag == "th", dict(attrs))
            return
        if self._table is not None:
            # Inline inside a cell: text (and link text) is the payload.
            # Lists/code/paragraphs inside a cell flatten to words with a
            # space, stated; a picture becomes its alt words or a marker.
            if tag == "img":
                values = dict(attrs)
                alt = (values.get("alt") or "").strip()
                if self._cell is not None:
                    self._cell.append(f" {alt} " if alt else " [image] ")
                return
            if tag == "a":
                self._close_anchor()
                href = dict(attrs).get("href")
                self._href = href.strip() if href and href.strip() else None
                self._link_text = []
                return
            if tag in ("strong", "b"):
                self._bold += 1
                return
            if tag in ("p", "br", "li", "pre", "div") and self._cell is not None:
                self._cell.append(" ")
            return
        if tag == "figure":
            self._flush()
            self._caption_block = None
            self._figures.append({"image": None, "caption": None})
            return
        if tag == "figcaption":
            if self._figures or (self.blocks and self.blocks[-1].get("kind") == "image"):
                self._flush()
                self._caption = []
            return
        if tag == "cite":
            if self._caption_block is not None:
                self._flush()
                self._cite = []
            return
        if tag == "img":
            self._flush()
            self._caption_block = None
            values = dict(attrs)
            url = values.get("src")
            if url:
                block: dict[str, object] = {"kind": "image", "url": url}
                if values.get("alt"):
                    block["alt"] = values["alt"]
                stated = _stated_px(values.get("width"), values.get("height"))
                if stated is not None:
                    block["width"], block["height"] = stated
                self.blocks.append(block)
                if self._figures and self._figures[-1]["image"] is None:
                    self._figures[-1]["image"] = block
            return
        if tag in ("ul", "ol"):
            self._flush()
            if self._list is None:  # nested lists flatten into the outer one
                self._list = {"kind": "list", "ordered": tag == "ol", "items": []}
            self._list_depth += 1
            return
        if tag == "li":
            self._flush()
            if self._list is not None:
                self._in_item = True
            return
        if tag in _HEADING_TAGS:
            self._flush()
            self._heading = _HEADING_TAGS[tag]
            return
        if tag == "blockquote":
            self._flush()
            self._quote = True
            return
        if tag == "pre":
            self._flush()
            self._code = True
            return
        if tag in ("strong", "b"):
            self._bold += 1
            return
        if tag == "a":
            self._close_anchor()  # an unclosed anchor is recorded, not nested
            href = dict(attrs).get("href")
            self._href = href.strip() if href and href.strip() else None
            self._link_text = []
            return
        if tag in ("p", "br"):
            self._flush()
        # div, section, article, span, ... are transparent.

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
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
            return
        if self._table is not None and self._table_depth > 1:
            return
        if tag == "caption":
            if self._caption_table is not None and self._table is not None:
                self._table["caption_text"] = " ".join("".join(self._caption_table).split())
                self._caption_table = None
            return
        if tag in ("thead", "tbody", "tfoot"):
            if self._table is not None:
                self._close_row()
                if tag == "thead":
                    self._thead_depth = max(0, self._thead_depth - 1)
                elif tag == "tfoot":
                    self._tfoot_depth = max(0, self._tfoot_depth - 1)
            return
        if tag == "tr":
            if self._table is not None:
                self._close_row()
            return
        if tag in ("td", "th"):
            if self._table is not None:
                self._close_cell()
            return
        if self._table is not None:
            if tag == "a":
                self._close_anchor()
                self._href = None
            elif tag in ("strong", "b"):
                self._bold = max(0, self._bold - 1)
            elif tag in ("p", "li") and self._cell is not None:
                self._cell.append(" ")
            return
        if tag == "figcaption":
            self._close_caption()
            return
        if tag == "cite":
            self._close_cite()
            return
        if tag == "figure":
            self._close_caption()
            if self._figures:
                self._close_figure()
            return
        if tag in ("ul", "ol"):
            self._flush()
            self._list_depth -= 1
            if self._list_depth == 0 and self._list is not None and self._list["items"]:
                if self._list_links:
                    self._list["links"] = self._list_links
                self.blocks.append(self._list)
            if self._list_depth == 0:
                self._list = None
                self._in_item = False
                self._list_links = []
        elif tag == "blockquote":
            self._flush()
            self._quote = False
        elif tag in _HEADING_TAGS or tag == "pre":
            # Headings and preformatted code close with a flush.
            self._flush()
        elif tag in ("strong", "b"):
            self._bold = max(0, self._bold - 1)
        elif tag == "a":
            self._close_anchor()  # the flush decides `standalone` and `at`
            self._href = None
        elif tag == "p" or (tag in _BLOCK_TAGS and not self._in_item):
            self._flush()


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
        span = int(source.get("colspan") or 1)
        rows_down = int(source.get("rowspan") or 1)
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
        if int(sources[0].get("colspan") or 1) > 1:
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


_WORD_KEYS = ("text", "items", "header", "rows", "cells", "caption")


def _texts_under(value: object) -> Iterator[str]:
    if isinstance(value, str):
        if value:
            yield value
    elif isinstance(value, list):
        for entry in value:
            yield from _texts_under(entry)
    elif isinstance(value, dict):
        for key in _WORD_KEYS:
            if key in value:
                yield from _texts_under(value[key])


def block_word_texts(block: dict[str, object]) -> list[str]:
    """Every reading word-string of one block, compound kinds included.

    The one traversal feedparse filtering, fullstory counting and facts use:
    a future compound kind whose words live under text/items/header/rows/
    caption needs no surgery in them. Table/paragraph/list words appear
    once: a table carries no `text` duplicate to double-count.
    """
    texts: list[str] = []
    for key in _WORD_KEYS:
        if key in block:
            texts.extend(_texts_under(block[key]))
    return texts


#: A pixel size an `<img>` states in whole pixels, `16` or `16px` (never `100%`).
_STATED_PX = re.compile(r"^(\d{1,6})(?:px)?$")


def _stated_px(width: str | None, height: str | None) -> tuple[int, int] | None:
    """The size the `<img>` tag states, as the page states it and only when both sides do.

    A page states the box its picture occupies (`<img width="16" height="16">` on a
    favicon, `width="100%"` on a banner). That is a measurement the block can carry, and
    a block that carries none is drawn at a column's width, whatever it really is — so a
    16 px icon took a fifth of a page over and over (live 2026-11-16, DK0402). Two rules
    keep it a measurement and not a guess: half a size is no size, and a percentage or
    any other unit is a layout instruction rather than pixels.
    """
    sides = []
    for side in (width, height):
        match = _STATED_PX.match((side or "").strip())
        if match is None or int(match.group(1)) <= 0:
            return None
        sides.append(int(match.group(1)))
    return sides[0], sides[1]


def html_to_blocks(html: str) -> list[dict[str, object]]:
    """Feed-body HTML to ordered structured blocks (ADR-0010); [] when empty."""
    builder = _BlockBuilder()
    builder.feed(html)
    builder.close()
    if builder._table is not None:  # unclosed table: its rows still print
        builder._close_table()
    builder._flush()
    return builder.blocks
