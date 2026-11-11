"""What a block prints at, and what a person asked for, stated beside the layout
(ADR-0076; Q56, Q63, Q65, Q70).

A person writes a block as `{key, style, items, max}` and the composer decides
the rest. The settings surface has to say that decision in words, and it must not
compute it: a second table in TypeScript would drift the way every copy of a rule
does. So the layout a surface reads carries two facts beside each block:

- `chosen` — the values the person set, and `None` for each they left alone;
- `resolved` — what the composer will print, and which rule decided it.

**A choice is not an outcome.** The composer reads the block's role first
(`looks.resolve_look`), so `style: "lead"` with `look: "tile"` stores the tile and
prints a story. One fact for both would describe the choice as though it were the
page, so both travel, and the surface names the difference in words (Q70).

**An answer, not a setting.** Nothing here is written into a layout. `chosen` and
`resolved` are added to a *copy* on its way out, and `validate_layout` refuses a
block that carries either, so no client can freeze today's answer into a saved
paper: a save stores what a person chose and nothing else, and a round trip
(save → read → save) writes the same bytes.

**What `resolved` may state, and what it may not.** The composer reads the *items*
it placed (`arrange.look_at` passes the kinds of the ordered items, and the span
the page gives the block), and a settings response has not seen the day's
material. So the answer splits:

| the block | `look`, `width`, `height` | `because` |
|---|---|---|
| names the look, and the composer keeps it | that look | `explicit` |
| names a look the composer moves | what it prints | the composer's own code, with `adjusted_from` |
| names a role | the role's look | `style:<style>` |
| names no role, and its selection pins one kind | that kind's look | `selection-pins:<kind>` |
| names no role, and the day's items decide | `null` each | `depends-on-items` |
| cannot print at all (`max` of zero) | `null` each | `nothing-to-print` |

**The composer's own words, not a second code.** When the reader's look is moved,
`because` is the code the composer already uses (`role`, `too_narrow`) and
`adjusted_from` names the look the reader asked for. A payload word invented for
that case would be a second name for one fact, one layer up (Q71); the surface
does the phrasing, and it has both values to phrase with.

`nothing-to-print` is defensive and legacy-only: `services.layouts` refuses a
`max` below one, so no new write can produce such a block. A layout stored before
that rule, or an API client of its own, can still present one, and a read has to
answer it honestly rather than invent a look. A placeholder block is a settings
decision with its own reason; it is not reached by relaxing that floor.

**`resolved` is always an object; a value may be `null`.** A declined answer is
not a missing one: the surface has to say *why* it cannot name a look, and a
missing object has nowhere to put the reason. So the two ways of declining are
shipped as `because` values — `depends-on-items` (the selection admits several
kinds, or none) and `nothing-to-print` (the block is capped at no items) — and
`look`, `width` and `height` are `null` together, because a geometry the items
decide is not half known (`harness-local/answers.md` Q63, Q65).

A `null` look is the honest answer, not a shrug: the surface says *the paper
decides* and keeps the style-level facts it already knows.

`selection-pins:<kind>` is a **conditional**: the answer holds if the block
prints at all. It is not the composer's own reading, which sees the items; it is
the strongest claim the layout alone supports. And it is claimed only when the
whole selector leaves one kind (`pinned_kind`).
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from app.composition.arrange import BlockSpec, blocks_of
from app.composition.block_defaults import block_defaults
from app.composition.feed import feed_of
from app.composition.heights import AUTOMATIC_HEIGHT
from app.composition.kinds import KIND_WORDS
from app.composition.looks import resolve_look
from app.composition.widths import AUTOMATIC, WIDEST

#: The block names no role, and its selection does not pin one kind: the day's
#: items decide, and a settings response has not seen them.
DEPENDS_ON_ITEMS = "depends-on-items"

#: The block is capped at no items, so nothing can print whatever the day brings.
NOTHING_TO_PRINT = "nothing-to-print"

#: The stored spellings of "the composer decides". Neither is a choice (Q70).
NOTHING_SAID = frozenset({AUTOMATIC, AUTOMATIC_HEIGHT})


@dataclass(frozen=True, slots=True)
class Chosen:
    """What the person set, and `None` for each key they left to the paper.

    A choice is not an outcome (Q70): `style: "lead"` with `look: "tile"` stores
    the tile and prints a story, so the choice travels beside the page's answer
    instead of standing for it. `None` is "they set nothing here", never "the
    composer's value" — the surface tells those apart by looking at which keys
    the layout holds.
    """

    look: str | None
    width: str | None
    height: str | None

    def as_dict(self) -> dict[str, str | None]:
        """The payload's form, in the order the surface reads it."""
        return {"look": self.look, "width": self.width, "height": self.height}


