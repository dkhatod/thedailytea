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
material. So the answer splits, and each fact has one field (Q74):

| the block | geometry | `decided_by` | `because` |
|---|---|---|---|
| names the look, composer keeps it | that look | `{block, look}` | `null` |
| names a look the composer moves | what prints | `{block, look}` | its code |
| names a role | the role's look | `{block, style, {style}}` | `null` |
| no role, selection pins a kind | that kind's look | `{block, selection-pins, …}` | `null` |
| no role, items decide | `null` each | `{paper, depends-on-items}` | `null` |
| cannot print (`max` 0) | `null` each | `{paper, nothing-to-print}` | `null` |

`because` is `null` in every row whose last column is, and carries `role` or
`too_narrow` with `adjusted_from` when the composer moved the reader's choice.

**`decided_by` is the repo's structured reason**, `{kind, code, params}` and
never prose (`AGENTS.md`; Q75). `kind` says where the decision came from — the
block's own definition, the composer's rule, or the paper's items — and `code`
names the rule inside it. So the evidence the retired `because` spelled as
`style:lead` or `selection-pins:podcast` now travels as two typed fields, once.

**The composer's own words, not a second code.** Where the composer answered,
`decided_by` is its own `ChosenBy` stated as a reason, and `because` is the code
it already uses (`role`, `too_narrow`) when it moved the reader's choice, with
`adjusted_from` naming the look they asked for. A payload word invented for that
case would be a second name for one fact, one layer up (Q71); the surface does
the phrasing, and it has both values to phrase with. `explicit` is gone: it was
the absence of an adjustment spelled as one (Q74).

`nothing-to-print` is defensive and legacy-only: `services.layouts` refuses a
`max` below one, so no new write can produce such a block. A layout stored before
that rule, or an API client of its own, can still present one, and a read has to
answer it honestly rather than invent a look. A placeholder block is a settings
decision with its own reason; it is not reached by relaxing that floor.

**`resolved` is always an object; a value may be `null`.** A declined answer is
not a missing one: the surface has to say *why* it cannot name a look, and a
missing object has nowhere to put the reason. So the two ways of declining are
shipped as `decided_by` reasons whose `kind` is `paper` — `depends-on-items`
(the selection admits several kinds, or none) and `nothing-to-print` (the block
is capped at no items) — and `look`, `width` and `height` are `null` together,
because a geometry the items decide is not half known (`harness-local/answers.md`
Q63, Q65, Q75).

A `null` look is the honest answer, not a shrug: the surface says *the paper
decides* and keeps the style-level facts it already knows.

`selection-pins` is a **conditional**: the answer holds if the block prints at
all. It is not the composer's own reading, which sees the items; it is the
strongest claim the layout alone supports, and `params.kind` names it. It is
claimed only when the whole selector leaves one kind (`pinned_kind`).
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
from app.composition.looks import Resolution, resolve_look
from app.composition.widths import AUTOMATIC, WIDEST

#: The block names no role, and its selection does not pin one kind: the day's
#: items decide, and a settings response has not seen them.
DEPENDS_ON_ITEMS = "depends-on-items"

#: The block is capped at no items, so nothing can print whatever the day brings.
NOTHING_TO_PRINT = "nothing-to-print"

#: Where a decision came from, in `decided_by`'s own vocabulary: the block's own
#: definition decided, the composer's rule did, or the paper's items do — which a
#: settings read has not seen (`{kind, code, params}`, `AGENTS.md`).
BLOCK = "block"
COMPOSER = "composer"
PAPER = "paper"

#: The codes the block's own definition may state: the person's look, its role,
#: and a selection that pins one kind.
BY_LOOK = "look"
BY_STYLE = "style"
BY_PIN = "selection-pins"


def decided(kind: str, code: str, params: Mapping[str, object] | None = None) -> dict[str, object]:
    """One reason: `{kind, code, params}`, never prose (`docs/data-model.md`).

    The same shape the composer and the rankers already emit, so a surface reads
    a block's answer like every other reason in this repo.
    """
    return {"kind": kind, "code": code, "params": dict(params or {})}


