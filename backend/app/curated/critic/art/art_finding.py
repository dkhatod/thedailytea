"""The art judge's vocabulary: one finding, its severity, and the reads every rule shares.

`docs/art-direction.md` is the law this package measures. The law names eleven checks
(ghost, colour lineage, readable type, unplanned air, the numeral's ration, one native
title, one dominant, a title that fits, a subject never hidden, a still whole, movements
contiguous) and the page kit adds the twelfth: nothing prints outside the page. Each is one
module here; each returns `RuleRow`s, the critic's own vocabulary, so the report, the badness
tally and the review page read them without knowing art.

Two additions over the flow rules:

- A finding's `Reason.kind` is `art`, and its `params` carry the page and a `severity`.
  ORDER.md Layer 2 asks the judge to report what it finds before anything refuses a paper,
  so the loudness is stated with the finding and `styles/magazine/art.json` owns it.
- A finding that belongs to one item states `item`, which is what the colophon's "printed
  here, not hidden" counts (`flow/colophon_facts.py`).

This module holds no rule: only the row helper and the reads two or more rules need.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TypeGuard

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Reason, printable_tones
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.page_plan import Page, Palette, Primitive
from app.curated.contracts.picture_facts import PictureFacts, of
from app.curated.contracts.plates import body_pictures, printed_picture

from ..geometry import Box, boxes_of
from ..rules.rule_finding import Context, RuleRow

#: The counts the judge states about a reading it could not take. A rule that measures
#: nothing must say so: a pass over nothing is a lie (checklist 67).
UNMEASURED = "unmeasured"


def row(ctx: Context, code: str, page: int | None = None, **params: object) -> RuleRow:
    """One finding, with the rule's severity and page, as the contract's reason shape.

    `code` is `<rule>.<what>`, and `<rule>` is the key `ART_RULES` registers, so a row can
    never say it came from one rule and carry another's code.
    """
    stated: dict[str, object] = {**params, "severity": ctx.art.severity_of(rule_of(code))}
    if page is not None:
        stated["page"] = page
    return RuleRow(Reason(kind="art", code=code, params=stated), page)  # type: ignore[arg-type]


def rule_of(code: str) -> str:
    """The rule a finding's code belongs to: the code's first segment."""
    return code.split(".", 1)[0]


def picture_record(ctx: Context, picture: Primitive) -> Picture | None:
    """The measured picture record a print primitive draws, or `None` when the pool lacks it.

    A print primitive names the item whose picture it is (`picture_item_id`) and, when it prints
    one of the article's body pictures (an exhibit's detail frame, a card), the address it draws.
    The record is resolved by that address first (`src_key`, the same identity the composer
    dedupes by), so the judge sees every printed plate: a detail frame is measured against its own
    picture, never against the item's lead. A primitive that states no address keeps the lead; a
    picture with no item, or an item the pool lacks, is unmeasured and the judge says so.
    """
    item_id = picture.picture_item_id
    if item_id is None:
        return None
    facts: ItemFacts | None = ctx.facts.get(item_id)
    if facts is None:
        return None
    return printed_picture(picture.src, facts.picture, body_pictures(facts))


def item_pictures(facts: ItemFacts | None) -> Iterator[PictureFacts]:
    """Every measured picture an item states: its lead, then its body's own.

    The accent votes over the story's whole photography (D161), so a page's colour may come
    from a picture that is not the lead: the lineage set must hold all of them, or a page is
    called untraceable while it is stating exactly the colour its own article holds.
    """
    if facts is None:
        return
    pictures = [facts.picture] if facts.picture is not None else []
    pictures += [block.picture for block in facts.body if block.kind == "image" and block.picture]
    for picture in pictures:
        if picture is not None and picture.facts is not None:
            yield picture.facts


def named_items_of(ctx: Context, key: str | None) -> list[ItemFacts]:
    """Every item a primitive or a feature names: an item's id, or the entry id a band states.

    A reading page's picture names its item's id; a desk's band names the entry it prints
    (`anilist:195516`), which is the same show in another naming. Both are looked up here so a
    rule reads the art a page states whatever naming the desk wrote it in. One cover may be
    stated by several items, so the lookup answers with all of them.
    """
    if not key:
        return []
    found = ctx.facts.get(key)
    if found is not None:
        return [found]
    return [
        item for item in ctx.facts.values() if any(_states(entry, key) for entry in item.entries)
    ]


def _states(entry: Entry, key: str) -> bool:
    """Whether one entry answers to a key: its id, the series it belongs to, or its episode.

    A band's picture names the work (`anilist:195516`), while the entries that captured that
    cover state the episode (`anilist:195516:7`). Both name the same art, so both answer.
    """
    return key in (entry.entry_id, entry.series_id) or entry.entry_id.startswith(f"{key}:")


def picture_facts(ctx: Context, picture: Primitive) -> PictureFacts | None:
    """The measured facts of the picture a primitive draws, or `None` when it has none.

    A print primitive names the item whose picture it is (`picture_item_id`); the facts are
    that item's own record. A picture with no item, or an item the pool lacks, is unmeasured:
    the judge says so and measures nothing, rather than guessing a ground.
    """
    item_id = picture.picture_item_id
    if item_id is None:
        return None
    facts: ItemFacts | None = ctx.facts.get(item_id)
    if facts is None or facts.picture is None:
        return None
    return of(facts.picture)


def pictures_under(page: Page, box: Box) -> Iterator[tuple[Primitive, Box]]:
    """The pictures a box prints over, with their rectangles."""
    for other in boxes_of(page):
        primitive = other.primitive
        if primitive is None or primitive.type != "picture":
            continue
        across, down = other.overlap_px(box)
        if across > 0 and down > 0:
            yield primitive, other


def words_of(primitive: Primitive) -> str:
    """One text primitive's words, as the reader reads them."""
    return " ".join(line.text for line in primitive.lines).strip()


