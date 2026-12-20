"""Render the editor's cut body and its one honest end label.

The label's two figures are keyed ledger values, never parsed from the words the
label prints. A full cut prints no label (ADR-0088 amendment 13 §6).
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import LedgerNumber, format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .column_items import body_items
from .columns import Item
from .keyed import Keyed


def feature_body(
    style: Style,
    item: ItemFacts,
    cuts: Mapping[str, Cut],
    column_width: int,
    type_scale: TypeScale,
    scale: float,
    drawn: set[str],
    pull: object = None,
    end_block: int | None = None,
    drop_cap: bool = False,
    start_block: int = 0,
    inline_quotes: tuple[int, ...] = (),
) -> list[Item]:
    """The body this feature prints: the editor's cut, not a paragraph count."""
    body = list(item.body)
    if end_block is not None:
        body = body[: end_block + 1]
    rendered_item = item if len(body) == len(item.body) else item.model_copy(update={"body": body})
    return body_items(
        style,
        rendered_item,
        cuts,
        column_width,
        type_scale,
        drawn=drawn,
        pull=pull,  # type: ignore[arg-type]
        drop_cap=drop_cap,
        start_block=start_block,
        inline_quotes=inline_quotes,
    )


def tail_keyed(text: str, printed: LedgerNumber, total: LedgerNumber) -> Keyed:
    """The words and the two keys that authorise their numbers."""
    return Keyed(text, (printed, total))


def label(style: Style, key: str, printed: LedgerNumber, total: LedgerNumber) -> Keyed:
    """The style's label, with figures formatted from this frame's keyed values."""
    template = style.labels.get(key, "")
    text = template.replace("{printed}", format_minutes(printed.value)).replace(
        "{total}", format_minutes(total.value)
    )
    return tail_keyed(text, printed, total)
