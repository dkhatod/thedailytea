"""Route page replacement and the item ids a batched route band represents."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import Any, cast

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import Entry
from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_plan import Page, PagePlan, PrimitiveRef

from .plan_assemble import desk_of_group
from .section_types import Section


@dataclass(frozen=True)
class RecipeResult:
    """The body pages a recipe contributed, the ones it owns and its reasons."""

    pages: list[Page] = field(default_factory=list)
    owned: frozenset[int] = frozenset()
    lead: int | None = None
    findings: list[Reason] = field(default_factory=list)


def fresh_sections(sections: Sequence[Section]) -> list[Section]:
    """A copy of sections whose page fillers start unspent for another pour."""
    return [
        replace(section, pages=replace(cast(Any, section.pages)))
        if section.pages is not None
        else section
        for section in sections
    ]


def mark_batch_items(
    editorial: EditorialPlan, entries: Sequence[Entry], marked: list[Page]
) -> None:
    """State the plan item ids a batched route band represents on its first page.

    A franchise band prints one band for its aired episodes and carries no per-item
    primitive; the page states the source item ids it represents so the critic's once
    rule and the contents read them.
    """
    represented = [
        item_id for entry in entries if entry.batch is not None for item_id in entry.batch.item_ids
    ]
    if represented and marked:
        desk_id = marked[0].desk
        represented = [
            *(
                item_id
                for desk in editorial.desks
                if desk.desk_id == desk_id
                for item_id in desk.item_ids
            ),
            *represented,
        ]
        planned = {
            *(feature.item_id for feature in editorial.features),
            *editorial.order,
            *(line.item_id for feature in editorial.features for line in feature.also),
            *(item for pair in editorial.pairings for item in pair.item_ids),
            *(item for group in editorial.rundown for item in group.item_ids),
            *editorial.coming_up,
            *(item for more in editorial.rundown_more for item in more.item_ids),
            *(item for desk in editorial.desks for item in desk.item_ids),
        }
        ids = [one for one in dict.fromkeys(represented) if one in planned]
        feature_ids = {feature.item_id for feature in editorial.features}
        marked[0] = marked[0].model_copy(
            update={
                "feats": [one for one in ids if one in feature_ids],
                "rids": [one for one in ids if one not in feature_ids],
            }
        )


def replace_desk_pages(
    plan: PagePlan, sheets: list[Page], *, desk: str, findings: list[Reason]
) -> PagePlan:
    """The desk's sheets replace only the material they print; every other page is kept.

    The sheets stand where the desk printed: at its first page. A desk the pour gave no page
    (nothing to list because the composition took it all) stands before the paper's own back
    matter, so a department never lands in front of the cover or behind the colophon. A desk
    whose pages hold items outside this route's entries keeps those items: the route replaces
    what it drew, never the whole department. Page numbers and reading order are the merged
    plan's. An untouched page keeps its own air.
    """
    pages = plan.pages
    replaced: set[str] = set()
    for sheet in sheets:
        replaced.update(sheet.feats)
        replaced.update(sheet.rids)
        replaced.update(one.item_id for one in sheet.primitives if one.item_id)
    at = next((index for index, page in enumerate(pages) if page.desk == desk), None)
    if at is None:
        at = next(
            (
                index
                for index, page in enumerate(pages)
                if page.role in ("back-cover", "colophon") or page.section in BACK_MATTER_SECTIONS
            ),
            len(pages),
        )
    kept: list[Page] = []
    insert_at: int | None = None
    for index, page in enumerate(pages):
        if index == at:
            insert_at = len(kept)
        if page.desk == desk:
            remaining = (
                set(page.feats)
                | set(page.rids)
                | {one.item_id for one in page.primitives if one.item_id}
            ) - replaced
            if not remaining:
                continue
            kept.append(
                page.model_copy(
                    update={
                        "primitives": [
                            one
                            for one in page.primitives
                            if not (one.item_id and one.item_id in replaced)
                        ],
                        "feats": [one for one in page.feats if one not in replaced],
                        "rids": [one for one in page.rids if one not in replaced],
                    }
                )
            )
            continue
        if page.desk:
            kept.append(
                page.model_copy(
                    update={
                        "primitives": [
                            one
                            for one in page.primitives
                            if desk_of_group(one.group_id or "") != desk
                        ],
                    }
                )
            )
            continue
        parts = [
            part
            for part in page.primitives
            if not (part.item_id and part.item_id in replaced)
            and desk_of_group(part.group_id or "") != desk
        ]
        if not parts and not (set(page.feats + page.rids) - replaced):
            continue
        kept.append(
            page.model_copy(
                update={
                    "primitives": parts,
                    "feats": [one for one in page.feats if one not in replaced],
                    "rids": [one for one in page.rids if one not in replaced],
                }
            )
        )
    if insert_at is None:
        insert_at = len(kept)
    merged = [*kept[:insert_at], *sheets, *kept[insert_at:]]
    numbered = [
        page.model_copy(update={"n": number}) for number, page in enumerate(merged, start=1)
    ]
    return plan.model_copy(
        update={
            "pages": numbered,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in numbered
                for index in range(len(page.primitives))
            ],
            "findings": [*plan.findings, *findings],
        }
    )
