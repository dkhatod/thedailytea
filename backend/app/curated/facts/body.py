"""A plugin's body blocks as contract blocks, and the two facts the set decides.

A plugin emits the closed block set of `app/plugins/blocks.py` (ADR-0010):
paragraph, heading, quote, list, image, code. The contract's `BodyBlock` is that
set with its own refusals, so the mapping is a rename, not a rule. Two rules are
not a rename and live here:

- **`text_extent`** — whether the stored body is the whole text, an excerpt of a
  longer one, or absent. Three facts decide it, and the source states them: a
  body with words is `full` unless the source proved it is withholding text
  (Substack's `paywall.body`), a body with no words but a summary is `excerpt`
  (the source's own card copy is not the article), and neither is `none`.
  Measured on the corpus: rss 27/27 items have a body, youtube 16 of 21, anilist
  1 of 2, so "an RSS item is always an excerpt" would demote 27 real articles.
- **`deck`** — the source's summary, kept only when it says something the body
  does not already print. YouTube builds its summary *from* the first paragraph
  and RSS's summary is that paragraph 23 times in 27, so a deck printed beside
  the body repeats it (DK0368 report, fact 5). The deck, brief and summary rules
  live in `facts.body_summary`; page furniture inside text is `facts.body_chrome`.

- **feed chrome** — a paragraph that is only a link label ("Comments", "Read full
  article") is the feed's navigation, not the publisher's sentence, and it is
  removed with its label recorded (`facts.clean`, `contracts.facts.BodyEdit`).
- **a publisher's promotion** — a description's call to action, a plug, or a line
  of bare links is the publisher asking the reader to go elsewhere; it does not
  print (`facts.clean.promotion_kind`).
- **a repeated picture** — a body picture that is the item's own picture resized
  is the same photograph twice on two pages, so the body copy goes and the record
  says so (`facts.pictures.same_photograph`).
- **a block that is not language** — a long paragraph whose characters are mostly
  not letters is bytes an extractor typed as prose, and it is refused whole with
  `source_chrome`; `facts.body_chrome.not_text` states the reason.
- **the page's own panels** — a byline widget, a speaker-bio panel and a week's
  rundown printed one line per paragraph are the source's frame, not its article
  (`facts.body_chrome`, TASK-DK0463). The rundown loses no word: it is joined into
  the list it already is.

An unknown block kind or a block that cannot satisfy the contract raises
`FactsError`: a closed set that drifted must not lose a block's words quietly.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast
from urllib.parse import urlsplit

from app.curated.contracts.blocks import TableRow, without_edge_dividers
from app.curated.contracts.common import BlockKind, Reason
from app.curated.contracts.facts import BodyBlock, BodyEditKind, Picture, TextExtent

from .adapter_types import FactsError
from .body_chrome import (
    SENTENCE_END,
    backref_mark,
    byline_close_line,
    credit_line,
    credit_panel,
    crumb_line,
    doubled_author_line,
    named_logo_line,
    navigation_line,
    not_text,
    page_chrome,
    person_panel,
    polluted,
    rundown_line,
)
from .body_pictures import bound_captions, without_caption_copies
from .body_repeats import is_adjacent_paragraph_copy
from .body_text import strip_citations
from .chrome_cut import excise_chrome
from .chrome_pictures import classify, load_rules
from .clean import (
    WidgetRule,
    card_label,
    chrome_kind,
    feedback_line,
    feedback_widget,
    promotion_kind,
    prose,
    rail_tail,
    readable,
    readme_widget,
    widget_kind,
)
from .discussion import without_discussion
from .frame_signals import (
    carries_control,
    company_note,
    credit_only,
    joined_rail,
    list_removal,
    menu_items,
    rail_heading,
    widget_join,
)
from .frame_signals import (
    label as frame_label,
)
from .frame_signals import (
    site_menu as site_menu,
)
from .page_frame import frame_run, shelf_block
from .pictures import is_divider_band, photo_key, same_photograph, sized
from .words import block_words

#: The block kinds a plugin may emit (ADR-0010), and the fields each one needs.
_KINDS: dict[str, tuple[str, ...]] = {
    "paragraph": ("text",),
    "heading": ("text",),
    "quote": ("text",),
    "list": ("items",),
    "image": ("url",),
    "code": ("text",),
    "table": ("rows",),
}


# --- the page's own furniture, on a body that still carries it -------------------
#
# 35 of 68 stories could not be fetched again, so their stored blocks are the whole page:
# the site's section bar, its text-size settings, its sign-in and comment loaders, its
# rights footer and a caption the page printed twice (live 2026-11-16, the FT lead printed
# whole). Two mechanisms drop them and neither needs a re-fetch, because both read the
# blocks that are stored:
#
# - **a stock phrase** the site prints in a control, matched anywhere in the paragraph;
# - **a label run**, a short paragraph whose every word belongs to the vocabulary of page
#   furniture ("Forum Subscribe Story text Size Small Standard Large"). It has to be short
#   and it must not end a sentence: prose ends, a menu does not.
#
# A rights line is the third shape (a `©`, or "all rights reserved").


#: What a site's blurb says about itself: a span of years, which a name at the head of a
#: question never carries.
_AGE_OF_SITE = re.compile(
    r"\b(?:for|since|over)\s+(?:\d+|over\s+\d+|a|two|three)\s+(?:years?|decades?)\b",
    re.IGNORECASE,
)

#: The longest paragraph that can be a list item the page split off: a label, not a sentence.
JOINED_ITEM_WORDS = 4

#: The longest a promo card's linked title can be: a label, not a story's headline.
CARD_TITLE_WORDS = 15

#: The existing record kinds for the page's widgets. A rule name stays visible in the
#: sweep; the reader panel needs no new contract literal.
_WIDGET_EDITS: dict[WidgetRule, BodyEditKind] = {
    "feedback": "chrome",
    "share": "links",
    "footer": "links",
    "nav": "chrome",
    "rail": "links",
    "card": "promo",
}


#: The longest a site's own blurb can be: a footer's paragraph, not a feature.
ABOUT_SITE_WORDS = 70


@dataclass(frozen=True)
class Body:
    """A payload's body: its blocks, the chrome it dropped, and what it withholds.

    `edits` is every removal, as the kind the record states and the words removed,
    so the removal is a fact a reader of the record can see
    (`contracts.facts.BodyEdit`). `withholds` is the one thing the removed labels
    can prove: a body that ends in "Read full article" is not the article,
    whatever the source calls it.
    """

    blocks: list[BodyBlock]
    edits: tuple[tuple[BodyEditKind, str], ...] = ()
    withholds: bool = False
    ending: Reason | None = None


def _picture_marks(raw: list[Any]) -> tuple[Counter[str], set[str]]:
    """The body's pictures counted, and the keys that repeat as the author's marks.

    A key is a mark only when one copy has body content between it and another copy:
    two sizes of one photograph printed one after the other are one picture, not a
    section break. Any non-picture block separates; a different picture does not.
    """
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    content_since: set[str] = set()
    marks: set[str] = set()
    for entry in raw:
        url = entry.get("url") if isinstance(entry, dict) and entry.get("kind") == "image" else None
        if not isinstance(url, str):
            content_since |= seen
            continue
        key = photo_key(url)
        counts[key] += 1
        if counts[key] > 1 and key in content_since:
            marks.add(key)
        content_since.discard(key)
        seen.add(key)
    return counts, marks


def cleaned(raw: object, *, lead: str | None = None) -> Body:
    """The payload's body as contract blocks, without what the publisher wrapped in it.

    `lead` is the item's own picture address, so a body picture that is that picture
    resized is dropped as a repeat.
    """
    if not isinstance(raw, list):
        return Body(blocks=[])
    blocks_out: list[BodyBlock] = []
    kept_at: list[int] = []
    modules_at: list[int] = []
    edits: list[tuple[BodyEditKind, str]] = []
    refused_beacons: set[str] = set()
    lists_seen: list[tuple[str, ...]] = []
    # Every copy of a picture repeated with content between the copies goes: the first
    # one is not a lead the writer chose, but one of the marks the writer used to
    # separate sections. Copies printed one after the other are one picture duplicated
    # at another size, so the first stays and the rest go as `duplicate_picture`.
    counts, author_marks = _picture_marks(raw)
    duplicates = {key for key, count in counts.items() if count > 1} - author_marks
    kept_duplicates: set[str] = set()
    withholds = False
    runs = _paragraph_runs(raw)
    widgets = _widget_runs(raw)
    skip_until = -1
    for position, entry in enumerate(raw):
        if position < skip_until:
            continue
        if position in widgets:
            end, rule = widgets[position]
            for at in range(position, end):
                text = _entry_text(raw[at]) or _image_address(raw[at])
                edits.append((_WIDGET_EDITS[rule], text))
            modules_at.extend(range(position, end))
            skip_until = end
            continue
        if position in runs:
            end = runs[position]
            words = " ".join(_entry_text(raw[at]) for at in range(position, end))
            edits.append(("chrome", words))
            modules_at.extend(range(position, end))
            skip_until = end
            continue
        block = _one_block(entry)
        if block is None:
            continue
        if block.text:
            cleaned_text = strip_citations(block.text)
            if cleaned_text != block.text:
                block = block.model_copy(
                    update={"text": cleaned_text, "words": len(cleaned_text.split())}
                )
        if block.kind == "image":
            address = block.picture.url if block.picture is not None else None
            if lead and address and same_photograph(address, lead):
                if photo_key(address) in author_marks:
                    # The writer repeated this picture inside the body with content
                    # between the copies: every copy is a mark, and the lead it repeats
                    # is no lead either.
                    edits.append(("author_divider", address))
                    blocks_out.append(
                        BodyBlock(
                            kind="divider",
                            words=0,
                            divider_copies=counts.get(photo_key(address), 1),
                        )
                    )
                    kept_at.append(position)
                else:
                    # One hero repeated at the top of the body is a layout duplicate,
                    # not the author's section break: keep the lead, drop this copy.
                    edits.append(("duplicate_picture", address))
                continue
            if address in refused_beacons:
                # One address is one picture: a copy with no stated size cannot undo a
                # refusal the same address earned on another copy.
                edits.append(("beacon", address))
                continue
            if is_divider_band(block.picture):
                # A long strip under a heading is the author's own rule: the paper
                # prints a break, never a band stretched across a column (DK0402).
                # It precedes classification: a strip is a break, not a beacon.
                edits.append(("author_divider", address or ""))
                blocks_out.append(BodyBlock(kind="divider", words=0, divider_copies=1))
                kept_at.append(position)
                continue
            refusal = (
                classify(block.picture, alt=_alt(entry), rules=load_rules()).refusal
                if block.picture is not None
                else None
            )
            if refusal in ("author_image", "source_chrome", "promotional_mark", "beacon"):
                if refusal == "beacon" and address:
                    refused_beacons.add(address)
                kind = refusal if refusal in ("promotional_mark", "beacon") else "source_chrome"
                edits.append((kind, address or ""))
                continue
            if address and photo_key(address) in author_marks:
                edits.append(("author_divider", address))
                blocks_out.append(
                    BodyBlock(
                        kind="divider", words=0, divider_copies=counts.get(photo_key(address), 1)
                    )
                )
                kept_at.append(position)
                continue
            if address:
                key = photo_key(address)
                if key in duplicates:
                    if key in kept_duplicates:
                        edits.append(("duplicate_picture", address))
                        continue
                    kept_duplicates.add(key)
            blocks_out.append(block)
            kept_at.append(position)
            continue
        if block.kind == "list":
            items: list[str] = []
            marks: list[str] = []
            for item in block.items:
                mark = backref_mark(item)
                if mark:
                    marks.append(mark)
                    items.append(item[: -len(mark)].rstrip())
                else:
                    items.append(item)
            if marks:
                edits.extend(("chrome", mark) for mark in marks)
                block = block.model_copy(
                    update={"items": items, "words": block_words("list", None, items)}
                )
        if block.kind == "paragraph":
            # A whole block of furniture goes as one edit. Only a mixed paragraph is
            # trimmed, so a page bar welded to a caption cannot convict the caption
            # by its control words.
            tail = rail_tail(block.text) if widget_kind(block.text) is None else None
            if tail is not None:
                kept, removed = tail
                edits.append(("links", removed))
                block = block.model_copy(update={"text": kept, "words": len(kept.split())})
            cut = excise_chrome(block.text or "") if not not_text(block.text or "") else None
            if cut is not None:
                # The page welded its controls and its digest line to the writer's
                # sentences: cut the page's words, keep the sentences (`facts.chrome_cut`).
                kept, removed = cut
                edits.append(("chrome", removed))
                block = block.model_copy(update={"text": kept, "words": len(kept.split())})
        kind = _removal(block)
        if kind is None and block.kind == "list":
            kind = _list_removal(block, lists_seen)
        if kind is None:
            previous = blocks_out[-1] if blocks_out else None
            if is_adjacent_paragraph_copy(
                block,
                previous,
                adjacent=bool(kept_at and kept_at[-1] == position - 1),
                minimum_words=REPEAT_MIN_WORDS,
            ):
                edits.append(("duplicate_paragraph", block.text or ""))
                continue
            blocks_out.append(block)
            kept_at.append(position)
            continue
        edits.append((kind, block.text or " ".join(block.items)))
        modules_at.append(position)
        withholds = withholds or (kind == "chrome" and chrome_kind(block.text) == "continue")
    blocks_out, panel_edits = _without_panels(blocks_out, kept_at=kept_at, modules_at=modules_at)
    edits.extend(panel_edits)
    blocks_out, caption_edits = without_caption_copies(blocks_out)
    edits.extend(caption_edits)
    blocks_out, bound_edits = bound_captions(blocks_out)
    edits.extend(bound_edits)
    blocks_out, ending = without_discussion(blocks_out)
    blocks_out, heading_edits = _headings_over_removed(
        blocks_out, kept_at=kept_at, removed=set(modules_at)
    )
    edits.extend(heading_edits)
    blocks_out, frame_edits = _without_frame(_joined_list(blocks_out))
    edits.extend(frame_edits)
    return Body(without_edge_dividers(blocks_out), tuple(edits), withholds, ending)


#: The shortest block an exact self-repeat must have to be the frame's, not a refrain.
REPEAT_MIN_WORDS = 12


def without_furniture(
    blocks: list[BodyBlock],
    *,
    title: str,
    url: str | None,
    names: tuple[str, ...] = (),
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """The blocks without the two the page's own frame needs the item to judge.

    Both rules need a fact that the body alone does not carry:

    - **the title again.** A fetched page prints the headline as its `<h1>` and again in a
      section heading; a column that prints the heading under the title is reading the page,
      not the article (live 2026-11-16: the Ars lead opened with its own title as a heading).
      Only a heading counts: a paragraph that repeats the title is the writer opening with
      it, which is the article.
    - **the site talking about itself.** A blurb that opens with the site's own domain
      label ("Ars Technica has been separating the signal from the noise for over 25
      years") is the footer's, whatever the site is called: the label comes from the
      item's own address, so no site is named in this module.
    - **a masthead printed as prose.** A welded brand plus `logo.` goes only when the
      brand is corroborated by a name the source states or by its domain label; the
      same words from an unknown source are the writer's and stay (`names`).
    - **a caption extracted twice.** A figure's alt and its figcaption can arrive as one
      paragraph setting its words twice over. The second copy is the page's frame, not the
      article, so the block prints once and the edit says what was dropped.
    """
    host = _domain_label(url)
    domain_label = host
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    headline = comparable_words(title)
    for index, block in enumerate(blocks):
        text = block.text or " ".join(block.items)
        halved = _halved(block, index, blocks)
        if halved is not None:
            edits.append(("source_furniture", text[len(halved) :].strip() or text))
            block = block.model_copy(update={"text": halved, "words": len(halved.split())})
            text = halved
        if headline and block.kind == "heading" and comparable_words(text) == headline:
            edits.append(("chrome", text))
            continue
        if host and block.kind == "paragraph" and _about_the_site(text, host):
            edits.append(("chrome", text))
            continue
        if named_logo_line(text, names=(*names, domain_label)):
            edits.append(("chrome", text))
            continue
        kept.append(block)
    return kept, edits


def _halved(block: BodyBlock, index: int, blocks: list[BodyBlock]) -> str | None:
    """The half of a CAPTION whose words are exactly one copy of themselves, twice over.

    A fetched caption and its credit sometimes arrive as one paragraph holding the same
    words twice (the figure's alt and its figcaption both became body text). The words are
    the source's; the second copy is the page's frame, not the article. Two facts must hold,
    so a writer's refrain or a synthetic filler paragraph is never touched: the repeat is
    EXACT (half the words, whole-word), and the block stands beside the picture it captions.
    """
    if block.kind not in ("paragraph", "heading", "quote"):
        return None
    beside_picture = any(
        0 <= other < len(blocks) and blocks[other].kind == "image"
        for other in (index - 1, index + 1)
    )
    if not beside_picture:
        return None
    words = (block.text or "").split()
    if len(words) < 2 * REPEAT_MIN_WORDS or len(words) % 2:
        return None
    half = len(words) // 2
    if words[:half] != words[half:]:
        return None
    return " ".join(words[:half])


def alts_of(raw: object) -> Callable[[str], str | None]:
    """A lookup from a picture's address to the alt the source wrote beside it.

    The block set keeps an alt nowhere (`facts.body._one_block` maps a picture to a
    `Picture`, and a `Picture.label` is the placeholder's words), so the promotion reads the
    alt from the raw payload entry that carried it.
    """
    by_address: dict[str, str | None] = {}
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict) and entry.get("kind") == "image":
                url = entry.get("url")
                if isinstance(url, str):
                    by_address[url] = _alt(entry)

    def lookup(url: str) -> str | None:
        return by_address.get(url)

    return lookup


def _domain_label(url: str | None) -> str:
    """The site's own name as one folded word: `arstechnica` from its address."""
    if not isinstance(url, str) or "//" not in url:
        return ""
    host = urlsplit(url).netloc.casefold().removeprefix("www.")
    label = host.split(".")[0]
    return "".join(char for char in label if char.isalnum())


def _about_the_site(text: str, label: str) -> bool:
    """Whether a paragraph opens with the site's own name and describes it, with a history.

    Two facts together, because the name alone is not one: an interview prints the site's
    name at the head of every question ("Blackbird Spyplane: I've had the new album…"), and
    fifteen real paragraphs went with the blurb before the duration was required (measured
    on live 2026-11-16, DK0402). A blurb says how long the site has been doing this.
    """
    if not label or len(text.split()) > ABOUT_SITE_WORDS:
        return False
    opening = "".join(char.casefold() for char in " ".join(text.split()[:3]) if char.isalnum())
    if not opening.startswith(label):
        return False
    return _AGE_OF_SITE.search(text) is not None


#: A list item's marker, as a page writes one when the list was split into paragraphs.
_LIST_MARKER = re.compile(r"^\s*(?:[-*\u2022\u00b7]|\(?\d{1,2}[.)])\s+")


def _joined_list(blocks: list[BodyBlock]) -> list[BodyBlock]:
    """A run of list items the page split into paragraphs, back as one list.

    A fetched page that loses its `<ul>` prints each item as its own paragraph ("1", "2",
    "18", "#hermitcraft #etho #minecraft"), and a column of one-word paragraphs is not the
    article: it is a list the block set can print properly (`residue.txt`, DK0402). Two or
    more consecutive marked or very short paragraphs become one list block; the words are
    kept, their order is kept, and the marker is dropped because the list states it.
    """
    out: list[BodyBlock] = []
    run: list[str] = []
    for block in [*blocks, None]:
        item = _list_item(block) if block is not None else None
        if item is not None:
            run.append(item)
            continue
        if len(run) >= 2:
            out.append(
                BodyBlock(
                    kind="list",
                    items=run,
                    words=sum(block_words("paragraph", text, []) for text in run),
                )
            )
        elif run:
            words = block_words("paragraph", run[0], [])
            out.append(BodyBlock(kind="paragraph", text=run[0], words=words))
        run = []
        if block is not None:
            out.append(block)
    return out


def _list_item(block: BodyBlock) -> str | None:
    """The item a paragraph carries, when that paragraph is a list item on its own."""
    if block.kind != "paragraph" or not block.text.strip():
        return None
    marked = _LIST_MARKER.match(block.text)
    if marked is not None:
        return block.text[marked.end() :].strip() or None
    if rundown_line(block.text):
        # A week's rundown prints one item per line. Its rows are the publisher's own words,
        # so nothing is removed: two or more rows become the list they are, and a cut never
        # falls between them (`facts.breaks` never breaks after a list).
        return block.text.strip()
    words = block.text.split()
    if len(words) <= JOINED_ITEM_WORDS and not block.text.rstrip().endswith(SENTENCE_END):
        return block.text.strip()
    return None


def _image_address(entry: object) -> str:
    """A picture's address, as the edit that removed it states it."""
    if isinstance(entry, dict) and entry.get("kind") == "image":
        address = entry.get("url")
        if isinstance(address, str) and address:
            return address
    return "a picture the page printed"


def _widget_runs(raw: list[object]) -> dict[int, tuple[int, WidgetRule]]:
    """The multi-block widgets, as `{first: (end, rule)}`.

    A run is judged before any of its blocks: a heading alone can be the writer's, and
    a promo label alone can be a section title. Both need the blocks the page printed
    under them before any word goes.
    """
    runs = _feedback_runs(raw)
    for position, (end, rule) in _readme_runs(raw).items():
        runs[position] = (end, rule)
    for position, (end, rule) in _card_runs(raw).items():
        if position not in runs and not any(
            position < stop and start < end for start, (stop, _) in runs.items()
        ):
            runs[position] = (end, rule)
    return runs


def _feedback_runs(raw: list[object]) -> dict[int, tuple[int, WidgetRule]]:
    """A feedback heading and the form below it, removed as one widget."""
    runs: dict[int, tuple[int, WidgetRule]] = {}
    for position in range(len(raw) - 1):
        if (
            _raw_kind(raw[position]) == "heading"
            and _raw_kind(raw[position + 1]) == "paragraph"
            and feedback_widget(_entry_text(raw[position]), _entry_text(raw[position + 1]))
        ):
            runs[position] = (position + 2, "feedback")
    return runs


def _readme_runs(raw: list[object]) -> dict[int, tuple[int, WidgetRule]]:
    """A repo README's `About` heading + breadcrumb list, judged as one nav widget."""
    pictures = sum(1 for entry in raw if _raw_kind(entry) == "image")
    runs: dict[int, tuple[int, WidgetRule]] = {}
    for position in range(len(raw) - 1):
        following = raw[position + 1]
        if (
            _raw_kind(raw[position]) == "heading"
            and _raw_kind(following) == "list"
            and isinstance(following, dict)
            and readme_widget(
                _entry_text(raw[position]),
                tuple(following.get("items", ())),
                pictures,
            )
        ):
            runs[position] = (position + 2, "nav")
    return runs


def _card_runs(raw: list[object]) -> dict[int, tuple[int, WidgetRule]]:
    """A promo label, its picture and the link that titles it, removed as one run.

    The title has to be the standalone link the page printed: an editorial line under
    a picture is the article, however loud the heading above it is.
    """
    runs: dict[int, tuple[int, WidgetRule]] = {}
    for position in range(len(raw) - 2):
        if (
            _raw_kind(raw[position]) != "paragraph"
            or not card_label(_entry_text(raw[position]))
            or _raw_kind(raw[position + 1]) != "image"
            or _raw_kind(raw[position + 2]) != "paragraph"
        ):
            continue
        title = _entry_text(raw[position + 2])
        title_entry = raw[position + 2]
        links = title_entry.get("links") if isinstance(title_entry, dict) else None
        if len(title.split()) > CARD_TITLE_WORDS or title.rstrip().endswith(SENTENCE_END):
            continue
        if not isinstance(links, list) or not any(
            isinstance(link, dict) and link.get("standalone") and link.get("text") == title
            for link in links
        ):
            continue
        runs[position] = (position + 3, "card")
    return runs


def _raw_kind(entry: object) -> str:
    """A raw block's kind, or "" when the entry is not an object."""
    if not isinstance(entry, dict):
        return ""
    kind = entry.get("kind")
    return kind if isinstance(kind, str) else ""


def _entry_text(entry: object) -> str:
    """A raw block's words as the source sent them, for a run judged before cleaning."""
    if not isinstance(entry, dict):
        return ""
    value = entry.get("text")
    return str(value).strip() if isinstance(value, str) else ""


def _paragraph_runs(raw: list[object]) -> dict[int, int]:
    """The paragraph runs that are the page's menu, as `{first_position: end}`.

    The run is judged before any single block is judged, so a menu the page printed one
    label per paragraph goes as **one** `BodyEdit` and never as four. Only paragraphs can
    be cells: a run of label-shaped *headings* is a real listing (measured: a meetup
    list), and a list block is judged by `facts.page_frame.menu_items` instead.
    """
    texts = [
        _entry_text(entry) if isinstance(entry, dict) and entry.get("kind") == "paragraph" else ""
        for entry in raw
    ]
    return dict(frame_run(texts))


def _removal(block: BodyBlock) -> BodyEditKind | None:
    """Why this paragraph does not print, or `None` when it is the publisher's prose."""
    if block.kind != "paragraph":
        return None
    if not_text(block.text):
        return "source_chrome"
    if chrome_kind(block.text) is not None:
        return "chrome"
    widget = widget_kind(block.text)
    if widget is not None:
        return _WIDGET_EDITS[widget]
    if feedback_line(block.text):
        return "chrome"
    if (
        page_chrome(block.text)
        or polluted(block.text)
        or crumb_line(block.text)
        or doubled_author_line(block.text)
        or byline_close_line(block.text)
        or navigation_line(block.text)
        or credit_only(block.text)
        or widget_join(block.text)
        or (frame_label(block.text) and carries_control(block.text))
        or joined_rail(block.text)
        or company_note(block.text)
    ):
        return "chrome"
    return promotion_kind(block.text)


def _without_panels(
    blocks: list[BodyBlock],
    *,
    kept_at: list[int],
    modules_at: list[int],
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """The blocks without the page's module about a person, and one edit per line printed.

    Two shapes are that module, and both need a *run*: a speaker panel's `Name - role`
    lines, and the author box the page split into a name line and a line that opens
    mid-sentence ("is a news writer focused on …"). One such line alone can be the writer
    attributing a quotation or signing a letter, so one block cannot prove it.

    The author box needs a second fact as well, because a real sentence that opens with a
    name can look the same from two blocks: the pair has to stand inside the page's own
    module (a chrome removal within the three blocks before it, `modules_at`) or at the
    body's tail, which is where a page prints an author. A name and a bio alone in the
    middle of the article stay (owner's ruling, 2026-11-23).
    """
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    index = 0
    while index < len(blocks):
        start = index
        while (
            index < len(blocks)
            and _paragraph_text(blocks[index])
            and credit_line(blocks[index].text or "")
        ):
            index += 1
        if credit_panel([blocks[position].text or "" for position in range(start, index)]):
            edits.extend(
                ("chrome", blocks[position].text or "") for position in range(start, index)
            )
            continue
        index = start
        pair = (
            index + 1 < len(blocks)
            and _paragraph_text(blocks[index])
            and _paragraph_text(blocks[index + 1])
            and person_panel(blocks[index].text or "", blocks[index + 1].text or "")
            and _inside_a_module(kept_at[index], modules_at, blocks, index)
        )
        if pair:
            edits.extend(("chrome", blocks[position].text or "") for position in (index, index + 1))
            index += 2
            continue
        kept.append(blocks[index])
        index += 1
    return kept, edits


#: How close the page's own module has to stand to a name-and-bio pair for the pair to be
#: part of it. Three blocks is the widest gap a page leaves between its dateline, its
#: byline widget and its author box (measured on the open corpus).
MODULE_REACH = 3


def _inside_a_module(
    position: int, modules_at: list[int], blocks: list[BodyBlock], index: int
) -> bool:
    """Whether a name-and-bio pair stands in the page's author module, or at the tail."""
    if any(0 <= position - removed <= MODULE_REACH for removed in modules_at):
        return True
    return index + 1 >= len(blocks) - 1


def _paragraph_text(block: BodyBlock) -> bool:
    """Whether a block is a paragraph with words, the only shape a panel line takes."""
    return block.kind == "paragraph" and bool((block.text or "").strip())


def _list_removal(block: BodyBlock, seen: list[tuple[str, ...]]) -> BodyEditKind | None:
    """Why a list is the site's menu rather than the article's list, or `None`.

    The judgment lives in `facts.page_frame` (`list_removal`), with the label run and the
    rail shelf: one module owns "is this the page's frame?". The name stays because this
    is the orchestrator's call and the callers of `facts.body` read it here.
    """
    widget = widget_kind(" ".join(block.items), items=True)
    if widget is not None:
        return _WIDGET_EDITS[widget]
    removed = list_removal(block.items, seen)
    return "chrome" if removed is not None else None


def _headings_over_removed(
    blocks: list[BodyBlock], *, kept_at: list[int], removed: set[int]
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """A short heading whose very next block was the page's frame goes with it.

    "Our Sites" over a footer's list, "The Verge Daily" over its own promo: the heading
    names the block the paper did not print, so it would stand over nothing. Only a short
    heading is judged here (six words, no sentence end), which no article's section head
    under a removed label needs to fear.
    """
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        next_at = kept_at[index] + 1 if index < len(kept_at) else -1
        if block.kind == "heading" and len((block.text or "").split()) <= 6 and next_at in removed:
            end = _shelf_end(blocks, index + 1)
            removed_here = blocks[index:end]
            edits.append(("chrome", " ".join(_block_text(one) for one in removed_here)))
            index = end
            continue
        kept.append(block)
        index += 1
    return kept, edits


def _without_frame(
    blocks: list[BodyBlock],
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """The page's frame left after the block rules: a joined menu, a rail's shelf.

    Two shapes only reach here. A menu the page split into paragraphs was judged as
    paragraphs and welded into a list by `_joined_list`; it is judged again, as the list
    it is, and it goes as **one** edit so the reader panel states one removal. A rail
    heading ("Related", "More in: <story>") goes with the shelf under it, because the
    heading names other stories' titles, never the article's next section.
    """
    aligned = [_block_text(block) if block.kind == "paragraph" else "" for block in blocks]
    starts = dict(frame_run(aligned))
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        text = _block_text(block)
        if block.kind == "list" and menu_items(block.items):
            edits.append(("chrome", text))
            index += 1
            continue
        if index in starts:
            end = min(starts[index], len(blocks))
            edits.append(("chrome", " ".join(_block_text(one) for one in blocks[index:end])))
            index = end
            continue
        if block.kind == "heading" and rail_heading(text):
            # A rail heading names other stories, so it goes with its shelf; a rail heading
            # whose shelf the block rules already removed goes too, or it heads nothing.
            end = _shelf_end(blocks, index + 1)
            edits.append(("chrome", " ".join(_block_text(one) for one in blocks[index:end])))
            index = end
            continue
        kept.append(block)
        index += 1
    return kept, edits


def _shelf_end(blocks: list[BodyBlock], start: int) -> int:
    """Where a rail's shelf ends: the first block that is the writer's prose again."""
    index = start
    while index < len(blocks):
        block = blocks[index]
        if not shelf_block(_block_text(block), block.kind):
            break
        index += 1
    return index


def _block_text(block: BodyBlock) -> str:
    """A block's words, wherever the block keeps them."""
    return " ".join(block.word_texts()).strip()


def extent(body: Body, summary: str, *, whole: bool | None) -> TextExtent:
    """How much of the item the stored text is (`contracts.facts.TextExtent`).

    Three facts decide it, and the source states them: a body that says it
    withheld text is an excerpt however many words it kept, a body the payload
    cannot vouch for is an excerpt (`whole` is `False`), and a body with no words
    but a summary is an excerpt too (the source's card copy is not the article).
    """
    words = sum(block.words or 0 for block in body.blocks)
    if words:
        return "excerpt" if whole is False or body.withholds else "full"
    return "excerpt" if summary.strip() else "none"


def comparable_words(text: str) -> str:
    """A text reduced to comparable words: folded, without punctuation or spacing noise."""
    letters = "".join(char if char.isalnum() else " " for char in text.casefold())
    return " ".join(letters.split())


def _one_block(entry: object) -> BodyBlock | None:
    """One source block as a contract block, or `None` for a block with no words."""
    if not isinstance(entry, dict):
        raise FactsError("a body block is not an object")
    name = entry.get("kind")
    if not isinstance(name, str) or name not in _KINDS:
        raise FactsError(f"a body block kind the contract does not carry: {name!r}")
    kind = cast(BlockKind, name)
    for field_name in _KINDS[kind]:
        if not entry.get(field_name):
            return None
    if kind == "image":
        picture = _picture(entry)
        if picture is None:
            return None
        stated = entry.get("figcaption")
        caption = readable(stated) if isinstance(stated, str) and stated.strip() else None
        return BodyBlock(kind=kind, picture=picture, words=0, caption=caption)
    if kind == "table":
        raw_rows = entry.get("rows")
        if not isinstance(raw_rows, list) or not raw_rows:
            return None
        rows = []
        for raw in raw_rows:
            if not isinstance(raw, dict) or not isinstance(raw.get("cells"), list):
                return None
            rows.append(
                TableRow(
                    cells=[prose(str(cell)) for cell in raw["cells"]],
                    band=bool(raw.get("band", False)),
                )
            )
        header_raw = entry.get("header")
        header = [prose(str(cell)) for cell in header_raw] if isinstance(header_raw, list) else []
        caption_raw = entry.get("caption")
        caption = (
            prose(caption_raw) if isinstance(caption_raw, str) and caption_raw.strip() else None
        )
        table_block = BodyBlock(kind=kind, header=header, rows=rows, caption=caption)
        words = block_words(kind, None, None, table_block.extra_word_texts())
        if words == 0:
            return None
        return table_block.model_copy(update={"words": words})
    text = prose(entry["text"]) if isinstance(entry.get("text"), str) else entry.get("text")
    items = [prose(str(item)) for item in entry["items"]] if kind == "list" else []
    words = block_words(kind, text if isinstance(text, str) else None, items)
    if words == 0:
        return None
    if kind == "list":
        return BodyBlock(kind=kind, items=items, words=words)
    block: dict[str, Any] = {"kind": kind, "text": text, "words": words}
    if kind == "heading":
        level = entry.get("level")
        block["level"] = level if isinstance(level, int) and 1 <= level <= 6 else 3
    return BodyBlock(**block)


def _picture(entry: dict[str, Any]) -> Picture | None:
    """A body picture, sized only where its URL states a size, its caption made printable.

    A body picture is measured like a lead: the decode's record travels with the block
    (`picture_facts`), so the frame, the subjects and the palette reach the page.
    """
    return sized(
        url=entry.get("url"),
        credit=entry.get("credit"),
        width=entry.get("width"),
        height=entry.get("height"),
        sharpness=entry.get("sharpness"),
        contrast=entry.get("contrast"),
        focus_x=entry.get("focus_x"),
        focus_y=entry.get("focus_y"),
        ink=entry.get("ink"),
        flat=entry.get("flat"),
        edge=entry.get("edge"),
        missing=entry.get("missing"),
        unmeasured_reason=entry.get("unmeasured_reason"),
        px_source=entry.get("px_source"),
        frame=entry.get("frame"),
        bars=entry.get("bars"),
        caption=entry.get("caption"),
        caption_top=entry.get("caption_top"),
        subject=entry.get("subject"),
        baked_text=entry.get("baked_text"),
        picture_facts=entry.get("picture_facts"),
    )


def _alt(entry: object) -> str | None:
    """A picture block's own alt text, which is where an author portrait says what it is."""
    if not isinstance(entry, dict):
        return None
    value = entry.get("alt")
    return value if isinstance(value, str) else None
