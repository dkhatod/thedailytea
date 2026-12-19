"""More's rows as the band's real offer source, and the strip that keeps once truth."""

from __future__ import annotations

from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any

from .printed import PrintedIds

MORE = "more"


def _family(group_id: str | None) -> str:
    return (group_id or "").split(":", 1)[0]


def _is_more_row(primitive: Any) -> bool:
    return _family(getattr(primitive, "group_id", None)) == MORE


def more_row_ids(pages: Sequence[Any]) -> frozenset[str]:
    """The ids whose printed presence is a More row."""
    found: set[str] = set()
    for page in pages:
        if getattr(page, "section", "") == MORE:
            found.update(getattr(page, "rids", ()) or ())
        for primitive in getattr(page, "primitives", ()):
            item_id = getattr(primitive, "item_id", None)
            if item_id and _is_more_row(primitive):
                found.add(item_id)
    return frozenset(found)


def more_rows(pages: Sequence[Any]) -> list[tuple[str, str]]:
    """The desk id and item id of every More row, in the page's own row order."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for page in pages:
        if getattr(page, "section", "") != MORE:
            continue
        for primitive in getattr(page, "primitives", ()):
            if not _is_more_row(primitive):
                continue
            item_id = getattr(primitive, "item_id", None)
            if not item_id or item_id in seen:
                continue
            parts = (getattr(primitive, "group_id", "") or "").split(":")
            desk = parts[2] if len(parts) >= 3 and parts[1] in ("desk", "number") else ""
            seen.add(item_id)
            out.append((desk, item_id))
    return out


def unprinted_pool(plan: Any) -> list[str]:
    """Every item More could list, in reading order: the plan's pool then its remainders."""
    from .more_entries import _pool

    return list(
        dict.fromkeys([*_pool(plan), *(item_id for _, item_id in plan_more_rows(plan))])
    )


def plan_more_rows(plan: Any) -> list[tuple[str, str]]:
    """The plan's own remainders routed to More: rundown_more, then desk left counts."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for entry in plan.rundown_more:
        desk = entry.desk_id or ""
        for item_id in entry.item_ids:
            if item_id not in seen:
                seen.add(item_id)
                out.append((desk, item_id))
    for key in sorted(plan.ledger.numbers):
        number = plan.ledger.numbers[key]
        if not (key.startswith("desk.") and number.destination == "More" and number.item_ids):
            continue
        desk = key.split(".", 2)[1]
        for item_id in number.item_ids:
            if item_id not in seen:
                seen.add(item_id)
                out.append((desk, item_id))
    return out


def more_offers(
    plan: Any,
    pages: Sequence[Any],
    blocked: frozenset[str] | set[str],
    facts: Any,
    owner: str,
    offers: set[str] | None,
    avoid: frozenset[str] | set[str],
    limit: int,
    taken: set[str],
) -> list[str]:
    """More rows and plan remainders the hole's own desk may offer to its band."""
    allowed: set[str] | None = None
    if offers is not None:
        allowed = set()
        if owner.startswith("desk:"):
            allowed.add(owner.split(":", 1)[1])
        else:
            allowed.update(desk.desk_id for desk in plan.desks if owner in desk.item_ids)
            routed = plan.desk_reasons.get(owner)
            if routed is not None:
                desk_id = routed.params.get("desk")
                if isinstance(desk_id, str) and desk_id:
                    allowed.add(desk_id)
    out: list[str] = []
    for desk_id, item_id in [*more_rows(pages), *plan_more_rows(plan)]:
        if len(out) >= limit:
            break
        if (
            item_id in taken
            or item_id in blocked
            or item_id in avoid
            or item_id not in facts
            or (allowed is not None and desk_id not in allowed)
        ):
            continue
        taken.add(item_id)
        out.append(item_id)
    return out


def printed_elsewhere(pages: Sequence[Any]) -> frozenset[str]:
    """Every printed id except a More row: those rows become the band's offers."""
    views = [
        SimpleNamespace(
            feats=getattr(page, "feats", ()),
            rids=() if getattr(page, "section", "") == MORE else getattr(page, "rids", ()),
            primitives=[
                primitive
                for primitive in getattr(page, "primitives", ())
                if not _is_more_row(primitive)
            ],
        )
        for page in pages
    ]
    return PrintedIds.of_pages(views).ids


def strip_more_rows(pages: Sequence[Any], item_ids: set[str] | frozenset[str]) -> list[Any]:
    """Remove the More rows a band took, from primitives, rids and refs."""
    drop = set(item_ids)
    if not drop:
        return list(pages)
    out: list[Any] = []
    for page in pages:
        if getattr(page, "section", "") != MORE:
            out.append(page)
            continue
        primitives = [
            primitive
            for primitive in page.primitives
            if not (
                getattr(primitive, "item_id", None) in drop and _is_more_row(primitive)
            )
        ]
        rids = [one for one in page.rids if one not in drop]
        refs = {key: value for key, value in page.refs.items() if key not in drop}
        if (
            len(primitives) == len(page.primitives)
            and rids == page.rids
            and refs == page.refs
        ):
            out.append(page)
        else:
            out.append(
                page.model_copy(
                    update={"primitives": primitives, "rids": rids, "refs": refs}
                )
            )
    return out
