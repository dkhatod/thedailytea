"""What a block in a layout prints at, stated beside the layout (ADR-0076; Q56, Q63).

A person writes a block as `{key, style, items, max}` and the composer decides
the rest. The settings surface has to say that decision in words, and it must not
compute it: a second table in TypeScript would drift the way every copy of a rule
does. So the layout a surface reads carries `resolved` beside each block — the
look, the width, the height, and which rule decided the look — and
`composition.block_defaults` is the one author of every value in it.

**An answer, not a setting.** Nothing here is written into a layout. `resolved`
is added to a *copy* on its way out, and `validate_layout` refuses a block that
carries it, so no client can freeze today's default into a saved paper: a save
stores what a person chose and nothing else, and a round trip
(save → read → save) writes the same bytes.

**What this may state, and what it may not.** The composer reads the *items* it
placed (`arrange.look_at` passes the kinds of the ordered items), and a settings
response has not seen the day's material. So the answer splits:

| the block | `look`, `width`, `height` | `because` |
|---|---|---|
| names the look itself | that look | `explicit` |
| names a role | the role's look | `style:<style>` |
| names no role, and its selection pins one kind | that kind's look | `selection-pins:<kind>` |
| names no role, and the day's items decide | `null` each | `depends-on-items` |
| cannot print at all (`max` of zero) | `null` each | `nothing-to-print` |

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
the strongest claim the layout alone supports.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from app.composition.arrange import BlockSpec, blocks_of
from app.composition.block_defaults import block_defaults
from app.composition.feed import feed_of
from app.composition.kinds import KIND_WORDS
from app.composition.widths import AUTOMATIC

#: The block names no role, and its selection does not pin one kind: the day's
#: items decide, and a settings response has not seen them.
DEPENDS_ON_ITEMS = "depends-on-items"

#: The block is capped at no items, so nothing can print whatever the day brings.
NOTHING_TO_PRINT = "nothing-to-print"


@dataclass(frozen=True, slots=True)
class Resolved:
    """What a block prints at, or which rule leaves the answer to the items.

    `because` names the rule: `explicit`, `style:<style>` or
    `selection-pins:<kind>` for an answer the block's own definition decides, and
    `DEPENDS_ON_ITEMS` or `NOTHING_TO_PRINT` for one it declines with. The three
    values are `None` exactly when the rule declines, so a decline is still an
    object with a reason in it (Q65). `width` and `height` are the block's own
    when it names one.
    """

    look: str | None
    width: str | None
    height: str | None
    because: str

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
        }


# --- One block -------------------------------------------------------------


def resolved_for(spec: BlockSpec, kinds: Sequence[str]) -> Resolved:
    """What one block prints at, or the rule that leaves it to the day's items.

    `spec` is the block as the composer reads it (`arrange.blocks_of`, so an
    unknown role or look is already absent) and `kinds` the item kinds its
    selection names (`admitted_kinds`). The look, width and height come from
    `block_defaults`, so the surface and the page cannot disagree on a value; the
    reader's own values are echoed as written, because a choice is not a default.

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
    derived = block_defaults(style=spec.style, item_types=kinds, media=spec.media)
    width = spec.width or derived.width
    height = spec.height or derived.height
    chosen = spec.look if spec.look and spec.look != AUTOMATIC else None
    if chosen is not None:
        return Resolved(look=chosen, width=width, height=height, because="explicit")
    if spec.style is not None:
        return Resolved(
            look=derived.look, width=width, height=height, because=f"style:{spec.style}"
        )
    pin = _pin(spec, kinds)
    if pin is None:
        return Resolved.declined(DEPENDS_ON_ITEMS)
    return Resolved(look=derived.look, width=width, height=height, because=f"selection-pins:{pin}")


def _pin(spec: BlockSpec, kinds: Sequence[str]) -> str | None:
    """The one kind the block's selection admits, or `None` when several or none do.

    A panel's media is a pin of its own and the composer reads it first
    (`looks.resolve_look`), so it decides when it is there. A selection that names
    no kind admits whatever the sources carry, which is the day's answer to give.
    """
    if spec.media is not None:
        return spec.media
    return kinds[0] if len(kinds) == 1 else None


def admitted_kinds(selection: Mapping[str, object]) -> tuple[str, ...]:
    """The item kinds a selector names, sorted so the answer does not depend on order.

    A kind word routes an item of that kind (`composition.feed.selects`), so a
    selector that writes one admits it and nothing else is claimed.
    `composition.feed.feed_of` owns the stored shapes, the case folding and the
    groups, so this reads its answer instead of a second copy of the rule.

    The order is not the composer's: `arrange.look_at` reads the kinds of the items
    it placed, and this cannot see them. Sorting says so — nothing downstream may
    read a meaning into which kind came first.
    """
    feed = feed_of(selection)
    named = set(feed.tags)
    for group in feed.groups:
        named |= group
    return tuple(sorted(KIND_WORDS & named))


# --- A layout, and the presets it may come from ----------------------------


def with_resolved(layout: Mapping[str, Any]) -> dict[str, Any]:
    """`layout` with each block's answer beside it, ready to answer a settings read.

    A copy, because the caller's layout is the stored one: the answer travels
    beside it and never into it, so nothing here can reach a save. Every block the
    composer reads gets an object, so a declined answer still says why it cannot
    name a look. A section that
    declares no blocks is left as it is — the composer prints one `main` block for
    it, which the surface has no row for and no name to show.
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
    answer = resolved_for(spec, admitted_kinds(spec.selection))
    return {**block, "resolved": answer.as_dict()}


def resolved_presets(
    presets: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """The named presets with each block's answer, so a block taken from one is not silent.

    The surface adds a block by cloning a preset's, and a reset writes the preset
    whole. Both would otherwise carry a raw layout — a block that says "Automatic"
    only because nobody asked the question. A copy is returned for each, so the
    preset a later request is made from is still the one that was authored.
    """
    return {name: with_resolved(preset) for name, preset in presets.items()}


__all__ = [
    "DEPENDS_ON_ITEMS",
    "NOTHING_TO_PRINT",
    "Resolved",
    "admitted_kinds",
    "resolved_for",
    "resolved_presets",
    "with_resolved",
]
