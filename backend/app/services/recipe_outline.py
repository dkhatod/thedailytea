"""What a page offers, as choices (ADR-0069).

A reader should not have to invent a CSS selector to add a source. Once the host
holds the page, the page can answer the question instead: which blocks repeat,
and where inside one block do the headline, the link, the body and the rest live.
This module derives those answers. It never fetches and never stores.

Every suggestion carries a structured reason, `{code, params}`, so the surface can
say why a block is offered instead of asserting it. Every suggested selector is
checked with the same `ScrapeField` rule the scraper uses, so a pick cannot
promise something a fetch would not read.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.plugins.sdk import ScrapeField
from app.services.text import squeeze

if TYPE_CHECKING:  # the parser is a lazy import everywhere in the host
    from scrapling import Selector

Reason = dict[str, Any]

# A block inside these is chrome: a menu is not a story, however often it repeats.
CHROME_TAGS = frozenset(
    {
        "script",
        "style",
        "noscript",
        "template",
        "svg",
        "iframe",
        "nav",
        "header",
        "footer",
        "aside",
        "form",
    }
)
# An item is a container. These hold text, a link or an icon, never a story.
LEAF_TAGS = frozenset(
    {
        "a",
        "span",
        "b",
        "i",
        "em",
        "strong",
        "small",
        "img",
        "br",
        "hr",
        "p",
        "time",
        "picture",
        "source",
        "button",
        "label",
        "input",
        "select",
        "textarea",
    }
)
# State classes say what a control is doing, never what a story is.
STATE_CLASSES = frozenset(
    {
        "active",
        "hidden",
        "open",
        "current",
        "selected",
        "clearfix",
        "sr-only",
        "screen-reader-text",
        "visually-hidden",
        "no-js",
        "is-active",
        "is-open",
    }
)
CLASS_TOKEN = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*$")
# CSS modules and Tailwind's JIT write names such as `q0eggf4`: a letter, a digit,
# a letter. They change on the next deploy, so a selector built on one is fragile.
GENERATED_CLASS = re.compile(r"[A-Za-z]\d[A-Za-z]")
# How many members of a group are measured before it is scored.
SAMPLED_MEMBERS = 8
HEADLINE_TAGS = frozenset({"h1", "h2", "h3", "h4"})
# A block shorter than this is a label, a caption or a menu entry.
MIN_BLOCK_TEXT = 24
MIN_REPEAT = 3
# Measuring every class group on a heavy page costs more than it is worth; the
# biggest groups hold every repeated story list there is.
MEASURED_GROUPS = 24
SAMPLE_CHARS = 88
# Enough of the first line to tell two lists apart, short enough that a nested
# wrapper of the same card collapses into the card.
LIST_IDENTITY_CHARS = 60
# A block with this much text is content even when it carries no headline of its own.
SUBSTANTIAL_TEXT = 120
# A paragraph is prose. Below this, a block without a headline is a list of labels.
LONG_BLOCK_TEXT = 300
# A suggestion that reads one story in twelve is noise, not a suggestion.
MIN_PICK_MATCHES = 2
# Above this, a block that does not carry a headline each is a wrapper or a menu.
MAX_LOOSE_LINKS = 6
# Some elements are named for the thing. `article` is the strongest signal a page
# can give, and a wrapper that merely contains one should not outrank it.
TAG_BIAS = {"article": 1.35, "li": 1.1, "section": 1.05}
# Below this, an anchor's text is a menu label, not a headline.
HEADLINE_LINK_CHARS = 40

ROLE_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("body", ("article-body", "entry-content", "post-content", "prose")),
    ("summary", ("summary", "deck", "standfirst", "excerpt", "lede", "subtitle")),
    ("author", ("byline", "author", "writer", "contributor")),
    ("published_at", ("published", "dateline", "timestamp", "date")),
    ("title", ("headline", "title", "heading", "hed")),
)
@dataclass(frozen=True, slots=True)
class ItemCandidate:
    """One guess at the repeated block that holds a story."""

    selector: str
    count: int
    sample: str
    #: True when the selector leans on a class name the site generates.
    fragile: bool
    reason: Reason


@dataclass(frozen=True, slots=True)
class FieldPick:
    """One guess at where a field lives inside the repeated block."""

    key: str
    selector: str
    attr: str | None
    html: bool
    sample: str
    matched: int
    sampled: int
    #: True when the selector leans on a class name the site generates.
    fragile: bool
    reason: Reason


def _tag_of(node: Selector) -> str:
    return node.tag.lower() if isinstance(node.tag, str) else ""


def _fragile(selector: str) -> bool:
    return any(GENERATED_CLASS.search(token) for token in selector.split(".")[1:])


def _class_tokens(attrib: Mapping[str, object]) -> list[str]:
    """The classes on an element that could survive a redesign."""
    tokens: list[str] = []
    declared = attrib.get("class")
    for raw in (declared if isinstance(declared, str) else "").split():
        token = raw.strip()
        if not token or token in STATE_CLASSES or len(token) > 32:
            continue
        # Three or more digits in a class name is a hash or a breakpoint.
        if sum(character.isdigit() for character in token) > 2:
            continue
        if CLASS_TOKEN.match(token):
            tokens.append(token)
    return tokens


def _walk(node: Selector, *, skip_chrome: bool = True):
    """Depth-first over the parts of a page that can hold content."""
    for child in node.children:
        tag = _tag_of(child)
        if skip_chrome and tag in CHROME_TAGS:
            continue
        yield child, tag
        yield from _walk(child, skip_chrome=skip_chrome)


def _sample_of(node: Selector) -> str:
    """The line a reader would recognise this block by, chrome excluded."""
    content = list(_content_nodes(node))
    for element in content:
        if _tag_of(element) in HEADLINE_TAGS:
            text = squeeze(element.get_all_text())
            if text:
                return text[:SAMPLE_CHARS]
    return squeeze(" ".join(_css_first(element, "::text") for element in content))[:SAMPLE_CHARS]


def _content_nodes(node: Selector):
    """Descendants that are content. A menu inside a block is still a menu."""
    for child in node.children:
        if _tag_of(child) in CHROME_TAGS:
            continue
        yield child
        yield from _content_nodes(child)


@dataclass(frozen=True, slots=True)
class _Metrics:
    """What a block holds, counted without its chrome."""

    text_chars: int
    links: int
    headlines: int
    longest_anchor: int


def _metrics(node: Selector) -> _Metrics:
    text_chars = 0
    links = 0
    headlines = 0
    longest_anchor = 0
    for element in _content_nodes(node):
        tag = _tag_of(element)
        direct = element.css("::text").get()
        if isinstance(direct, str):
            text_chars += len(squeeze(direct))
        if tag == "a":
            links += 1
            longest_anchor = max(longest_anchor, len(squeeze(element.get_all_text())))
        elif tag in HEADLINE_TAGS:
            headlines += 1
    return _Metrics(text_chars, links, headlines, longest_anchor)


def _length_factor(chars: float) -> float:
    """A story is a sentence or two. A menu entry and a page of text are not."""
    if 40 <= chars <= 700:
        return 1.0
    if chars < 40:
        return 0.4
    return 0.7


def _link_factor(links: int) -> float:
    """One story links to itself a few times. A menu links to everything."""
    if links == 0:
        return 0.0
    if links <= 6:
        return 1.0
    if links <= 12:
        return 0.6
    return 0.25


def _headline_factor(headlines: int) -> float:
    """One story has one headline. A wrapper holds many; a teaser may hold none."""
    if headlines == 1:
        return 1.0
    if headlines == 0:
        return 0.45
    return 0.2


def _reads_as_a_story(average_text: float, anchors: float) -> bool:
    """Without a headline each, a block still has to read like prose.

    A story list shows a long headline, a date, a picture, or a paragraph. A menu
    shows short labels, and a tag cloud shows words. This is the line between them.
    """
    return anchors >= HEADLINE_LINK_CHARS or average_text >= LONG_BLOCK_TEXT


def _anchor_factor(chars: float) -> float:
    """A menu label is short. A headline is a sentence."""
    if chars >= HEADLINE_LINK_CHARS:
        return 1.0
    if chars >= 18:
        return 0.6
    return 0.15


def item_candidates(document: Selector, *, limit: int = 6) -> list[ItemCandidate]:
    """The blocks on this page that repeat, best first.

    Every `tag` and every `tag.class` on the page is a group. Scoring picks the
    groups that look like stories: many members, one headline each, a little
    text, a few links. Only the largest groups are measured, which keeps a page
    with a thousand classes under a tenth of a second.
    """
    groups: dict[str, list[Selector]] = {}
    for node, tag in _walk(document):
        if tag in LEAF_TAGS:
            continue
        groups.setdefault(tag, []).append(node)
        for token in _class_tokens(node.attrib):
            groups.setdefault(f"{tag}.{token}", []).append(node)
    biggest = sorted(groups.items(), key=lambda row: (-len(row[1]), row[0]))[:MEASURED_GROUPS]

    scored: list[tuple[float, str, list[Selector]]] = []
    for selector, members in biggest:
        if len(members) < MIN_REPEAT:
            continue
        head = members[:SAMPLED_MEMBERS]
        measured = [_metrics(node) for node in head]
        average_text = sum(m.text_chars for m in measured) / len(head)
        if average_text < MIN_BLOCK_TEXT:
            continue
        links = sum(m.links for m in measured) / len(head)
        headlines = sum(m.headlines for m in measured) / len(head)
        anchors = sum(m.longest_anchor for m in measured) / len(head)
        with_one_headline = sum(1 for m in measured if m.headlines == 1) / len(head)
        # A story block holds one headline each, or carries its headline inside
        # the link. A wrapper around many stories links everywhere and reads as a
        # list of lists; a menu is labels, so it has almost no text of its own.
        if with_one_headline < 0.5 and (
            links > MAX_LOOSE_LINKS or not _reads_as_a_story(average_text, anchors)
        ):
            continue
        if round(headlines) >= 2:
            continue
        score = (
            len(members)
            * _link_factor(round(links))
            * _headline_factor(round(headlines))
            * _length_factor(average_text)
            * _anchor_factor(anchors)
            * TAG_BIAS.get(selector.split(".", 1)[0], 1.0)
        )
        if score <= 0:
            continue
        scored.append((score, selector, members))
    scored.sort(key=lambda row: (-row[0], -len(row[2]), row[1]))

    candidates: list[ItemCandidate] = []
    offered: set[str] = set()
    for _score, selector, members in scored:
        # `article`, `article.post` and `article.hentry` are one answer, not five.
        # The first line of the first block names the list; the same line twice
        # means the same list at a different level of the page.
        sample = _sample_of(members[0])
        # A block whose content starts with nothing readable is a wrapper. Nested
        # wrappers of one card read the same, so one line is the whole identity.
        identity = sample[:LIST_IDENTITY_CHARS]
        if not sample or identity in offered:
            continue
        offered.add(identity)
        head = [_metrics(node) for node in members[:8]]
        candidates.append(
            ItemCandidate(
                selector=selector,
                count=len(members),
                sample=sample,
                fragile=_fragile(selector),
                reason={
                    "code": "repeated_blocks",
                    "params": {
                        "count": len(members),
                        "with_links": sum(1 for m in head if m.links > 0),
                        "with_headline": sum(1 for m in head if m.headlines == 1),
                        "sampled": len(head),
                        "text_chars": round(sum(m.text_chars for m in head) / len(head)),
                    },
                },
            )
        )
        if len(candidates) >= limit:
            break
    return candidates


def _hint_role(node: Selector) -> str | None:
    classes = f" {(node.attrib.get('class') or '').lower()} "
    for role, hints in ROLE_HINTS:
        if any(f" {hint}" in classes or f"{hint}-" in classes for hint in hints):
            return role
    return None


def _fields_of(node: Selector, tag: str) -> list[tuple[str, str | None]]:
    """Every field one element could supply, with the attribute to read."""
    found: list[tuple[str, str | None]] = []
    if tag in HEADLINE_TAGS:
        found.append(("title", None))
    if tag == "a":
        href = squeeze(node.attrib.get("href"))
        if href:
            found.append(("url", "href"))
            # A headline often lives inside its own link, so the anchor is the
            # title too. The count decides which reading the reader sees.
            if len(squeeze(node.get_all_text())) >= 18:
                found.append(("title", None))
    if tag == "img":
        src = "src" if squeeze(node.attrib.get("src")) else "data-src"
        if squeeze(node.attrib.get(src)):
            found.append(("image", src))
    if tag == "time":
        found.append(("published_at", "datetime" if squeeze(node.attrib.get("datetime")) else None))
    role = _hint_role(node)
    if role:
        found.append((role, None))
    if tag in {"p", "blockquote"} and not found:
        found.append(("body", None))
    return found


def _css(node: Selector, selector: str) -> Any:
    """A guess the parser rejects reads as no match, never as a crash."""
    try:
        return node.css(selector)
    except Exception:
        return []


def _extract(node: Selector, selector: str, attr: str | None, html: bool) -> str:
    """Read a field exactly the way the scraper reads it."""
    field = ScrapeField(selector=selector, attr=attr, html=html, required=False)
    value = _css_first(node, field.css())
    return squeeze(value) if isinstance(value, str) else ""


def _css_first(node: Selector, selector: str) -> str:
    try:
        value = node.css(selector).get()
    except Exception:
        return ""
    return value if isinstance(value, str) else ""


def _selector_attempts(node: Selector, tag: str) -> list[str]:
    """Shortest-first guesses, in the shape a person would write."""
    attempts: list[str] = []
    parent = node.parent
    parent_tag = _tag_of(parent) if parent is not None else ""
    # A link inside a headline is the headline: `h2 > a` names it exactly.
    if parent_tag in HEADLINE_TAGS:
        attempts.append(f"{parent_tag} > {tag}")
    # The bare tag comes before any parent chain: `p` reads better than
    # `div.entry > p`, and the value check below proves it lands on the element.
    attempts.append(tag)
    # When the tag is ambiguous, its own class is the next shortest handle.
    tokens = _class_tokens(node.attrib)
    if tokens:
        attempts.append(f"{tag}.{tokens[0]}")
    parent_tokens = _class_tokens(parent.attrib) if parent is not None else []
    if parent_tokens:
        attempts.append(f"{parent_tag}.{parent_tokens[0]} > {tag}")
    if parent_tag and parent_tag not in {"div", "body", "html", "span"}:
        attempts.append(f"{parent_tag} > {tag}")
    unique: list[str] = []
    for attempt in attempts:
        if attempt not in unique:
            unique.append(attempt)
    return unique


def _pick_selector(
    node: Selector, tag: str, root: Selector, attr: str | None, html: bool
) -> str | None:
    """The shortest attempt that reads this exact element from the block root."""
    for attempt in _selector_attempts(node, tag):
        matches = _css(root, attempt)
        if len(matches) == 0:
            continue
        if squeeze(matches[0].get_all_text()) != squeeze(node.get_all_text()):
            continue
        if not _extract(root, attempt, attr, html):
            continue
        return attempt
    return None


def field_picks(
    document: Selector,
    items: str,
    *,
    sample_items: int = 12,
    per_field: int = 4,
) -> dict[str, list[FieldPick]]:
    """Where each field lives inside the block the reader picked."""
    try:
        nodes = document.css(items)
    except Exception:
        return {}
    if not nodes:
        return {}
    sample = nodes[:sample_items]
    root = sample[0]

    samples: dict[tuple[str, str, str | None, bool], str] = {}
    visible: dict[tuple[str, str, str | None, bool], bool] = {}
    tags: dict[tuple[str, str, str | None, bool], str] = {}
    for node, tag in _walk(root, skip_chrome=False):
        for key, attr in _fields_of(node, tag):
            html = key == "body"
            selector = _pick_selector(node, tag, root, attr, html)
            if not selector:
                continue
            identity = (key, selector, attr, html)
            if identity in samples:
                continue
            shown = squeeze(node.get_all_text())[:SAMPLE_CHARS]
            value = shown or _extract(
                node, selector, attr, html
            )[:SAMPLE_CHARS]
            # A reader has to recognise the value; an empty one teaches nothing.
            if not value:
                continue
            samples[identity] = value
            visible[identity] = bool(shown)
            tags[identity] = _tag_of(node)

    total: dict[tuple[str, str, str | None, bool], int] = {}
    for node in sample:
        for identity in samples:
            key, selector, attr, html = identity
            if _extract(node, selector, attr, html):
                total[identity] = total.get(identity, 0) + 1

    grouped: dict[str, list[FieldPick]] = {}
    for identity, matched in sorted(
        total.items(),
        key=lambda row: (-row[1], not visible[row[0]], len(row[0][1]), row[0][1]),
    ):
        if matched < MIN_PICK_MATCHES or matched * 5 < len(sample) * 2:
            continue
        key, selector, attr, html = identity
        grouped.setdefault(key, []).append(
            FieldPick(
                key=key,
                selector=selector,
                attr=attr,
                html=html,
                sample=samples[identity],
                matched=matched,
                sampled=len(sample),
                fragile=_fragile(selector),
                reason={
                    "code": "role_match",
                    "params": {
                        "tag": tags[identity],
                        "matched": matched,
                        "sampled": len(sample),
                    },
                },
            )
        )
    return {key: picks[:per_field] for key, picks in grouped.items()}
