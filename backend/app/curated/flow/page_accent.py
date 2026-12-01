"""A page prints the accent its own article's pictures lend it, and says where it came from.

ADR-0113 §2: one resolver (`flow.accent`) answers for an article, a show, a channel or the
day; this module is the article's one consumer on a composed plan. A picture-led article was
the owner's headline finding in the eye study (`harness-local/review/eye-2026-12-01/`): the
page's one chromatic colour is the article's own, so a page of "the Mercedes assist" is green
and a page of "the Verge's tablet" is lime, inside one house hand.

The pass reads only the plan and the facts: a page that prints a feature (`Page.feats`)
takes the accent resolved from that feature's pictures, as `accent` (marks, rules, fills) and
`accent_paper` (type on the paper). A page whose article states no usable colour keeps the
edition's own palette and no reason: a page never invents a colour to look designed.

The reason rides the page (`Page.reasons`) and the folio states it in the one clause it has
room for (`flow.page_names.align_folios`). The palette's own mount (`mat`) is re-tinted from
the new accent, because it is that accent mixed into the paper, and a stale mount is a
colour with no lineage.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan, Palette

from .accent import Accent, accent_of
from .pictures import pictures_of
from .plan import mat_tint

#: The hue names a folio may print: the resolver's own lexicon, rounded to a reader's word.
_HUE_WORDS: tuple[tuple[float, str], ...] = (
    (29.0, "red"),
    (65.0, "orange"),
    (100.0, "yellow"),
    (145.0, "green"),
    (195.0, "teal"),
    (264.0, "blue"),
    (305.0, "purple"),
    (350.0, "pink"),
)


def hue_word(hue: float | None) -> str:
    """The reader's word for an OKLCH hue, or empty when the accent states no hue.

    The folio has one clause and prints a word, never a number: the structured reason on the
    page carries the exact hue, chroma and share for the judge and the log.
    """
    if hue is None:
        return ""
    return min(_HUE_WORDS, key=lambda pair: _gap(pair[0], hue))[1]


def _gap(one: float, other: float) -> float:
    """The shorter way round the wheel between two hues."""
    gap = abs(one - other) % 360.0
    return min(gap, 360.0 - gap)


def words_of(item: ItemFacts) -> str:
    """Everything the article says, which is where a colour it names is written.

    The title and the body's words, in the source's own order: a caption is the publisher's
    sentence about a picture, and the eye study's rule is that the *article* names its colour.
    """
    parts = [item.title or "", item.deck or "", *(block.text or "" for block in item.body)]
    return " ".join(part for part in parts if part).strip()


def article_accent(item: ItemFacts) -> Accent:
    """One article's accent: its own pictures vote, its own words may name the colour."""
    return accent_of(pictures_of(item), words_of(item), scope="article", item=item.item_id)


def folio_note(reason: Reason) -> str:
    """The one clause a folio prints for an accent reason, or empty when the page prints ink.

    The folio states the colour in words, as v7 does ("Colour: the green of the car's
    hands-free icon"). The engine's folio slot holds a clause of about twenty tracked capitals,
    not a sentence, so the words are the colour and how it was found; the exact hue, chroma,
    share, source hex and contrast ride the reason's own params for the judge and the log. A
    longer sentence needs a folio slot the style does not have.
    """
    params = reason.params or {}
    if params.get("source_hex") is None:
        return ""
    if reason.code == "accent.named_by_text" and params.get("word"):
        return f"{params['word']}, named"
    hue = params.get("hue")
    word = hue_word(float(hue)) if isinstance(hue, int | float) else ""
    return f"colour: {word}" if word else ""


def _recoloured(palette: Palette, accent: Accent) -> Palette:
    """The page's palette with the article's accent, and the mount that accent tints."""
    paper = palette.paper
    return palette.model_copy(
        update={
            "accent": accent.vivid,
            "accent_paper": accent.deep,
            "mat": mat_tint(paper, accent.deep, palette.ink),
        }
    )


def accent_pages(
    composed: PagePlan,
    facts: Mapping[str, ItemFacts],
    *,
    base: Palette | None = None,
) -> PagePlan:
    """Every page that prints an article takes that article's accent; the rest keep theirs.

    One resolution per article, not per page: a two-page feature is one accent, and the
    second page cannot disagree with the first. A page that prints two features (a brief
    under a feature) takes the accent of the one it leads with, because a page states one.
    """
    resolved: dict[str, Accent] = {}
    pages: list[Page] = []
    for page in composed.pages:
        item = facts.get(page.feats[0]) if page.feats else None
        if item is None:
            pages.append(page)
            continue
        accent = resolved.get(item.item_id)
        if accent is None:
            accent = resolved[item.item_id] = article_accent(item)
        palette = page.palette or base or composed.palette
        if accent.source_hex is None or palette is None:
            pages.append(page)
            continue
        pages.append(
            page.model_copy(
                update={
                    "palette": _recoloured(palette, accent),
                    "reasons": [*page.reasons, accent.reason],
                }
            )
        )
    return composed.model_copy(update={"pages": pages})


__all__ = [
    "accent_pages",
    "article_accent",
    "folio_note",
    "hue_word",
    "words_of",
]