def palette_values(palette: Palette) -> Iterator[str]:
    """Every colour one palette states, whatever its slots, as lower-case hex."""
    for name in Palette.model_fields:
        value = getattr(palette, name, None)
        if isinstance(value, str) and value.startswith("#"):
            yield value.lower()


def picture_colours(facts: PictureFacts | None) -> Iterator[str]:
    """The tones a picture lends a page: its palette's colours and its own lead colour."""
    if facts is None:
        return
    if facts.colour is not None:
        yield facts.colour.lower()
    palette = facts.palette
    if palette is None:
        return
    for tone in (palette.night, palette.accent, palette.ink):
        yield tone.lower()
    for cluster in palette.clusters:
        yield cluster.hex.lower()
        # The two tones a page may print from that swatch (ADR-0113 §1): they are this
        # picture's own, derived by `printable_tones` from its measured cluster, so an accent
        # taken from them has lineage (D179's lineage check on the 30 November accent).
        for tone in printable_tones(cluster.hex):
            yield tone.lower()
    if palette.darkest_saturated is not None:
        yield palette.darkest_saturated.hex.lower()


def is_hex(value: object) -> TypeGuard[str]:
    """Whether a stated value is a colour the page draws, narrowing it to the hex it is."""
    return isinstance(value, str) and value.startswith("#")


__all__ = [
    "UNMEASURED",
    "is_hex",
    "item_pictures",
    "named_items_of",
    "palette_values",
    "picture_colours",
    "picture_facts",
    "picture_record",
    "pictures_under",
    "row",
    "rule_of",
    "words_of",
]


def spread_pages(pages: list[Page]) -> list[tuple[Page, ...]]:
    """The edition's spreads as page pairs: 1-2, 3-4, and a last odd page alone.

    The spread is the unit the numeral's ration and the dominant's rule speak about
    (art-direction §3 and §6). The critic's rhythm module measures a spread of its own for
    the pacing chart; this is the paper's mechanical pairing, and it is stated once here.
    """
    return [tuple(pages[at : at + 2]) for at in range(0, len(pages), 2)]
