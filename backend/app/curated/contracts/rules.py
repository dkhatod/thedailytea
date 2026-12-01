"""The rules that span two contracts.

A model validates one document. A rule validates a claim that needs two: a block
names a fact the item lacks, a style names a cut with no table, a plan names a
feature the facts do not hold. Each rule is one function, and each raises
`ContractError` with the reason it failed, so a caller can print it and a test can
prove it fails.

These rules belong to the contracts, not to the reader or the composer: the same
check runs at style load, at compose time, and in the test suite.
"""

from __future__ import annotations

from collections.abc import Mapping

from .common import Mode
from .editorial import EditorialPlan
from .facts import ItemFacts
from .page_plan import PagePlan
from .style import Block, SectionDef, Style

#: The body block kinds a style must be able to print (plan §2.10).
ALL_BLOCK_KINDS: frozenset[str] = frozenset(
    {"paragraph", "heading", "quote", "list", "image", "code", "divider"}
)


class ContractError(ValueError):
    """A cross-contract claim does not hold."""


def fact_slots(facts: ItemFacts) -> frozenset[str]:
    """The slots this item can fill: the words, the body, the picture, the tracks."""
    slots = {"title", "creator", "when"}
    optional = {
        "length": facts.length,
        "url": facts.url,
        "deck": facts.deck,
        "series": facts.series,
        "episode": facts.episode,
        "of": facts.of,
        "picture": facts.picture,
        "lead_colour": facts.lead_colour,
    }
    slots.update(name for name, value in optional.items() if value is not None)
    if facts.body:
        slots.add("body")
    if facts.tracks:
        slots.add("tracks")
    return frozenset(slots)


def check_style_fonts(style: Style) -> None:
    """Every cut the style draws must have a metrics table (§2.6).

    A cut with no table would make the server's line count differ from the
    reader's, which is the one thing decision 2.1 forbids.

    A cut is named in two rows, and both print: a **type role** (`types`) and a **face role**
    (`faces.roles[scope][role]`, `contracts/faces.py`). A movement's display or numeral face
    prints without passing through `types`, so before this rule read only `types` a role
    printed directly was unmeasured and nothing refused it (EXTENSIBILITY-GAPS G13). The empty
    cut id means "no face ships for this role here": the stack's tail sets it, and no table is
    owed.
    """
    for role, spec in style.types.items():
        _measured(style, spec.cut, f"type role `{role}`")
    for scope, mapping in sorted(style.faces.roles.items()):
        for role, cut in sorted(mapping.items()):
            if not cut:
                continue
            _measured(style, cut, f"face `{scope}.{role}`")


def _measured(style: Style, cut: str, named_by: str) -> None:
    """One cut a row prints must ship with its width table."""
    font = style.fonts.get(cut)
    if font is None:
        raise ContractError(f"{named_by} names cut `{cut}` with no font")
    if not font.metrics_id.strip():
        raise ContractError(f"cut `{cut}` has no metrics id")


def check_style_body_kinds(style: Style) -> None:
    """A style maps every body block kind, and each mapping names a real block."""
    missing = ALL_BLOCK_KINDS - set(style.body_blocks)
    if missing:
        raise ContractError(f"the style does not print these body kinds: {sorted(missing)}")
    for kind, block_name in style.body_blocks.items():
        if block_name not in style.blocks:
            raise ContractError(f"body kind `{kind}` names the missing block `{block_name}`")


def check_style_sections(style: Style) -> None:
    """Every section and rule the style declares must name things that exist."""
    for section_id, section in style.sections.items():
        _check_section(style, section_id, section)
    for rule in style.section_rules:
        if rule.section_id not in style.sections:
            raise ContractError(f"a section rule names the missing section `{rule.section_id}`")


def _check_section(style: Style, section_id: str, section: SectionDef) -> None:
    """One section's head must be a block the style holds, and its span must fit."""
    for name in {section.head_block, *section.head_blocks.values()} - {None}:
        if name not in style.blocks:
            raise ContractError(f"section `{section_id}` names the missing block `{name}`")
    if not section.head_block and not section.head_blocks and not section.stream:
        raise ContractError(f"section `{section_id}` has neither a head nor a stream")
    if section.span_columns is None:
        return
    for frame in style.frames:
        if section.span_columns > len(frame.columns_px):
            raise ContractError(
                f"section `{section_id}` spans {section.span_columns} columns "
                f"but frame `{frame.frame_id}` has {len(frame.columns_px)}"
            )


def check_editorial_references(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> None:
    """Every item the editorial plan prints must be in the facts (§2.10).

    A rundown edition names no lead (§8.0), so the lead joins the set only when it is there.
    """
    named = {*plan.order, *plan.coming_up}
    if plan.lead is not None:
        named.add(plan.lead)
    for feature in plan.features:
        named.add(feature.item_id)
    for pairing in plan.pairings:
        named.add(pairing.feature_id)
        named.update(pairing.item_ids)
    for group in plan.rundown:
        named.update(group.item_ids)
    for entry in plan.rundown_more:
        named.update(entry.item_ids)
    unknown = sorted(item_id for item_id in named if item_id not in facts)
    if unknown:
        raise ContractError(f"the editorial plan names items the facts lack: {unknown}")


def check_block_needs(style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> None:
    """A block may print only an item that carries what the block needs (page kit §5).

    This is the rule §2.10 asks for: a block that needs a fact the item lacks is
    an error, not an empty line on the page.
    """
    for feature in plan.features:
        item = facts.get(feature.item_id)
        if item is None:
            continue
        block = _feature_block(style, item, feature.mode)
        if block is None:
            continue
        missing = sorted(set(block.needs) - fact_slots(item))
        if missing:
            raise ContractError(
                f"block for `{feature.item_id}` needs {missing} and the item lacks them"
            )


def _feature_block(style: Style, item: ItemFacts, mode: Mode) -> Block | None:
    """The head block that prints this item, if the style's rule gives one."""
    minutes = item.length.value if item.length is not None else None
    try:
        section = style.section_for(item.kind, mode, minutes)
    except KeyError:
        return None
    return style.head_block_for(section, item.kind)


def check_page_plan(plan: PagePlan) -> None:
    """Notes number 1..N in page order, and every reference points at a page."""
    numbers = [
        primitive.note_n
        for page in plan.pages
        for primitive in page.primitives
        if primitive.note_n is not None
    ]
    if numbers != list(range(1, len(numbers) + 1)):
        raise ContractError(f"notes must run 1..N in page order, found {numbers}")
    last = plan.pages[-1].n
    for page in plan.pages:
        for target in page.refs.values():
            if not 1 <= target <= last:
                raise ContractError(f"page {page.n} refers to the missing page {target}")
    for ref in plan.reading_order:
        if not 1 <= ref.page_n <= last:
            raise ContractError(f"the reading order names the missing page {ref.page_n}")