def decided_by_composer(printed: Resolution) -> dict[str, object]:
    """Who decided, in the composer's own words (`looks.ChosenBy`), as a reason.

    `reader` is the block's own choice; `automatic` is the arrangement's pick, and
    carries the look it picked; `type_default` is the selected type's default.
    """
    if printed.chosen_by == "automatic":
        return decided(COMPOSER, "automatic", {"look": printed.look})
    if printed.chosen_by == "reader":
        return decided(BLOCK, BY_LOOK)
    return decided(COMPOSER, "type-default")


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
    """What a block prints at, and the two facts that say why it prints so.

    Four fields, one fact each (Q74, Q75):

    - `decided_by` — who or what decided the look at all, as the repo's reason
      (`{kind, code, params}`, `AGENTS.md`). The composer's own `chosen_by`, or
      the block's definition, or the paper's items. Never `None`.
    - `because` — how the composer adjusted that decision: its own code (`role`,
      `too_narrow`). `None` when nothing was adjusted.
    - `adjusted_from` — the look the reader asked for, set exactly when the
      composer moved it.

    The three geometry values are `None` together exactly when the answer
    declines — and then `decided_by.kind` is `paper`, so the object still says
    why it cannot name one (Q65). `width` and `height` are the block's own when
    it names one.
    """

    look: str | None
    width: str | None
    height: str | None
    decided_by: dict[str, object]
    because: str | None = None
    adjusted_from: str | None = None

    @classmethod
    def declined(cls, code: str) -> Resolved:
        """The answer that names no geometry, and the paper's reason it cannot."""
        return cls(look=None, width=None, height=None, decided_by=decided(PAPER, code))

    def as_dict(self) -> dict[str, object]:
        """The payload's form, in the order the surface reads it."""
        return {
            "look": self.look,
            "width": self.width,
            "height": self.height,
            "decided_by": self.decided_by,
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


def resolved_for(
    spec: BlockSpec, pinned: str | None, *, fields: frozenset[str] | None = None
) -> Resolved:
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

    `fields` is what the block's items can carry (`looks.block_fields`), when the
    caller has seen them. The settings read has not (Q74: it is asked before the
    day's material exists), so it passes nothing and no look is refused — but the
    same rule answers both, so a promise made without the material cannot become
    a second opinion about it: given the fields, the answer is `unmet` and the
    look is the one that prints.
    """
    if spec.max_items == 0:
        # Nothing can print, whatever the day brings: not a prediction, a bound.
        # It outranks the role, because a look nothing ever prints is no fact
        # about the page. Legacy-only: `services.layouts` refuses `max: 0`, so a
        # stored layout is the only thing that can ask this.
        return Resolved.declined(NOTHING_TO_PRINT)
    kinds = () if pinned is None else (pinned,)
    derived = block_defaults(style=spec.style, item_types=kinds, media=spec.media, fields=fields)
    width = spec.width or derived.width
    height = spec.height or derived.height
    chosen = chosen_of(spec).look
    if chosen is not None:
        # A choice, not a default: ask the composer's own rule with the reader's
        # look in it, because a role comes first and may move it (Q70). Who
        # decided, and how it was adjusted, are its own answers (Q74).
        printed = resolve_look(
            WIDEST,
            kinds,
            look=chosen,
            style=spec.style,
            media=spec.media,
            fields=fields,
        )
        return Resolved(
            look=printed.look,
            width=width,
            height=height,
            decided_by=decided_by_composer(printed),
            because=printed.because,
            adjusted_from=printed.adjusted_from,
        )
    if spec.style is not None:
        return Resolved(
            look=derived.look,
            width=width,
            height=height,
            decided_by=decided(BLOCK, BY_STYLE, {"style": spec.style}),
        )
    if pinned is None:
        return Resolved.declined(DEPENDS_ON_ITEMS)
    return Resolved(
        look=derived.look,
        width=width,
        height=height,
        decided_by=decided(BLOCK, BY_PIN, {"kind": pinned}),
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
    "BLOCK",
    "BY_LOOK",
    "BY_PIN",
    "BY_STYLE",
    "COMPOSER",
    "DEPENDS_ON_ITEMS",
    "NOTHING_TO_PRINT",
    "PAPER",
    "Chosen",
    "Resolved",
    "chosen_of",
    "decided",
    "decided_by_composer",
    "pinned_kind",
    "resolved_for",
    "resolved_presets",
    "with_resolved",
]
