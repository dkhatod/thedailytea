"""What the two post-solve passes share: one shape, one mechanism, no rules.

Two passes revise a solved paper — the hand-back (ADR-0052) and the release of a
duplicate cut that guarded nothing (ADR-0056). Each owns a different question:
`recovery` decides which shed story earns one more section, and `release` decides
which duplicate cut guarded nothing.

They share the machinery and not the rule, so the machinery lives here, named in
`__all__`: the shape both return, the one extra solve with the page ceiling
refused rather than raised, the paper-as-it-came-in that a refusal returns, and
the steps by which an offered item reaches a block and records why it printed.

Nothing here knows what makes an item worth re-offering, or what makes a new
paper acceptable. Those are the rules, and they stay in the pass that owns them:
two rules behind one flag is one rule nobody can test.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import tzinfo

from app.composition.arrange import LayoutPlan, reason
from app.composition.errors import EditionPageLimitError
from app.composition.items import Pending
from app.composition.layout import BlockItem, BlockSpec
from app.composition.layout import Section as LayoutSection
from app.composition.pipeline import ItemRef
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec
from app.core.papers import DEFAULT_WINDOW
from app.repositories.editions import PoolCandidate

__all__ = [
    "Revised",
    "Solver",
    "extend",
    "placed_entry",
    "refuse",
    "resettle",
    "stored_reasons",
    "target_block",
]

#: The one extra solve a pass makes: the layout solver, given a whole paper.
#: A pass hands in its own module's `solve` so the pass keeps its patch point,
#: which is where a test simulates the page ceiling.
Solver = Callable[..., LayoutPlan]


@dataclass(frozen=True, slots=True)
class Revised:
    """What a post-solve pass decided: the paper, and the rows that follow it.

    The hand-back (ADR-0052) and the release of a duplicate cut that guarded
    nothing (ADR-0056) both answer the same question: did the paper gain the story
    it was offered, without losing one it already had? They return the same shape,
    so a caller reads either the same way.
    """

    plan: LayoutPlan
    #: New rows for the items that printed here, or did not.
    cut_rows: list[dict[str, object]]
    #: The sections the paper was solved from, with the offered items in place.
    sections: list[LayoutSection]
    #: The same `pending` map the caller passed, with the offered items added.
    pending: Pending


def refuse(
    plan: LayoutPlan,
    cut_rows: list[dict[str, object]],
    sections: Sequence[LayoutSection],
    pending: Pending,
) -> Revised:
    """The paper exactly as it came in.

    Every refusal is this: the pass keeps no part of what it tried, so it can
    never trade a story it already printed for one it wanted to print.
    """
    return Revised(plan=plan, cut_rows=cut_rows, sections=list(sections), pending=pending)


def resettle(
    sections: Sequence[LayoutSection],
    additions: Mapping[tuple[str, str], list[BlockItem]],
    *,
    solver: Solver,
    geometry: PageGeometry,
    type_spec: TypeSpec,
    timezone: tzinfo | None,
    overflow: bool,
    allow_ceiling_loss: bool = False,
) -> tuple[list[LayoutSection], LayoutPlan] | None:
    """The sections with the offered items appended, and the paper solved from them.

    None means the paper is already at its page ceiling. A pass that would buy a
    story with a page the paper does not have is refused there rather than raised:
    the ceiling is a decision, and this pass may not overturn it (ADR-0052).
    """
    extended = [extend(section, additions) for section in sections]
    try:
        second = solver(
            sections=tuple(extended),
            geometry=geometry,
            type_spec=type_spec,
            timezone=timezone,
            overflow=overflow,
            allow_ceiling_loss=allow_ceiling_loss,
        )
    except EditionPageLimitError:
        return None
    return extended, second


def extend(
    section: LayoutSection, additions: Mapping[tuple[str, str], list[BlockItem]]
) -> LayoutSection:
    """One section with the offered items appended after its own.

    Appending, never inserting: a pass that adds a story may not reorder the
    section's own reading order (ADR-0052).
    """
    blocks = tuple(
        replace(block, items=(*block.items, *additions[(section.key, block.key)]))
        if (section.key, block.key) in additions
        else block
        for block in section.blocks
    )
    return replace(section, blocks=blocks)


def target_block(
    section: LayoutSection,
    cand: PoolCandidate,
    specs: Mapping[str, tuple[BlockSpec, ...]],
    additions: Mapping[tuple[str, str], list[BlockItem]],
    *,
    own_kind_only: bool = False,
) -> str | None:
    """The first block of this section that would take the item.

    The budget is the block's authored `max`: an authored cap is editorial
    capacity, so an offered item may use spare room but never room the author
    reserved away (ADR-0052). A contents block takes no items from its own section
    (ADR-0045), and a typed block takes only its own type.

    `own_kind_only` narrows the screen to a block whose media names the item's own
    kind. That is the unplaceable rule (ADR-0052): a block that could not hold the
    item is worth one more try in a *different* look only when that look is the
    item's own kind, because a block of the same kind would refuse it identically.
    """
    caps = {spec.key: spec.max_items for spec in specs.get(section.key, ())}
    for block in section.blocks:
        if block.look == "contents":
            continue
        if block.media is not None and block.media != cand.item_type:
            continue
        if own_kind_only and block.media != cand.item_type:
            continue
        cap = caps.get(block.key)
        if (
            cap is not None
            and len(block.items) + len(additions.get((section.key, block.key), [])) >= cap
        ):
            continue
        return block.key
    return None


def stored_reasons(row: Mapping[str, object], code: str) -> list[Mapping[str, object]]:
    """Every stored reason a cut row carries for this code.

    A row's reasons are stored JSON, so each is re-read defensively: the ledger is
    append-only, and an older row may predate a field. `CutReason` is a `StrEnum`,
    so a code compares equal to the string the row was written with.
    """
    reasons = row.get("reasons")
    return [
        item
        for item in (reasons if isinstance(reasons, list) else [])
        if isinstance(item, Mapping) and item.get("code") == code
    ]


def placed_entry(
    cand: PoolCandidate,
    section_key: str,
    block_key: str,
    windows: Mapping[str, str],
) -> tuple[ItemRef, str, tuple[dict[str, object], ...]]:
    """The `pending` entry for an item a pass has just found a block for.

    The three reasons say what a selection would have said, in the structured form
    the ledger demands: the feed matched, the section's window holds the item, and
    the item is unseen. Its type is `Pending`'s value, which the dict assignment at
    the caller checks, so this cannot drift from the map it fills.
    """
    return (
        cand.ref,
        section_key,
        (
            reason("matched_feed", alias=cand.ref.source_alias, block=block_key),
            reason("within_window", window=windows.get(section_key, DEFAULT_WINDOW)),
            reason("unseen"),
        ),
    )
