"""Band pool acceptance: unmarked-hole floor and same-page title dedupe."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import NamedTuple

from app.curated.contracts.common import Reason
from app.curated.contracts.style import Style
from app.curated.contracts.title_key import title_key

from ..page_end_band import BandChoice


class _Column(NamedTuple):
    """A vacant column's room: where it starts, how wide, and how tall the band may stand."""

    left: int
    width: int
    top: int
    px: int


@dataclass
class _Settled:
    """One order of asking the pool: the bands it served and the air it left."""

    choices: dict[int, BandChoice] = field(default_factory=dict)
    sides: dict[int, tuple[int, int]] = field(default_factory=dict)
    chosen: list[int] = field(default_factory=list)
    taken: set[str] = field(default_factory=set)
    forms: set[str] = field(default_factory=set)
    reasons: list[Reason] = field(default_factory=list)
    air: float = 0.0


def listing_page(style: Style, plan: object, page: object) -> bool:
    """A listing desk's page negotiates its own reach; the band leaves its air to that pour."""
    desk_id = getattr(page, "desk", "")
    desks = getattr(plan, "desks", ()) or ()
    desk = next((one for one in desks if getattr(one, "desk_id", "") == desk_id), None)
    if desk is None:
        return False
    fmt = style.formats.get(getattr(desk, "format", ""))
    return fmt is not None and (fmt.listing_days is not None or fmt.listing_reach_days is not None)


def unmarked_floor(style: Style, shape: object) -> float:
    """The share a reading page's unmarked hole needs before a band may bid.

    A read the paper cut closes on its end mark and the shape's own band_min_share gates it.
    A page whose run simply ended carries no mark; the style's page_end.band.unmarked_floor_share
    row may lower the gate for it (never raise it above the shape's minimum share).
    """
    base = float(getattr(shape, "band_min_share", 0) or 0)
    raw = style.labels.get("page_end.band.unmarked_floor_share")
    if not raw:
        return base
    try:
        value = float(str(raw))
    except ValueError:
        return base
    return max(0.0, min(base, value))


class BandPoolFilter:
    """Accept a band's pool without repeating a title already on the page or in the band."""

    def __init__(
        self,
        page: object,
        number: int,
        facts: Mapping[str, object],
        avoid: frozenset[str] | set[str],
    ) -> None:
        self.number = number
        self.facts = facts
        self.avoid = avoid
        self.seen: dict[str, str] = {}
        self.rejected: dict[str, Reason] = {}
        page_ids = dict.fromkeys(
            [
                *(one.item_id for one in getattr(page, "primitives", ()) if one.item_id),
                *getattr(page, "feats", ()),
                *getattr(page, "rids", ()),
            ]
        )
        for item_id in page_ids:
            item = facts.get(item_id)
            key = title_key(str(getattr(item, "title", "") or ""))
            if key and key not in self.seen:
                self.seen[key] = item_id

    def accepted(self, ids: Sequence[str]) -> list[str]:
        out: list[str] = []
        for item_id in ids:
            if item_id not in self.facts or item_id in self.avoid:
                continue
            item = self.facts[item_id]
            key = title_key(str(getattr(item, "title", "") or ""))
            if key and key in self.seen and self.seen[key] != item_id:
                self.rejected.setdefault(
                    item_id,
                    Reason(
                        kind="editor",
                        code="page_end.band_title_duplicate",
                        params={
                            "item": item_id,
                            "page": self.number,
                            "cause": "title_duplicate",
                            "matches": self.seen[key],
                        },
                    ),
                )
                continue
            if key:
                self.seen[key] = item_id
            out.append(item_id)
        return out

    @property
    def reasons(self) -> list[Reason]:
        return list(self.rejected.values())
