"""The accepted placement projection of one frame's emitted pages.

One logical use per item: a feature across pages, a pairing or ALSO line, a batch or
row, a band cell, and a continuation linked to the feature it continues. Cover cast,
contents, notes, counts and generated furniture are references, not placements.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

LIST_GROUPS = frozenset({"cover", "contents"})
ROW_GROUPS = frozenset({"rundown", "end", "more"})
PAIRING_GROUP = "pairing"
ALSO_GROUP = "also"
FEATURE_GROUPS = frozenset(
    {
        "body",
        "card",
        "tail",
        "pull",
        "head",
        "notice",
        "feature",
        "wall",
        "tape",
        "exhibit",
        "plate",
        "room",
    }
)


@dataclass(frozen=True)
class Placement:
    """One accepted editorial use on the emitted pages, as a reader meets it."""

    item_ids: tuple[str, ...]
    klass: str
    form: str
    page: int
    key: str
    continuation_of: str | None = None


def _class_of(group_id: str | None) -> tuple[str, str] | None:
    raw = group_id or ""
    parts = raw.split(":")
    group = parts[0]
    if (
        group not in LIST_GROUPS
        and group not in ROW_GROUPS
        and group not in FEATURE_GROUPS
        and len(parts) > 2
        and parts[1] in (FEATURE_GROUPS | ROW_GROUPS)
    ):
        # A desk form prefixes its group with the desk id (topic-space-exploration:room:item).
        group = parts[1]
    if not group or group in LIST_GROUPS or group in ("note", "numbers", "air"):
        return None
    if group == "preview":
        klass = "band" if (group_id or "").startswith("preview:band") else "preview"
        return klass, group_id or ""
    if group == "band":
        return "band", group_id or ""
    if group in ROW_GROUPS:
        return "rundown", group_id or ""
    if group in (PAIRING_GROUP, ALSO_GROUP):
        return group, raw
    if group in FEATURE_GROUPS:
        return "features", "features"
    return None


def _page_number(page: Any, index: int) -> int:
    value = getattr(page, "n", None)
    return int(value) if value is not None else index + 1


def _continued(page: Any) -> set[str]:
    return {
        str(reason.params.get("item"))
        for reason in (getattr(page, "reasons", ()) or ())
        if getattr(reason, "code", None) == "article.cut"
        and isinstance(getattr(reason, "params", None), dict)
        and reason.params.get("item")
    }


def placements(pages: Sequence[Any]) -> tuple[Placement, ...]:
    """Every accepted placement on the emitted pages, in reading order."""
    feature_items: set[str] = set()
    for page in pages:
        feature_items.update(getattr(page, "feats", ()) or ())
        for primitive in getattr(page, "primitives", ()) or ():
            item_id = getattr(primitive, "item_id", None)
            found = _class_of(getattr(primitive, "group_id", None))
            if item_id and found is not None and found[0] == "features":
                feature_items.add(item_id)
    out: list[Placement] = []
    feature_keys: dict[str, str] = {}
    seen: set[str] = set()

    def add(one: Placement) -> None:
        if one.key not in seen:
            seen.add(one.key)
            out.append(one)

    for index, page in enumerate(pages):
        number = _page_number(page, index)
        continued = _continued(page)
        primitives = list(getattr(page, "primitives", ()) or ())
        row_titles: Counter[str] = Counter()
        row_numbers: Counter[str] = Counter()
        row_forms: dict[str, str] = {}
        for primitive in primitives:
            item_id = getattr(primitive, "item_id", None)
            group_id = getattr(primitive, "group_id", None)
            found = _class_of(group_id)
            if not item_id or found is None or found[0] != "rundown":
                continue
            row_forms.setdefault(item_id, group_id or "")
            if getattr(primitive, "role", None) == "title":
                row_titles[item_id] += 1
            if (group_id or "").startswith("more:number:"):
                row_numbers[item_id] += 1
        row_counts = {
            item: max(row_titles[item], row_numbers[item])
            if row_titles[item] or row_numbers[item]
            else 1
            for item in row_forms
        }
        rid_counts: Counter[str] = Counter(
            item_id for item_id in (getattr(page, "rids", ()) or ()) if item_id
        )
        emitted_rows: set[str] = set()
        for primitive in primitives:
            item_id = getattr(primitive, "item_id", None)
            group_id = getattr(primitive, "group_id", None)
            found = _class_of(group_id)
            if not item_id or found is None:
                continue
            klass, form = found
            if klass == "features":
                key = f"features:{item_id}"
                if item_id not in feature_keys:
                    feature_keys[item_id] = key
                    add(Placement((item_id,), "features", "features", number, key))
                continue
            if klass == "rundown":
                if item_id in emitted_rows:
                    continue
                emitted_rows.add(item_id)
                count = row_counts[item_id]
                form = row_forms[item_id]
                if item_id in continued and item_id in feature_items:
                    add(
                        Placement(
                            (item_id,),
                            "rundown",
                            form,
                            number,
                            f"continued:{number}:{item_id}",
                            continuation_of=feature_keys.get(item_id, f"features:{item_id}"),
                        )
                    )
                    for part in range(1, count):
                        key = f"d:rundown:{number}:{item_id}:{part}"
                        add(Placement((item_id,), "rundown", form, number, key))
                    continue
                for part in range(count):
                    key = f"rundown:{number}:{form}:{item_id}:{part}"
                    add(Placement((item_id,), "rundown", form, number, key))
                continue
            key = f"{klass}:{number}:{form}:{item_id}"
            add(Placement((item_id,), klass, form, number, key))
        for item_id in getattr(page, "feats", ()) or ():
            if not item_id:
                continue
            key = f"features:{item_id}"
            if item_id not in feature_keys:
                feature_keys[item_id] = key
                add(Placement((item_id,), "features", "features", number, key))
        for item_id in dict.fromkeys(one for one in (getattr(page, "rids", ()) or ()) if one):
            if item_id in emitted_rows:
                continue
            emitted_rows.add(item_id)
            count = rid_counts[item_id]
            if item_id in continued and item_id in feature_items:
                add(
                    Placement(
                        (item_id,),
                        "rundown",
                        "rids",
                        number,
                        f"continued:{number}:{item_id}",
                        continuation_of=feature_keys.get(item_id, f"features:{item_id}"),
                    )
                )
                for part in range(1, count):
                    key = f"d:rundown:{number}:{item_id}:{part}"
                    add(Placement((item_id,), "rundown", "rids", number, key))
                continue
            for part in range(count):
                key = f"rundown:{number}:rids:{item_id}:{part}"
                add(Placement((item_id,), "rundown", "rids", number, key))
    return tuple(out)


def printed_order(pages: Sequence[Any]) -> tuple[str, ...]:
    """The accepted placement projection as item ids in reading order, once each."""
    order: list[str] = []
    seen: set[str] = set()
    for one in placements(pages):
        for item_id in one.item_ids:
            if item_id not in seen:
                seen.add(item_id)
                order.append(item_id)
    return tuple(order)
