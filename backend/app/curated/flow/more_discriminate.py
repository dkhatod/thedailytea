"""Duplicate-title discrimination for the ordered More residual."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts

if TYPE_CHECKING:
    from .more_entries import MoreEntry


def _markers(item: ItemFacts) -> tuple[tuple[str, str], ...]:
    out: list[tuple[str, str]] = []
    if item.episode is not None:
        out.append(
            ("episode", f"Ep {item.episode}" + (f" of {item.of}" if item.of is not None else ""))
        )
    if item.when is not None:
        out.append(("date", item.when.at.date().isoformat()))
    if item.series:
        out.append(("series", item.series))
    return tuple(out)


def _discriminate(
    selected: list[MoreEntry], facts: Mapping[str, ItemFacts]
) -> tuple[list[MoreEntry], tuple[Reason, ...]]:
    groups: dict[tuple[str, str], list[int]] = {}
    for index, entry in enumerate(selected):
        groups.setdefault((entry.source_id, entry.title), []).append(index)
    out = list(selected)
    reasons: list[Reason] = []
    for indices in groups.values():
        if len(indices) < 2:
            continue
        items = [facts[out[index].item_id] for index in indices]
        counts: dict[str, Counter[str]] = {}
        for item in items:
            for field, value in _markers(item):
                counts.setdefault(field, Counter())[value] += 1
        taken: set[str] = set()
        for index, item in zip(indices, items, strict=True):
            entry = out[index]
            chosen = ""
            for field, value in _markers(item):
                if counts[field][value] != 1 or value in taken:
                    continue
                chosen = value
                break
            if not chosen:
                reasons.append(
                    Reason(
                        kind="editor",
                        code="more.fact_missing",
                        params={"item": entry.item_id, "field": "discriminator"},
                    )
                )
                continue
            taken.add(chosen)
            if chosen.lower() not in entry.title.lower():
                out[index] = replace(entry, title=f"{chosen} · {entry.title}")
    return out, tuple(reasons)
