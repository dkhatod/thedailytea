"""The independent occurrence reading of one emitted plan: who prints where, and why."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.curated.contracts.page_plan import PagePlan

from .printed_policy import _print_class


@dataclass(frozen=True)
class Occurrence:
    """One logical placement of an item on the emitted pages."""

    item: str
    klass: str
    page: int
    form: str
    key: str
    continuation_of: str | None = None


@dataclass(frozen=True)
class PlacementScan:
    """The independent occurrence and continuation reading of one emitted plan."""

    occurrences: dict[str, tuple[Occurrence, ...]]
    orphan_continuations: tuple[tuple[str, int], ...]


def _continued_on(page: object) -> set[str]:
    return {
        str(reason.params.get("item"))
        for reason in getattr(page, "reasons", ())
        if getattr(reason, "code", None) == "article.cut" and reason.params.get("item")
    }


def scan_placements(plan: PagePlan) -> PlacementScan:
    """Read every accepted placement, its class, its page and its continuation link."""
    feature_items: set[str] = set()
    for page in plan.pages:
        feature_items.update(page.feats)
        for primitive in page.primitives:
            if primitive.item_id and _print_class(primitive) == "features":
                feature_items.add(primitive.item_id)
    by_item: dict[str, list[Occurrence]] = {}
    feature_keys: dict[str, str] = {}
    seen_keys: set[str] = set()
    orphans: list[tuple[str, int]] = []

    def add(one: Occurrence) -> None:
        if one.key in seen_keys:
            return
        seen_keys.add(one.key)
        by_item.setdefault(one.item, []).append(one)

    for page in plan.pages:
        continued = _continued_on(page)
        for item in page.feats:
            if not item:
                continue
            key = f"features:{item}"
            if item not in feature_keys:
                feature_keys[item] = key
                add(Occurrence(item, "features", page.n, "features", key))
        row_items: dict[str, tuple[int, int, str]] = {}
        rid_counts: Counter[str] = Counter(item for item in page.rids if item)
        for primitive in page.primitives:
            item = primitive.item_id
            if not item:
                continue
            kind = _print_class(primitive)
            if kind is None:
                continue
            if kind == "features":
                key = f"features:{item}"
                if item not in feature_keys:
                    feature_keys[item] = key
                    add(Occurrence(item, "features", page.n, "features", key))
                continue
            if kind == "rundown":
                titles, numbers, form = row_items.get(item, (0, 0, ""))
                if primitive.role == "title":
                    titles += 1
                if (primitive.group_id or "").startswith("more:number:"):
                    numbers += 1
                row_items[item] = (titles, numbers, form or (primitive.group_id or ""))
                continue
            add(
                Occurrence(
                    item,
                    kind,
                    page.n,
                    primitive.group_id or "",
                    f"{kind}:{page.n}:{primitive.group_id}:{item}",
                )
            )
        for item, (titles, numbers, form) in row_items.items():
            count = max(titles, numbers) if titles or numbers else 1
            if item in continued and item in feature_items:
                add(
                    Occurrence(
                        item,
                        "rundown",
                        page.n,
                        form,
                        f"continued:{page.n}:{item}",
                        continuation_of=feature_keys.get(item, f"features:{item}"),
                    )
                )
                for part in range(1, count):
                    key = f"d:rundown:{page.n}:{item}:{part}"
                    add(Occurrence(item, "rundown", page.n, form, key))
                continue
            if item in continued:
                orphans.append((item, page.n))
            for part in range(count):
                key = f"rundown:{page.n}:{form}:{item}:{part}"
                add(Occurrence(item, "rundown", page.n, form, key))
        for item in dict.fromkeys(one for one in page.rids if one):
            if item in row_items:
                continue
            count = rid_counts[item]
            if item in continued and item in feature_items:
                add(
                    Occurrence(
                        item,
                        "rundown",
                        page.n,
                        "rids",
                        f"continued:{page.n}:{item}",
                        continuation_of=feature_keys.get(item, f"features:{item}"),
                    )
                )
                for part in range(1, count):
                    key = f"d:rundown:{page.n}:{item}:{part}"
                    add(Occurrence(item, "rundown", page.n, "rids", key))
                continue
            if item in continued:
                orphans.append((item, page.n))
            for part in range(count):
                key = f"rundown:{page.n}:rids:{item}:{part}"
                add(Occurrence(item, "rundown", page.n, "rids", key))
    return PlacementScan(
        {item: tuple(found) for item, found in by_item.items()},
        tuple(dict.fromkeys(orphans)),
    )
