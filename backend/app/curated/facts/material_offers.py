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

from app.curated.contracts.blocks import Picture
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import PictureFacts, facts_for
from app.curated.contracts.plugin_facts import (
    FACTS_CONTRACT_VERSION,
    validate_payload_facts,
)
from app.curated.contracts.procedural_section import (
    SectionEvent,
    SectionFacts,
    SectionOffer,
)

from .adapter_types import StoredVersion
from .values import text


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
    meta = facts.meta or tuple(one for one in (facts.outlet, facts.source_name) if one)
    credits = facts.credits or tuple(one for one in (facts.creator.name, facts.studio) if one)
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


def offer_from_declared(
    version: StoredVersion,
    *,
    source_key: str,
    priority: int = 3,
    picture_facts: PictureFacts | None = None,
    item_version_id: str | None = None,
) -> SectionOffer:
    """One declared-facts item as a shared material offer, with no adapter table lookup."""
    declared = validate_payload_facts(
        version.payload,
        declared_capabilities=version.facts_capabilities,
        declared_contract=version.facts_contract or FACTS_CONTRACT_VERSION,
    )
    prose = declared.prose
    picture_block = declared.picture
    picture: Picture | None = None
    if picture_block is not None:
        picture = Picture(
            kind=picture_block.kind,
            url=picture_block.url,
            label=picture_block.label,
            credit=picture_block.credit,
            caption=picture_block.caption,
            credit_label=picture_block.credit_label,
            facts=picture_facts if picture_facts is not None else facts_for(url=picture_block.url),
        )
    title = (
        prose.title
        if prose is not None and prose.title
        else text(version.title) or text(version.payload.get("title"))
    )
    facts = SectionFacts(
        title=title,
        meta=prose.meta if prose is not None else (),
        deck=prose.deck if prose is not None else None,
        byline=prose.byline if prose is not None else None,
        reading_minutes=prose.reading_minutes if prose is not None else None,
        body=prose.body if prose is not None else (),
        rows=declared.ordered_rows or (),
        rows_complete=declared.ordered_rows is not None,
        credits=prose.credits if prose is not None else (),
        caption=picture_block.caption if picture_block is not None else None,
        credit=picture_block.credit if picture_block is not None else None,
        alt=picture_block.alt if picture_block is not None else None,
        zone=declared.zone,
        events=declared.start_times or (),
    )
    return SectionOffer(
        id=offer_id(source_key, version.item_id),
        kind=declared.kind or version.type.split("@", 1)[0],
        capabilities=declared.capabilities(),
        priority=priority,
        facts=facts,
        picture=picture,
        credit=picture_block.credit if picture_block is not None else None,
        published_at=(
            version.published_at.isoformat() if version.published_at is not None else None
        ),
        source_key=source_key,
        item_id=version.item_id,
        item_version_id=item_version_id,
    )


__all__ = ["offer_from_declared", "offer_from_facts", "offer_id", "section_facts"]
