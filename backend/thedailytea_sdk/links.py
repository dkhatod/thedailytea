"""An anchor is evidence, not a block kind: the link half of the HTML walk.

Split out of `thedailytea_sdk.blocks`, which walks prose and owns the block set. A link is not
a kind — nothing here scores, excludes or labels a block — it is a fact a block can carry
beside its text: `links: [{text, href, standalone, at}]` (ADR-0010 amendment 01). So the
anchor's own state machine (the open anchor, the text it wraps, the anchors seen since the
last flush) lives beside that fact and not inside the prose walk, which is free to stay a
state machine about kinds.

`blocks.py` mixes `LinkParse` in and hands it two callbacks (`_link_start`, `_link_end`),
each answering "an anchor owns this" or "pass it on" — the same shape `TableParse` uses for
its three. The one thing this mixin asks back that is not its own is where a record goes: an
anchor inside an open table is recorded on the table's cell (`_table_links`), so a link is
always kept on the block that carried it.

The records are made at flush time, which is why this is a mixin and not a collaborator: the
walk's own text and bold counters decide `standalone` and `at`, and a separate object would
need a host protocol to hand each of them over.
"""

from __future__ import annotations


class LinkParse:
    """The anchor half of the HTML walk, mixed into the walker that owns prose."""

    # --- what this mixin asks of the walk it is mixed into (declared, so the seam is typed) ---
    _table: dict[str, object] | None
    _table_links: list[dict[str, object]]

    # --- the anchors seen since the last flush, the one still open, and the text it wraps ---
    _links: list[dict[str, object]]
    _href: str | None
    _link_text: list[str]
    _list_links: list[dict[str, object]]

    def _reset_links(self) -> None:
        """No anchor open and none recorded: the walker starts, and every flush empties these."""
        self._links = []
        self._href = None
        self._link_text = []
        self._list_links = []

    def _link_start(self, tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        """One opening tag, when it is an anchor; False leaves it to the rest of the walk."""
        if tag != "a":
            return False
        self._close_anchor()  # an unclosed anchor is recorded, not nested
        href = dict(attrs).get("href")
        self._href = href.strip() if href and href.strip() else None
        self._link_text = []
        return True

    def _link_end(self, tag: str) -> bool:
        """One closing tag, when it closes an anchor; False leaves it to the rest of the walk."""
        if tag != "a":
            return False
        self._close_anchor()  # the flush decides `standalone` and `at`
        self._href = None
        return True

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
            record: dict[str, object] = {"text": wrapped, "href": self._href}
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
