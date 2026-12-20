"""Desk detail template matching, split from desk_more_count at its budget."""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.editorial import Ledger
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Style

from .placement_errors import FlowError


def _template_of(part: Primitive, style: Style, held: str, minutes: str) -> tuple[str, str, str]:
    """The style's own desk-detail template and the words it first printed.

    A desk opener can carry a format name before the detail, so the rendered
    template is a substring of the line rather than the whole line.
    """
    current = " ".join(line.text for line in part.lines)
    for key, template in style.labels.items():
        if not key.startswith("desk.detail.") or "{n}" not in template:
            continue
        probes = (
            template.replace("{n}", held).replace("{minutes}", minutes).replace("{in_more}", ""),
            template.replace(" · {minutes} min", "")
            .replace("{n}", held)
            .replace("{minutes}", minutes)
            .replace("{in_more}", ""),
        )
        for probe in probes:
            if probe and probe in current:
                return template, probe, key
    raise FlowError(f"no desk detail template prints `{current}`")


def _printed_minutes(ledger: Ledger, ids: Sequence[str]) -> float:
    return sum(
        ledger.numbers[key].value
        for item_id in ids
        if (key := f"item.{item_id}.printed") in ledger.numbers
    )