@dataclass(frozen=True, slots=True)
class Resolved:
    """What a block prints at, or which rule leaves the answer to the items.

    `because` names the rule: `explicit`, the composer's own `role` or
    `too_narrow` when it moved the reader's choice, `style:<style>` or
    `selection-pins:<kind>` for an answer the block's own definition decides, and
    `DEPENDS_ON_ITEMS` or `NOTHING_TO_PRINT` for one it declines with. The three
    values are `None` exactly when the rule declines, so a decline is still an
    object with a reason in it (Q65). `width` and `height` are the block's own
    when it names one. `adjusted_from` is the look the reader asked for, and is
    set exactly when the composer moved it.
    """

    look: str | None
    width: str | None
    height: str | None
    because: str
    adjusted_from: str | None = None

    @classmethod
    def declined(cls, because: str) -> Resolved:
        """The answer that names no geometry, with the reason it cannot."""
        return cls(look=None, width=None, height=None, because=because)

    def as_dict(self) -> dict[str, str | None]:
        """The payload's form, in the order the surface reads it."""
        return {
            "look": self.look,
            "width": self.width,
            "height": self.height,
            "because": self.because,
            "adjusted_from": self.adjusted_from,
        }


# --- What the person set ---------------------------------------------------


def chosen_of(spec: BlockSpec) -> Chosen:
    """The values the person stored, and `None` for each they left alone.

    `auto` is the composer's own word for "you decide", so it is not a choice and
    the payload says `null` for it (Q70). `arrange.blocks_of` has already read a
    look, a width or a height outside the closed sets as absent, so nothing here
    has to know the menus.
    """
    return Chosen(
        look=None if spec.look in NOTHING_SAID else spec.look,
        width=None if spec.width in NOTHING_SAID else spec.width,
        height=None if spec.height in NOTHING_SAID else spec.height,
    )


# --- One block -------------------------------------------------------------


def resolved_for(spec: BlockSpec, pinned: str | None) -> Resolved:
    """What one block prints at, or the rule that leaves it to the day's items.

    `spec` is the block as the composer reads it (`arrange.blocks_of`, so an
    unknown role or look is already absent) and `pinned` is the one item kind its
    selection constrains every admitted item to (`pinned_kind`, or a panel's
    media). The look, width and height come from `block_defaults` — or from
    `looks.resolve_look` when the reader named one, because a default is not a
    choice — so the surface and the page cannot disagree on a value.

    A declined answer is returned as a `Resolved` whose three values are `None`,
    because the payload must always have somewhere to put the reason: a block with
    no role of its own and no single kind its selection pins (`DEPENDS_ON_ITEMS`),
    or one capped at no items at all (`NOTHING_TO_PRINT`).
    """
    if spec.max_items == 0:
        # Nothing can print, whatever the day brings: not a prediction, a bound.
        # It outranks the role, because a look nothing ever prints is no fact
        # about the page. Legacy-only: `services.layouts` refuses `max: 0`, so a
        # stored layout is the only thing that can ask this.
        return Resolved.declined(NOTHING_TO_PRINT)
    kinds = () if pinned is None else (pinned,)
    derived = block_defaults(style=spec.style, item_types=kinds, media=spec.media)
    width = spec.width or derived.width
    height = spec.height or derived.height
    chosen = chosen_of(spec).look
    if chosen is not None:
        # A choice, not a default: ask the composer's own rule with the reader's
        # look in it, because a role comes first and may move it (Q70).
        printed = resolve_look(
            WIDEST, kinds, look=chosen, style=spec.style, media=spec.media
        )
        if printed.adjusted_from is not None and printed.because is not None:
            # The composer's code and the look it moved travel unchanged (Q71).
            return Resolved(
                look=printed.look,
                width=width,
                height=height,
                because=printed.because,
                adjusted_from=printed.adjusted_from,
            )
        return Resolved(look=printed.look, width=width, height=height, because="explicit")
    if spec.style is not None:
        return Resolved(
            look=derived.look, width=width, height=height, because=f"style:{spec.style}"
        )
    if pinned is None:
        return Resolved.declined(DEPENDS_ON_ITEMS)
    return Resolved(
        look=derived.look, width=width, height=height, because=f"selection-pins:{pinned}"
    )


