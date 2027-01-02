"""The body block set and its converter: feed HTML to structured blocks.

Split out of `thedailytea_sdk.feedparse` for its own reason (one responsibility per
module: XML/feed parsing, extraction and the ad policy stay there; the block set and
the HTML walk are here). `feedparse` imports `html_to_blocks` back, so the plugin SDK
surface is unchanged (`docs/plugins.md` §2).

The block set is closed (ADR-0010): paragraph, heading, image, list, quote, code, table.
A table is a compound block (rows + header + caption), in the same system as a list:
its cells' words travel under `header`/`rows`, never flattened into a paragraph. Its own
state machine and grid live in `thedailytea_sdk.tables`; this module walks prose and hands
the table the three callbacks. Two things are handed off the same way and live beside
themselves: an anchor's state machine (`thedailytea_sdk.links`) and the reading-words
traversal of a finished block (`thedailytea_sdk.words`, re-exported below as
`block_word_texts`).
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
from html.parser import HTMLParser

from thedailytea_sdk.links import LinkParse
from thedailytea_sdk.tables import TableParse
from thedailytea_sdk.words import block_word_texts as block_word_texts  # re-export: SDK name

_HEADING_TAGS = {f"h{i}": i for i in range(1, 7)}

#: The elements that end one piece of prose and start the next. A page that writes its
#: paragraphs as `<div>` runs (theverge.com does) welds them into one block with no space
#: otherwise: "…public trust.Posts from this author…your homepage feed.Thirty minutes
#: outside Atlanta…". A list item is one item whatever divs it holds, so a flush waits.
_BLOCK_TAGS = frozenset({"div", "section", "article", "aside", "header", "footer", "main"})

# A paragraph set entirely in bold and this short is a section title, not copy.
_SUBHEAD_MAX_CHARS = 90
_SUBHEAD_LEVEL = 3


class _BlockBuilder(TableParse, LinkParse, HTMLParser):
    """Walks feed-body HTML and emits structured blocks in document order.

    A table is the one kind this walk hands off: `TableParse` owns its state machine
    and answers for every callback while a table is open. An anchor is handed off the
    same way (`LinkParse`), because a link is evidence for a block, not a kind.
    """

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
        self._reset_links()
        # A figure keeps its own picture and its own words: the first image inside it and the
        # first figcaption's text. The text is the figure's caption, not the burned-in band a
        # decode measures (`caption` on a picture), so it travels under its own name. A page
        # may write the figcaption and its `<cite>` credit as siblings, with no figure at all
        # (theverge.com does), so a caption with no figure belongs to the picture just above it.
        self._figures: list[dict[str, object]] = []
        self._caption: list[str] | None = None
        self._caption_block: dict[str, object] | None = None
        self._cite: list[str] | None = None
        self._reset_tables()

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._table_data(data):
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

    @staticmethod
    def _is_subhead(text: str, bold_chars: int) -> bool:
        """Whether a paragraph is really a section title.

        Only the whole paragraph being bold counts — a sentence with a bold
        lead-in stays a paragraph — and a title ends without a full stop. The
        caller has already folded whitespace to single spaces.
        """
        if bold_chars == 0:
            return False
        letters = len(text) - text.count(" ")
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
        if self._table_start(tag, attrs):
            return
        if self._link_start(tag, attrs):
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
        if tag in ("p", "br"):
            self._flush()
        # div, section, article, span, ... are transparent.

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if self._table_end(tag):
            return
        if self._link_end(tag):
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
        elif tag == "p" or (tag in _BLOCK_TAGS and not self._in_item):
            self._flush()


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
