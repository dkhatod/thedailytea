"""A pairing line: the items an editor prints beside the feature they belong to (§5).

`flow.js`'s `pairing`: a feature says "Also from <creator>" — or "Also out today" — and then one
line per paired item with its title, its kind and its length. A paired item leaves the rundown,
so the caller's `paired` set is filled here as well as printed: the same list decides what the
back of the paper holds. The style prints up to three lines, and a fourth is a style that cannot
say what the editor decided.

Nothing here chooses a size: the block `pairing`/`pairing-two`/`pairing-three` and its slots are
the style's, and the caller tells this module the column it stands in.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.editorial import Feature, Ledger, Pairing
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.sections import default_group_id, group_of_kind
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_parts import Part
from .column_items import block_item, item_words, length_label, part_words, short_entry_block
from .columns import Item
from .keyed import Keyed
from .placement_errors import FlowError

#: The style block that prints a pairing, by how many lines it carries (`flow.js` caps three).
PAIRING_BLOCKS = {1: "pairing", 2: "pairing-two", 3: "pairing-three"}


def pairing_items(
    feature: Feature,
    *,
    style: Style,
    cuts: Mapping[str, Cut],
    pairings: Sequence[Pairing],
    facts: Mapping[str, ItemFacts],
    paired: set[str],
    column_width: int,
    type_scale: TypeScale,
    ledger: Ledger | None = None,
) -> list[Item]:
    """The pairing line that follows a feature, when the editor made one (§5 pairing)."""
    pairing = next((one for one in pairings if one.feature_id == feature.item_id), None)
    if pairing is None:
        return []
    rows = [facts[item_id] for item_id in pairing.item_ids if item_id in facts]
    if not rows:
        return []
    paired.update(pairing.item_ids)
    group_id = f"pairing:{feature.item_id}"
    short = [row for row in rows if row.unrecoverable is not None]
    whole = [row for row in rows if row.unrecoverable is None]
    if not short:
        block = PAIRING_BLOCKS.get(len(rows))
        if block is None:
            raise FlowError(f"a pairing carries {len(rows)} lines: the style prints up to three")
        item = block_item(
            style,
            block,
            _values(style, feature, pairing, rows, facts, ledger),
            column_width,
            cuts,
            type_scale=type_scale,
            item_id=pairing.item_ids[0],
            group_id=group_id,
        )
        return [replace(item, parts=_row_ids(item.parts, rows))]
    # One short entry does not change how the other rows print. The heading keeps its
    # block; each short row prints the same brief row it would get in the rundown.
    out: list[Item] = [
        block_item(
            style,
            "pairing",
            _values(style, feature, pairing, [], facts, ledger),
            column_width,
            cuts,
            type_scale=type_scale,
            group_id=group_id,
        )
    ]
    if whole:
        block = PAIRING_BLOCKS.get(len(whole))
        if block is None:
            raise FlowError(f"a pairing carries {len(whole)} lines: the style prints up to three")
        whole_values = _values(style, feature, pairing, whole, facts, ledger)
        whole_values["pairing.heading"] = ""  # the heading above prints once
        item = block_item(
            style,
            block,
            whole_values,
            column_width,
            cuts,
            type_scale=type_scale,
            item_id=whole[0].item_id,
            group_id=group_id,
        )
        out.append(replace(item, parts=_row_ids(item.parts, whole)))
    for row in short:
        block = short_entry_block(row, "pairing")
        out.append(
            block_item(
                style,
                block,
                item_words(style, row, ledger),
                column_width,
                cuts,
                type_scale=type_scale,
                item=row,
                item_id=row.item_id,
                group_id=group_id,
            )
        )
    return out


def _row_ids(parts: Sequence[Part], rows: Sequence[ItemFacts]) -> tuple[Part, ...]:
    """Name each row a pairing prints with the paired item it is.

    `flow.js` stamps every pairing row with its own `data-pairing-id`, so a reader can open
    the paired item; our block prints one row per paired item, whose words are that item's
    title. A part that prints no row keeps no id (the heading names none).
    """
    remaining = {facts.title: facts.item_id for facts in rows}
    out: list[Part] = []
    for part in parts:
        # A row's words may have wrapped into several lines at the column's width, so the row
        # is its parts' text joined, not the first line alone.
        words = part_words(part)
        if words in remaining:
            out.append(replace(part, line_ids=(remaining.pop(words),)))
        else:
            out.append(part)
    return tuple(out)


def _values(
    style: Style,
    feature: Feature,
    pairing: Pairing,
    rows: Sequence[ItemFacts],
    facts: Mapping[str, ItemFacts],
    ledger: Ledger | None = None,
) -> dict[str, str | Keyed]:
    """The slots a pairing block names: its heading, then each line's title, kind and length.

    Each row's length is its own item's source key, so a three-line pairing keys three
    different items rather than the first row's key standing for all of them.
    """
    label = style.labels.get(f"pairing.{pairing.heading_kind}", "{creator}")
    values: dict[str, str | Keyed] = {
        "pairing.heading": label.replace("{creator}", _creator(feature, facts))
    }
    for index, row in enumerate(rows):
        values[f"pairing.{index}.title"] = row.title
        # A kind locates an item in the rundown; it is not the word the paper prints.
        # The style's own section label is the reader's word for that kind.
        group = group_of_kind(style.rundown_groups, row.kind) or default_group_id(
            style.rundown_groups
        )
        values[f"pairing.{index}.kind"] = style.labels.get(f"sections.{group}", group)
        values[f"pairing.{index}.length"] = length_label(style, row, ledger)
    return values


def _creator(feature: Feature, facts: Mapping[str, ItemFacts]) -> str:
    """The creator a pairing heading names: the feature's own (§5, "Also from ...")."""
    owner = facts.get(feature.item_id)
    return owner.creator.name if owner is not None else ""