def pinned_kind(selection: Mapping[str, object]) -> str | None:
    """The one item kind a selector constrains every admitted item to, or `None`.

    A selector's `tags` are **alternatives** and its `groups` are conjunctions
    (`composition.feed.selects`). So a kind word does not pin a kind unless the
    whole selector leaves nothing else: `tags: ["video", "tech"]` admits a video
    *and* every article from a tech source, and the resolver's `tile` would be the
    projection claiming to know material it was never given (Q70 #1).

    The pin holds only when every tag is the same kind word and the one group, if
    there is one, is that kind word alone. Any alias admits a source's items
    whatever their kind; no source at all admits everything. A mixed selector, a
    group that mixes a kind word with a tag, or two branches naming different
    kinds all decline: the honest sentence is *the paper picks from the items it
    finds*, and a wrong pin says the settings know the day's material.

    `composition.feed.feed_of` owns the stored shapes, the case folding and the
    groups, so this reads its answer instead of a second copy of the rule.
    """
    feed = feed_of(selection)
    if feed.all_sources or feed.aliases:
        return None
    pinned: list[str] = []
    if feed.tags:
        by_tag = _one_kind(feed.tags)
        if by_tag is None:
            return None
        pinned.append(by_tag)
    if feed.groups:
        # Two groups are two alternatives, so they admit the kinds they name.
        if len(feed.groups) != 1:
            return None
        (terms,) = tuple(feed.groups)
        by_group = _one_kind(terms)
        if by_group is None:
            return None
        pinned.append(by_group)
    # Tags and groups are alternatives of each other, so both branches must name
    # the same kind; an empty list named no kind at all.
    return pinned[0] if len(set(pinned)) == 1 else None


def _one_kind(terms: frozenset[str]) -> str | None:
    """The one kind word a term set is made of, or `None` when it is anything else.

    A set of several terms names several things: a kind word beside a channel is
    one alternative among others, not a constraint on the whole selector.
    """
    if len(terms) != 1:
        return None
    (term,) = tuple(terms)
    return term if term in KIND_WORDS else None


def _pin(spec: BlockSpec) -> str | None:
    """The one kind the block's own definition pins, or `None` when nothing does.

    A panel's media is a pin of its own and the composer reads it first
    (`looks.resolve_look`), so it decides when it is there. Otherwise the block's
    selection decides, and `arrange.blocks_of` has already filled a silent block's
    selection in from its section.
    """
    return spec.media if spec.media is not None else pinned_kind(spec.selection)


# --- A layout, and the presets it may come from ----------------------------


def with_resolved(layout: Mapping[str, Any]) -> dict[str, Any]:
    """`layout` with each block's two answers beside it, ready for a settings read.

    A copy, because the caller's layout is the stored one: the answers travel
    beside it and never into it, so nothing here can reach a save. Every block the
    composer reads gets both objects, so a declined answer still says why it
    cannot name a look. A section that declares no blocks is left as it is — the
    composer prints one `main` block for it, which the surface has no row for and
    no name to show.
    """
    shaped = deepcopy(dict(layout))
    sections = shaped.get("sections")
    schema = shaped.get("schema")
    if not isinstance(sections, list) or not isinstance(schema, int) or isinstance(schema, bool):
        # A layout without a schema is not one this module can read declared
        # blocks from; `validate_layout` refuses it on save, so silence loses none.
        return shaped
    shaped["sections"] = [_section_resolved(section, schema) for section in sections]
    return shaped


def _section_resolved(section: object, schema: int) -> object:
    if not isinstance(section, Mapping):
        return section
    shaped = dict(section)
    blocks = shaped.get("blocks")
    if not isinstance(blocks, list):
        return shaped
    # The composer's reading of each block, by key: a block the composer cannot
    # read (`blocks_of` skips it) gets no answer rather than a guessed one.
    specs = {spec.key: spec for spec in blocks_of(shaped, schema)}
    shaped["blocks"] = [_block_resolved(block, specs) for block in blocks]
    return shaped


def _block_resolved(block: object, specs: Mapping[str, BlockSpec]) -> object:
    if not isinstance(block, Mapping):
        return block
    key = block.get("key")
    spec = specs.get(key) if isinstance(key, str) else None
    if spec is None:
        return dict(block)
    return {
        **block,
        # The choice first: the surface reads what the person set before what the
        # page prints, because the two may differ (Q70).
        "chosen": chosen_of(spec).as_dict(),
        "resolved": resolved_for(spec, _pin(spec)).as_dict(),
    }


def resolved_presets(
    presets: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """The named presets with each block's answers, so a block taken from one is not silent.

    The surface adds a block by cloning a preset's, and a reset writes the preset
    whole. Both would otherwise carry a raw layout — a block that says "Automatic"
    only because nobody asked the question. A copy is returned for each, so the
    preset a later request is made from is still the one that was authored.
    """
    return {name: with_resolved(preset) for name, preset in presets.items()}


__all__ = [
    "DEPENDS_ON_ITEMS",
    "NOTHING_TO_PRINT",
    "Chosen",
    "Resolved",
    "chosen_of",
    "pinned_kind",
    "resolved_for",
    "resolved_presets",
    "with_resolved",
]
