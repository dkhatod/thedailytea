"""Stored item facts as a shared SectionOffer (one material offer per item).

A source plugin declares its material capabilities as data (`materials.json`); this module
turns one item's typed facts into the shared offer shape the procedural composer and the
paper router both consume. Kind is the plugin's open item type; capabilities are the
declared tags filtered to what the item can honestly state, and missing declaration yields
no offer (the caller records a skip reason) rather than a guessed capability.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.procedural_section import (
    SectionEvent,
    SectionFacts,
    SectionOffer,
)


def offer_id(source_key: str, item_id: str) -> str:
    """The stable offer id for one stored item of one paper source."""
    return f"{source_key}_{item_id.replace('-', '')[:16]}"


def _body_paragraphs(facts: ItemFacts) -> tuple[str, ...]:
    return tuple(
        block.text.strip()
        for block in facts.body
        if block.kind in ("paragraph", "quote") and block.text.strip()
    )


def _rows(facts: ItemFacts) -> tuple[tuple[str, ...], bool]:
    if facts.rows:
        return tuple(row.title for row in facts.rows), True
    return (), False


def _reading_minutes(facts: ItemFacts) -> int | None:
    if facts.length is None or facts.length.unit != "read":
        return None
    return facts.length.value if facts.length.value >= 1 else None


def _events(facts: ItemFacts) -> tuple[SectionEvent, ...]:
    when = facts.when
    if when is None:
        return ()
    return (
        SectionEvent(
            id=str(facts.item_id),
            label=facts.title,
            at=when.at.isoformat(),
        ),
    )


def section_facts(facts: ItemFacts) -> SectionFacts:
    """The generic material facts one stored item states."""
    picture = facts.picture
    rows, complete = _rows(facts)
    meta = tuple(one for one in (facts.outlet, facts.source_name) if one)
    credits = tuple(one for one in (facts.creator.name, facts.studio) if one)
    return SectionFacts(
        title=facts.title,
        meta=meta,
        deck=facts.deck,
        byline=facts.creator.name,
        reading_minutes=_reading_minutes(facts),
        body=_body_paragraphs(facts),
        rows=rows,
        rows_complete=complete,
        credits=credits,
        caption=picture.caption if picture is not None else None,
        credit=picture.credit if picture is not None else None,
        alt=picture.label if picture is not None else None,
        zone=facts.when.zone if facts.when is not None else None,
        events=_events(facts),
    )


def offer_from_facts(
    facts: ItemFacts,
    *,
    item_type: str,
    source_key: str,
    capabilities: Sequence[str],
    priority: int = 3,
    published_at: datetime | None = None,
    item_version_id: str | None = None,
) -> SectionOffer:
    """One stored item as a shared material offer with its declared capabilities."""
    kind = item_type.split("@", 1)[0]
    picture = facts.picture
    return SectionOffer(
        id=offer_id(source_key, str(facts.item_id)),
        kind=kind,
        capabilities=tuple(capabilities),
        priority=priority,
        facts=section_facts(facts),
        picture=picture,
        credit=picture.credit if picture is not None else None,
        published_at=published_at.isoformat() if published_at is not None else None,
        source_key=source_key,
        item_id=str(facts.item_id),
        item_version_id=item_version_id,
    )


__all__ = ["offer_from_facts", "offer_id", "section_facts"]
