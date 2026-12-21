"""Choose the section and head for an editorial feature."""

from __future__ import annotations

from app.curated.contracts.editorial import Feature
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import SectionDef, Style

from .placement_errors import FlowError
from .section_types import SECTION_MIXED


def section_id(style: Style, feature: Feature, item: ItemFacts) -> str:
    """Which section prints this feature, by the style's own rule (§2.10)."""
    minutes = item.length.value if item.length is not None else None
    try:
        return style.section_for(item.kind, feature.mode, minutes).section_id
    except KeyError as error:
        if feature.mode == "notice" and SECTION_MIXED in style.sections:
            # A notice the style states no head for prints in the mixed stream: a notice is a
            # short item, and the stream is where a short item goes (§7.2). The paper prints
            # every item the editor chose, so a missing head is never a stopped paper.
            return SECTION_MIXED
        raise FlowError(
            f"the style has no section rule for a {feature.mode} {item.kind}"
        ) from error


def head_name(style: Style, section: SectionDef, item: ItemFacts) -> str | None:
    """The block that prints this item as this section's head (`head_blocks` by kind).

    A video never prints as an article: the style gives the lead and the article sections a
    `watch` head for it (page kit §5, the owner's decision of 16 November).
    """
    name = section.head_blocks.get(item.kind)
    if name is not None and name in style.blocks:
        return name
    return section.head_block


def lede(style: Style, section_id: str) -> SectionDef:
    section = style.sections.get(section_id)
    if section is None:
        raise FlowError(f"the style has no `{section_id}` section")
    return section
