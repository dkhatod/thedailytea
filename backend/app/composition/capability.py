"""What an item can carry: a fact about material, not about looks (TASK-DK0234).

A look is a claim about required content (`looks.Look.needs`). This module answers
the other half of every such claim — the fields an item actually fills — and
compares the two, so no look can outrun its material.

It is its own module because the answer is a fact about *material*. A plugin or a
recipe declares what it can fill by filling it; `facets.facets_of` resolves that
payload into the strings, pictures and times a look draws (design §4); nothing
here enumerates a kind, so a new plugin prints in every look its fields carry
with no entry anywhere. `looks` asks this module; it does not own it.

The one thing not in a facet is `body`: the text a story or a brief sets. Its
rule lives here, next to the comparison that uses it, and it is the strictest
rule in the file on purpose — an item with a headline and air is the defect the
whole gate exists to refuse.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.composition.measure import BlockItem

#: The facet names an item may carry, in `Facets`' own spelling, so a look's
#: `needs` may ask for any of them.
_FACET_FIELDS = ("art", "badge", "duration_s", "place", "subtitle", "summary", "when")

#: The block kinds whose text a story or a brief can set. A picture block is
#: `art`, a different field: counting one as prose is how a photo essay becomes
#: story-eligible with nothing to set.
_TEXT_KINDS = frozenset({"paragraph", "quote", "heading"})


def fields_of(item: BlockItem) -> frozenset[str]:
    """The fields one item actually fills: what a look may draw from it.

    Every name but `body` is a facet, so a stored value of the wrong type is
    already `None` here (`facets` is tolerant on read) and cannot claim a look.
    `body` is the text beyond the headline, which is what a story and a brief
    set.

    A field the item leaves empty is missing, and that is the recipe case: a
    `web_recipe` that declares a body selector which matched nothing stores
    `body: []`, and an item with no text beyond its headline cannot be a story.
    No recipe-specific branch exists, because the recipe's capability is the
    payload it filled.
    """
    present: set[str] = set()
    if item.title is None:
        # An item a caller built by hand may not *state* a title at all: unknown is not absent, so
        # it counts as carried whenever the item carries anything to print. A stated empty title
        # is a title the paper does not have, and a look may refuse it (TASK-DK0266).
        if item.text.strip() or item.blocks:
            present.add("title")
    elif item.title.strip():
        present.add("title")
    if _has_body(item):
        present.add("body")
    facets = item.facets
    if facets is None:
        # A caller that built the item by hand (a test, a sketch, a hand-back)
        # still states the fields the item itself carries.
        if item.image_url:
            present.add("art")
        if item.summary:
            present.add("summary")
        if item.byline:
            present.add("subtitle")
    else:
        present |= {name for name in _FACET_FIELDS if getattr(facets, name) is not None}
    return frozenset(present)


def _body_text(item: BlockItem) -> str:
    """The text the item carries beyond its headline, as the measure sees it.

    `item.text` is the measurement text and begins with the headline
    (`measure.item_text` joins the title first), so the body is what follows the
    first line exactly when that line *is* the headline. A text that does not
    begin with the headline was built by a caller: it is all content, and the
    headline is stated separately.
    """
    text = item.text.strip()
    headline = (item.title or "").strip()
    if headline:
        first, _, rest = text.partition("\n")
        if first.strip() == headline:
            return rest.strip()
    return text


def _has_body(item: BlockItem) -> bool:
    """Whether the item carries text beyond its headline.

    Empty or blank text is no body — the check is on what follows the headline,
    not on whether the string differs from it. A hand-built item may carry its
    body as blocks and no measurement text, so a *text* block counts too, and
    only a text block: a photo essay's blocks are pictures, which is `art`.
    """
    if _body_text(item):
        return True
    return any(_is_text_block(block) for block in item.blocks)


def _is_text_block(block: object) -> bool:
    """Whether one body block carries text a story or a brief can set.

    A plain string is the older form of a text block (`BlockItem.blocks` holds
    `str | Mapping`), so it is text by definition.
    """
    if isinstance(block, str):
        return bool(block.strip())
    if not isinstance(block, Mapping):
        return False
    if block.get("kind") not in _TEXT_KINDS:
        return False
    text = block.get("text")
    return isinstance(text, str) and bool(text.strip())


def look_fields(items: Sequence[BlockItem], *, one_unit: bool) -> frozenset[str] | None:
    """What a block's items carry, asked the way the look reads the block.

    `one_unit` is `looks.Look.one_unit`: a grid or a grouped look draws an item as
    one inseparable unit — a cell at the block's single aspect, a day group — so
    **every** item must carry it, and the answer is the intersection. One
    pictureless item would otherwise take the whole grid with it and print a plate
    where the others print covers.

    A stacked look places each item on its own rows, so the block is not demoted
    by its weakest item: the answer is the **union**, and an item that cannot
    carry the look the block takes narrows by its own fields. One
    bodyless item must not turn a page of stories into a page of headlines.

    A block with no items is `None`, not the empty set: a caller that has no
    material has not said what it lacks, and "nothing known" must not refuse
    every look.
    """
    if not items:
        return None
    fields = [fields_of(item) for item in items]
    return frozenset.intersection(*fields) if one_unit else frozenset.union(*fields)


def block_fields(items: Sequence[BlockItem]) -> frozenset[str] | None:
    """What every item in a block can carry, when the look is not known yet.

    The conservative half of `look_fields`: a caller that has not resolved a look
    (the settings answer, a default) cannot know whether the block will print one
    unit or one item per row, so it claims nothing the weakest item cannot carry.
    """
    return look_fields(items, one_unit=True)


def unmet(needs: frozenset[str], fields: frozenset[str] | None) -> tuple[str, ...]:
    """The fields a look needs and the item does not carry, in name order.

    `fields is None` means the caller does not know the material — a settings
    read has not seen the day's items (Q74) — so nothing is missing. An unknown
    is not a refusal, and `because` stays silent rather than accusing the item.
    """
    if fields is None:
        return ()
    return tuple(sorted(needs - fields))


def culprit(items: Sequence[BlockItem], needs: frozenset[str]) -> BlockItem | None:
    """The item whose own fields lack a look's needs — the one a refusal has to name.

    A block-level answer is an intersection: the block went without a field because *one* item did,
    and a reviewer needs that item, not the block in the abstract (TASK-DK0266). The first in
    reading order is enough: it is the one that decided the intersection.
    """
    for item in items:
        if unmet(needs, fields_of(item)):
            return item
    return None


def subject(
    block: str, items: Sequence[BlockItem], needs: frozenset[str], *, one_unit: bool
) -> dict[str, object]:
    """Who a block's refusal was taken about: the block, and the item that took the look from it."""
    behind = culprit(items, needs)
    return {
        "scope": "block" if one_unit else "item",
        "block": block,
        "item": str(behind.item_version_id) if behind is not None else None,
    }


def eligible(fields: frozenset[str] | None, look: str) -> bool:
    """Whether an item carrying `fields` can print in `look` (derived, once)."""
    # The catalogue imports this module, so the lookup is local: the arrow
    # material → looks stays one-way, and there is no import cycle to arrange.
    from app.composition.looks import LOOKS

    entry = LOOKS.get(look)
    return entry is not None and not unmet(entry.needs, fields)


__all__ = [
    "block_fields",
    "culprit",
    "eligible",
    "fields_of",
    "look_fields",
    "subject",
    "unmet",
]
